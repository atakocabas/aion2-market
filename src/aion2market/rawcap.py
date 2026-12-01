"""Fast packet intake for the live service.

Scapy still opens the Npcap handles and runs the receive loop, but its per-packet dissection is
skipped: it cost ~110 us of Python per packet, about 97% of the app's capture CPU, and capped
intake near 9,000 packets/s on one core (a fast download on the same PC). Each socket now hands
over the raw frame and parse_frame reads just the IP and TCP fields the trackers use (~2 us).
The BPF filters drop packets the trackers would ignore before they reach Python at all.

Measure with: python scripts/profile_capture.py captures/<run>/raw.pcap
"""
from __future__ import annotations

import socket
import struct
import threading
from collections.abc import Callable
from typing import Any

DLT_NULL = 0            # Npcap loopback: 4-byte address family, then IP
DLT_EN10MB = 1          # Ethernet (also Wi-Fi as Npcap presents it)
DLT_LOOP = 108
RAW_LINKS = (12, 101)   # bare IP, e.g. some VPN adapters
SUPPORTED_LINKS = frozenset((DLT_NULL, DLT_EN10MB, DLT_LOOP, *RAW_LINKS))
_ETH_VLAN = (0x8100, 0x88A8, 0x9100)
_IPV6_EXT = (0, 43, 60)    # hop-by-hop, routing, destination options

# "Has TCP payload". BPF's tcp[x] only works over IPv4, so for IPv6 the TCP header is read at its
# fixed offset 40, which holds when no extension header follows (ip6[6] == 6). libpcap's `tcp`
# doesn't look past extension headers anyway (the old filters missed them too); _V6_EXT only keeps
# this safe should a libpcap version ever match them. A length of 0 (an outgoing
# large-send segment seen before the NIC filled it in) wraps around and passes too.
_V4_PAYLOAD = "(ip[2:2] - ((ip[0] & 0xf) << 2) - ((tcp[12] & 0xf0) >> 2)) != 0"
_V6_PAYLOAD = "(ip6[4:2] - ((ip6[52] & 0xf0) >> 2)) != 0"
_V6_EXT = "ip6[6] != 6"
# Market tracker: uses payload, SYN (start of sequence) and RST (connection gone); pure ACKs and FINs are dropped.
MARKET_FILTER = (f"tcp port 443 and ((ip and ((tcp[tcpflags] & (tcp-syn|tcp-rst)) != 0 or {_V4_PAYLOAD}))"
                 f" or (ip6 and ({_V6_EXT} or (ip6[53] & 0x06) != 0 or {_V6_PAYLOAD})))")
# Game tracker: only packets with payload (GameTracker ignores the rest).
GAME_FILTER = f"tcp and not port 443 and ((ip and {_V4_PAYLOAD}) or (ip6 and ({_V6_EXT} or {_V6_PAYLOAD})))"


class Frame:
    """Stands in for scapy's link-layer class on our sockets: keeps the bytes, dissects nothing."""
    __slots__ = ("data", "time", "sniffed_on")

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.time = 0.0
        self.sniffed_on: Any = None


def _ip_offset(link: int, data: bytes) -> int | None:
    if link == DLT_EN10MB:
        off = 12
        etype = int.from_bytes(data[off:off + 2], "big")
        while etype in _ETH_VLAN:
            off += 4
            etype = int.from_bytes(data[off:off + 2], "big")
        return off + 2 if etype in (0x0800, 0x86DD) else None
    if link in (DLT_NULL, DLT_LOOP):
        return 4
    if link in RAW_LINKS:
        return 0
    return None


def parse_frame(link: int, data: bytes, t: float) -> dict | None:
    """The TCP fields of one captured frame, in the same shape capture.parse_packet gives (without "pkt")."""
    try:
        o = _ip_offset(link, data)
        if o is None:
            return None
        version = data[o] >> 4
        if version == 4:
            ihl = (data[o] & 0x0F) * 4
            if ihl < 20 or data[o + 9] != 6:
                return None
            total, frag = struct.unpack_from("!H2xH", data, o + 2)
            if frag & 0x3FFF:                     # fragment (MF set or nonzero offset)
                return None
            src, dst = socket.inet_ntoa(data[o + 12:o + 16]), socket.inet_ntoa(data[o + 16:o + 20])
            th = o + ihl
            # Length 0: an outgoing large-send segment seen before the NIC filled it in; take the whole frame.
            end = o + total if total >= ihl else len(data)
        elif version == 6:
            plen = int.from_bytes(data[o + 4:o + 6], "big")
            nh = data[o + 6]
            src = socket.inet_ntop(socket.AF_INET6, data[o + 8:o + 24])
            dst = socket.inet_ntop(socket.AF_INET6, data[o + 24:o + 40])
            th = o + 40
            end = th + plen if plen else len(data)
            while nh in _IPV6_EXT:
                nh, th = data[th], th + (data[th + 1] + 1) * 8
            if nh != 6:
                return None
        else:
            return None
        sport, dport, seq = struct.unpack_from("!HHI", data, th)
        doff = (data[th + 12] >> 4) * 4
        flags = data[th + 13]
        if doff < 20:
            return None
    except (IndexError, struct.error, OSError, ValueError):
        return None                               # truncated or malformed
    return {
        "t": t, "src": src, "dst": dst, "sport": sport, "dport": dport, "seq": seq,
        "payload": data[th + doff:end],
        "fin": bool(flags & 0x01), "syn": bool(flags & 0x02), "rst": bool(flags & 0x04),
    }


class RawSniffer:
    """Listen on the given interfaces with a BPF filter and call prn with parse_frame's dict per TCP packet.

    Running once created; opening an interface raises right away (e.g. Npcap in admin-only mode).
    `.alive` turns False when the capture thread ends on its own (with `.exception` when it crashed;
    scapy drops a socket that fails without one), `.stop()` ends it and closes the Npcap handles.
    """

    def __init__(self, ifaces: list[str], bpf: str, prn: Callable[[dict], None]) -> None:
        from scapy.all import AsyncSniffer, conf  # type: ignore[attr-defined]

        from .capture import parse_packet

        self._sockets: dict[Any, int | None] = {}
        try:
            for iface in ifaces:
                sock = conf.L2listen(iface=iface, filter=bpf)
                fd = getattr(sock, "pcap_fd", None)
                link = fd.datalink() if fd is not None else None
                if link in SUPPORTED_LINKS:
                    sock.LL = Frame  # type: ignore[attr-defined]  # set on every pcap socket, not declared on SuperSocket
                self._sockets[sock] = link
        except Exception:
            self._close_sockets()
            raise

        def on_frame(f: Any) -> None:
            if isinstance(f, Frame):
                p = parse_frame(f.sniffed_on, f.data, f.time)
            else:                                 # link type we don't parse ourselves: scapy did it
                p = parse_packet(f)
            if p is not None:
                prn(p)

        started = threading.Event()
        try:
            self._sniffer = AsyncSniffer(opened_socket=self._sockets, prn=on_frame, store=False,
                                         started_callback=started.set)
            self._sniffer.start()
            # AsyncSniffer only marks itself running from inside its thread; until then stop() can't stop it.
            while not started.wait(0.05):
                if not self.alive:
                    raise self._sniffer.exception or RuntimeError("paket dinleme başlamadı")
        except BaseException:
            self._close_sockets()
            raise

    @property
    def links(self) -> list[int | None]:
        return list(self._sockets.values())

    @property
    def exception(self) -> BaseException | None:
        return getattr(self._sniffer, "exception", None)

    @property
    def alive(self) -> bool:
        thread = self._sniffer.thread
        return thread is not None and thread.is_alive()

    def stop(self) -> None:
        """Stop listening; never raises the capture thread's own error (read `.exception` for that)."""
        try:
            if self._sniffer.running:
                self._sniffer.stop(join=False)
            if self._sniffer.thread is not None:
                self._sniffer.thread.join(2.0)
        finally:
            self._close_sockets()

    def _close_sockets(self) -> None:
        for sock in self._sockets:
            try:
                sock.close()
            except Exception:
                pass
