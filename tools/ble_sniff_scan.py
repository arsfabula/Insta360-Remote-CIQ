#!/usr/bin/env python3
"""Who was actually on the air during a BLE sniff - one line per advertiser.

The pre-record hunt (x5-protocol 4.2, mini-remote chapter): a passive nRF
sniffer sees everything around it, so a capture is mostly neighborhood noise.
This tool answers the first question of any session: were OUR devices there?
Lists every advertiser seen (address, name, advertised 16-bit services, sample
manufacturer data), plus which addresses were scanned by which central - the
two facts that tell whether the mini-remote and the X5 are in range, what the
remote advertises (a HID service? a proprietary one? nothing?), and who
connects to whom. (A capture with NO LL_CONNECT_IND means a connection was
already up when the capture started - the sniffer cannot join one in flight;
recapture with the camera power-cycled so the pairing leg is on the air.)

Field names come from the frame's own JSON dissection (Wireshark 4.x nRF
Sniffer profile), so this survives dissector reorganizations: the walk looks
for address/name/service leaves wherever they live.

Usage:
    tshark -r capture.pcapng -T json | python tools/ble_sniff_scan.py
    (or: python tools/ble_sniff_scan.py capture.pcapng  - it calls tshark)
"""

import json
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # names are free bytes

TSHARK = r"C:\Program Files\Wireshark\tshark.exe"


def leaves(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from leaves(v, path + "/" + k)
    elif isinstance(obj, list):
        for v in obj:
            yield from leaves(v, path)
    else:
        yield path, obj


def frame_facts(fields):
    adv = scan = name = None
    uuids, manuf = set(), []
    for p, v in fields:
        pl = p.lower()
        if pl.endswith("btle.advertising_address") and isinstance(v, str) and ":" in v:
            adv = v
        elif pl.endswith("btle.scanning_address") and isinstance(v, str) and ":" in v:
            scan = v
        elif "eir_ad.entry" in pl and isinstance(v, str):
            if "name" in pl and name is None:
                name = v
            elif "uuid" in pl:
                uuids.add(v)
            elif "manufacturer" in pl and len(v) > 3:
                manuf.append(v.replace("\n", " ")[:80])
    return adv, scan, name, uuids, manuf


def main():
    if len(sys.argv) > 1:
        out = subprocess.run([TSHARK, "-r", sys.argv[1], "-T", "json"],
                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stdout
    else:
        out = sys.stdin.read()
    data = json.loads(out)
    devs = {}
    scans = set()
    for fr in data:
        fields = list(leaves(fr))
        adv, scan, name, uuids, manuf = frame_facts(fields)
        if scan:
            scans.add(scan)
        if not adv:
            continue
        d = devs.setdefault(adv, {"name": set(), "uuids": set(), "manuf": set(), "n": 0})
        d["n"] += 1
        if name:
            d["name"].add(name)
        d["uuids"].update(uuids)
        for m in manuf[:2]:
            if len(d["manuf"]) < 3:
                d["manuf"].add(m)
    print("advertisers seen: %d | scanning centrals seen: %d" % (len(devs), len(scans)))
    print("\n--- interesting (camera, remote, or a name at all) ---")
    for a, d in sorted(devs.items(), key=lambda kv: -kv[1]["n"]):
        tags = []
        if a.lower().startswith("b8:2d:28"):
            tags.append("X5 OUI")
        if any("x5" in n.lower() or "insta" in n.lower() or "arashi" in n.lower() for n in d["name"]):
            tags.append("NAMED")
        if not d["name"] and not tags:
            continue
        print("%s n=%-5d %s" % (a, d["n"], " ".join(sorted(d["name"])) or "(unnamed)"))
        if d["uuids"]:
            print("      services: %s" % " ".join(sorted(d["uuids"])))
        for m in d["manuf"]:
            print("      manuf: %s" % m)
    print("\n--- every named advertiser (top 25 by frames) ---")
    rows = [kv for kv in devs.items() if kv[1]["name"]]
    for a, d in sorted(rows, key=lambda kv: -kv[1]["n"])[:25]:
        print("%s n=%-5d %s" % (a, d["n"], " ".join(sorted(d["name"]))))
    if scans:
        print("\n--- who scanned (SCAN_REQ sources) ---")
        for s in sorted(scans):
            print("  " + s)


if __name__ == "__main__":
    main()
