"""Measure the capture front end: scapy dissection (old) against rawcap (new).

    .venv\\Scripts\\python scripts\\profile_capture.py captures\\<run>\\raw.pcap   # offline, per-packet cost
    .venv\\Scripts\\python scripts\\profile_capture.py --live 10                  # real Npcap loopback sockets

--live floods 127.0.0.1 with small TCP segments from a child process (like the game's ExitLag link)
and counts what each sniffer delivers and the CPU it used. Needs Npcap; reads traffic only.
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from scapy.all import AsyncSniffer, RawPcapReader, conf  # type: ignore[attr-defined]  # noqa: E402

from aion2market.capture import _route_iface, parse_packet  # noqa: E402
from aion2market.rawcap import GAME_FILTER, RawSniffer, parse_frame  # noqa: E402


def offline(path: str) -> None:
    reader = RawPcapReader(path)
    link = reader.linktype
    frames = [(raw, meta.sec + meta.usec / 1e6) for raw, meta in reader]
    cls = conf.l2types[link]
    print(f"{len(frames):,} packets, link type {link}")

    def old(f):
        pkt = cls(f[0])
        pkt.time = f[1]
        return parse_packet(pkt)

    def new(f):
        return parse_frame(link, f[0], f[1])

    results = {}
    for name, fn in (("old: scapy dissect + parse_packet", old), ("new: rawcap.parse_frame", new)):
        t0 = time.perf_counter()
        out = [fn(f) for f in frames]
        dt = time.perf_counter() - t0
        results[name] = out
        print(f"  {name:<36} {dt / len(frames) * 1e6:7.1f} us/packet  {len(frames) / dt:>10,.0f} packets/s")
    a, b = results.values()
    same = sum((x is None and y is None) or (x is not None and y is not None and
                                             {k: v for k, v in x.items() if k != "pkt"} == y) for x, y in zip(a, b, strict=True))
    print(f"  identical results: {same:,}/{len(frames):,}")


BLAST = r"""
import socket, sys, time
port, seconds = int(sys.argv[1]), float(sys.argv[2])
s = socket.create_connection(("127.0.0.1", port))
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
chunk, end, n = b"g" * 200, time.time() + seconds, 0
while time.time() < end:
    s.send(chunk); n += 1
print(n)
"""


def live(seconds: float) -> None:
    lo = _route_iface("127.0.0.1")
    if lo is None:
        sys.exit("Npcap loopback adapter not found")
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    bpf = f"{GAME_FILTER} and port {port}"

    def sink():
        conn, _ = srv.accept()
        while conn.recv(1 << 20):
            pass

    for name in ("old: AsyncSniffer + parse_packet", "new: RawSniffer"):
        count = [0]

        def on_old(pkt, count=count):
            if parse_packet(pkt) is not None:
                count[0] += 1

        def on_new(p, count=count):
            count[0] += 1

        if name.startswith("old"):
            sn = AsyncSniffer(iface=str(lo), filter=bpf, prn=on_old, store=False)
            sn.start()
        else:
            sn = RawSniffer([str(lo)], bpf, on_new)
        time.sleep(1.0)
        threading.Thread(target=sink, daemon=True).start()
        cpu0, t0 = time.process_time(), time.perf_counter()
        sent = int(subprocess.run([sys.executable, "-c", BLAST, str(port), str(seconds)],
                                  capture_output=True, text=True, check=True).stdout)
        time.sleep(1.0)                                    # let the sniffer drain what Npcap buffered
        cpu, wall = time.process_time() - cpu0, time.perf_counter() - t0
        sn.stop()
        got = count[0]
        print(f"  {name:<34} {got:>9,} of ~{sent:,} sends seen ({got / sent:6.1%})   "
              f"{got / seconds:>9,.0f} packets/s   CPU {cpu / wall:6.1%} of a core   "
              f"{cpu / max(got, 1) * 1e6:6.1f} us/packet")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pcap", nargs="?", help="a captures/<run>/raw.pcap to replay")
    ap.add_argument("--live", type=float, metavar="SECONDS", help="flood loopback for this long per sniffer")
    args = ap.parse_args()
    if args.pcap:
        offline(args.pcap)
    if args.live:
        live(args.live)
    if not args.pcap and not args.live:
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
