import pytest
from scapy.all import IP, TCP, UDP, Dot1Q, Ether, IPv6, IPv6ExtHdrHopByHop, Loopback, Raw

from aion2market import rawcap
from aion2market.capture import parse_packet

T = 1700000000.25
MAC = "02:00:00:00:00:01"
ETH = Ether(src=MAC, dst=MAC)


def _scapy_fields(pkt):
    """What the old scapy-based path produced, minus the packet object itself."""
    copy = pkt.__class__(bytes(pkt))
    copy.time = T
    p = parse_packet(copy)
    assert p is not None
    p.pop("pkt")
    return p


@pytest.mark.parametrize("link, pkt", [
    (rawcap.DLT_EN10MB, ETH / IP(src="10.0.0.2", dst="1.2.3.4") / TCP(sport=50000, dport=443, seq=7, flags="PA")
     / Raw(b"hello")),
    # Short frame: Ethernet pads it to 60 bytes; the padding must not end up in the payload.
    (rawcap.DLT_EN10MB, ETH / IP(src="10.0.0.2", dst="1.2.3.4") / TCP(sport=1, dport=2, flags="A") / Raw(b"x")),
    (rawcap.DLT_EN10MB, ETH / Dot1Q(vlan=5) / IP(src="10.0.0.2", dst="1.2.3.4") / TCP(sport=3, dport=4, flags="S")),
    (rawcap.DLT_NULL, Loopback() / IP(src="127.0.0.1", dst="127.0.0.1") / TCP(sport=55316, dport=63119, seq=2**32 - 1,
                                                                            flags="FA") / Raw(b"abc" * 100)),
    (rawcap.DLT_NULL, Loopback() / IP(src="127.0.0.1", dst="127.0.0.1", options=b"\x01\x01\x01\x00")
     / TCP(sport=5, dport=6, flags="R", options=[("MSS", 1460), ("NOP", None), ("WScale", 7)]) / Raw(b"opts")),
    (rawcap.DLT_EN10MB, ETH / IPv6(src="2001:db8::1", dst="2001:db8::2") / TCP(sport=7, dport=443) / Raw(b"v6")),
    (rawcap.DLT_EN10MB, ETH / IPv6(src="::1", dst="fe80::1") / IPv6ExtHdrHopByHop() / TCP(sport=8, dport=9)
     / Raw(b"ext")),
])
def test_parse_frame_matches_scapy(link, pkt):
    assert rawcap.parse_frame(link, bytes(pkt), T) == _scapy_fields(pkt)


def test_raw_ip_link():
    pkt = IP(src="10.8.0.2", dst="1.2.3.4") / TCP(sport=1, dport=443, seq=99) / Raw(b"vpn")
    for link in rawcap.RAW_LINKS:
        p = rawcap.parse_frame(link, bytes(pkt), T)
        assert p is not None and p["payload"] == b"vpn" and p["seq"] == 99 and p["src"] == "10.8.0.2"


def test_zero_ip_length_keeps_whole_payload():
    # Windows hands outgoing large-send segments to Npcap before the NIC fills in the IP length.
    data = bytearray(bytes(ETH / IP() / TCP(sport=1, dport=2) / Raw(b"x" * 3000)))
    data[16:18] = b"\x00\x00"
    p = rawcap.parse_frame(rawcap.DLT_EN10MB, bytes(data), T)
    assert p is not None and p["payload"] == b"x" * 3000


@pytest.mark.parametrize("link, data", [
    (rawcap.DLT_EN10MB, bytes(ETH / IP() / UDP() / Raw(b"udp"))),
    (rawcap.DLT_EN10MB, bytes(ETH / IP(flags="MF") / TCP() / Raw(b"frag"))),
    (rawcap.DLT_EN10MB, bytes(ETH / IP(frag=10) / Raw(b"later fragment"))),
    (rawcap.DLT_EN10MB, bytes(Ether(src=MAC, dst=MAC, type=0x0806) / Raw(b"\x00" * 28))),           # ARP
    (rawcap.DLT_EN10MB, bytes(ETH / IP() / TCP())[:40]),                         # truncated TCP header
    (rawcap.DLT_EN10MB, b""),
    (rawcap.DLT_NULL, b"\x02\x00"),
    (999, bytes(IP() / TCP())),                                                      # unknown link type
])
def test_parse_frame_rejects(link, data):
    assert rawcap.parse_frame(link, data, T) is None


def test_frame_is_what_scapy_sockets_build():
    # scapy's socket does `pkt = sock.LL(raw)`, `pkt.time = ts`, then the sniff loop sets `sniffed_on`.
    f = rawcap.Frame(b"\x01")
    f.time = T
    f.sniffed_on = rawcap.DLT_NULL
    assert f and f.data == b"\x01"


def _bpf_matches(bpf: str, link: int, frame: bytes) -> bool:
    """Run a filter through libpcap itself, as Npcap does in the driver.

    Compiled on a dead handle directly: scapy's compile_filter treats linktype 0 (loopback) as
    "not given" and would compile for Ethernet instead.
    """
    import ctypes
    try:
        from scapy.libs.winpcapy import (
            bpf_program,
            pcap_close,
            pcap_compile,
            pcap_freecode,
            pcap_offline_filter,
            pcap_open_dead,
            pcap_pkthdr,
        )
    except Exception as e:                                # no libpcap/Npcap on this machine (e.g. CI)
        pytest.skip(f"libpcap unavailable: {e}")
    handle = pcap_open_dead(link, 65535)
    prog = bpf_program()
    try:
        assert pcap_compile(handle, ctypes.byref(prog), ctypes.create_string_buffer(bpf.encode()), 1, -1) == 0
        hdr = pcap_pkthdr()
        hdr.caplen = hdr.len = len(frame)
        buf = ctypes.cast(ctypes.create_string_buffer(frame, len(frame)), ctypes.POINTER(ctypes.c_ubyte))
        return bool(pcap_offline_filter(ctypes.byref(prog), ctypes.byref(hdr), buf))
    finally:
        pcap_freecode(ctypes.byref(prog))
        pcap_close(handle)


V4 = IP(src="10.0.0.2", dst="1.2.3.4")
V6 = IPv6(src="2001:db8::1", dst="2001:db8::2")
FILTER_CASES = [
    # (description, frame layers above the link header, market keeps it, game keeps it)
    ("v4 market data", V4 / TCP(sport=50000, dport=443, flags="PA") / Raw(b"tls"), True, False),
    ("v4 market pure ack", V4 / TCP(sport=50000, dport=443, flags="A"), False, False),
    ("v4 market syn", V4 / TCP(sport=50000, dport=443, flags="S"), True, False),
    ("v4 market rst", V4 / TCP(sport=443, dport=50000, flags="R"), True, False),
    ("v4 market fin", V4 / TCP(sport=443, dport=50000, flags="FA"), False, False),
    ("v4 market ack with options", V4 / TCP(sport=443, dport=5, flags="A", options=[("SAck", (1, 2))]), False, False),
    ("v4 game data", V4 / TCP(sport=50000, dport=7777, flags="PA") / Raw(b"g"), False, True),
    ("v4 game pure ack", V4 / TCP(sport=7777, dport=50000, flags="A"), False, False),
    ("v4 udp", V4 / UDP(sport=443, dport=443) / Raw(b"quic"), False, False),
    ("v6 market data", V6 / TCP(sport=50000, dport=443, flags="PA") / Raw(b"tls"), True, False),
    ("v6 market pure ack", V6 / TCP(sport=50000, dport=443, flags="A"), False, False),
    ("v6 market syn", V6 / TCP(sport=50000, dport=443, flags="S"), True, False),
    ("v6 market rst", V6 / TCP(sport=443, dport=50000, flags="RA"), True, False),
    ("v6 game data", V6 / TCP(sport=50000, dport=7777, flags="PA") / Raw(b"g"), False, True),
    ("v6 game pure ack", V6 / TCP(sport=7777, dport=50000, flags="A"), False, False),
    # libpcap's `tcp` doesn't look past IPv6 extension headers; the old "tcp port 443" filter dropped these too.
    ("v6 ext header", V6 / IPv6ExtHdrHopByHop() / TCP(sport=7, dport=443, flags="PA") / Raw(b"x"), False, False),
]


@pytest.mark.parametrize("what, layers, market, game", FILTER_CASES, ids=[c[0] for c in FILTER_CASES])
# Link types a live Npcap handle reports (101 is raw IP's code in pcap files only).
@pytest.mark.parametrize("link", [rawcap.DLT_NULL, rawcap.DLT_EN10MB, 12])
def test_filters(link, what, layers, market, game):
    head = {rawcap.DLT_NULL: lambda x: Loopback() / x, rawcap.DLT_EN10MB: lambda x: ETH / x}.get(link, lambda x: x)
    frame = bytes(head(layers))
    assert _bpf_matches(rawcap.MARKET_FILTER, link, frame) is market
    assert _bpf_matches(rawcap.GAME_FILTER, link, frame) is game


class _FakePcapSocket:
    """Enough of scapy's pcap socket for the real AsyncSniffer loop: frames are queued by the test."""
    instances: list = []

    def __init__(self, iface, filter):
        from scapy.automaton import ObjectPipe
        self.pipe = ObjectPipe()
        self.link = {"eth": rawcap.DLT_EN10MB, "lo": rawcap.DLT_NULL}.get(iface, 999)
        self.pcap_fd = type("Fd", (), {"datalink": lambda _, link=self.link: link})()
        self.LL = Ether                                   # what scapy picks; RawSniffer swaps it for Frame
        self.filter = filter
        self.closed = False
        _FakePcapSocket.instances.append(self)

    def fileno(self):
        return self.pipe.fileno()

    def recv(self, x=0):
        pkt = self.LL(self.pipe.recv())
        pkt.time = T
        return pkt

    def close(self):
        self.closed = True
        self.pipe.close()

    @staticmethod
    def select(sockets, remain=None):
        from scapy.automaton import ObjectPipe
        pipes = {getattr(s, "pipe", s): s for s in sockets}
        return [pipes[p] for p in ObjectPipe.select(list(pipes), remain)]


@pytest.fixture
def fake_listen(monkeypatch):
    from scapy.all import conf
    _FakePcapSocket.instances = []
    monkeypatch.setattr(conf, "L2listen", _FakePcapSocket)
    return _FakePcapSocket.instances


def _wait_for(cond, timeout=3.0):
    import time
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        time.sleep(0.01)
    return cond()


def test_raw_sniffer_delivers_and_stops(fake_listen):
    got: list[dict] = []
    sniffer = rawcap.RawSniffer(["eth", "lo", "odd"], "tcp", got.append)
    try:
        assert sniffer.alive and sniffer.links == [rawcap.DLT_EN10MB, rawcap.DLT_NULL, 999]
        eth, lo, odd = fake_listen
        assert eth.LL is rawcap.Frame and lo.LL is rawcap.Frame
        assert odd.LL is Ether                            # unknown link type: scapy dissects, parse_packet reads it
        eth.pipe.send(bytes(ETH / IP(src="1.1.1.1", dst="2.2.2.2") / TCP(sport=443, dport=5) / Raw(b"e")))
        lo.pipe.send(bytes(Loopback() / IP(src="127.0.0.1", dst="127.0.0.1") / TCP(sport=1, dport=2) / Raw(b"l")))
        odd.pipe.send(bytes(ETH / IP(src="3.3.3.3", dst="4.4.4.4") / TCP(sport=7, dport=8) / Raw(b"o")))
        eth.pipe.send(bytes(ETH / IP() / UDP() / Raw(b"not tcp")))
        assert _wait_for(lambda: len(got) == 3)
        assert sorted(p["payload"] for p in got) == [b"e", b"l", b"o"]
        assert all(p["t"] == T for p in got)
    finally:
        sniffer.stop()
    assert not sniffer.alive and all(s.closed for s in fake_listen)


def test_raw_sniffer_stop_right_after_start(fake_listen):
    # run_live stops the market listener immediately when the game listener fails to open.
    for _ in range(20):
        sniffer = rawcap.RawSniffer(["eth"], "tcp", lambda p: None)
        sniffer.stop()
        assert not sniffer.alive
    assert all(s.closed for s in fake_listen)


def test_raw_sniffer_open_failure_closes_opened(fake_listen, monkeypatch):
    from scapy.all import conf

    def listen(iface, filter):
        if iface == "bad":
            raise OSError("Npcap: access denied")
        return _FakePcapSocket(iface, filter)
    monkeypatch.setattr(conf, "L2listen", listen)
    with pytest.raises(OSError):
        rawcap.RawSniffer(["eth", "bad"], "tcp", lambda p: None)
    assert len(fake_listen) == 1 and fake_listen[0].closed


def test_parse_frame_rejects_short_tcp_header():
    data = bytearray(bytes(ETH / IP() / TCP(sport=1, dport=2) / Raw(b"x" * 30)))
    data[14 + 20 + 12] = 0x40                            # data offset 4 words = 16 bytes < minimum 20
    assert rawcap.parse_frame(rawcap.DLT_EN10MB, bytes(data), T) is None
