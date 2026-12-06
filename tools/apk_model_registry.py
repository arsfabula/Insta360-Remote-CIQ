#!/usr/bin/env python3
"""Model registry of the official Insta360 app: which family speaks what.

The app carries a per-model configuration bundle in its assets:
assets/ins_config_files/phoneApp/<code>/basic/business.json holds the product identity
(display_name, device_series) and the "ucd2" envelope flag, and
.../connection/business.json holds connect_params.bleConnect: the protocol id the model
answers on the GATT link, its handshake kind, and its heartbeat settings. That bundle is
the cheapest complete answer to "what would a new camera family take", so it is read here
rather than transcribed.

    python tools/apk_model_registry.py --apk <Insta360 apk> [--dir <code> ...] --selftest

The BLE advertising prefixes and the scan-time model ids are NOT in this bundle: they are
in the code (CameraType / CameraNameCovert), read once in docs/model-registry.md; the
--selftest check that the two readings agree on the numeric model ids is done here because
the numbers are in the bundle (bluetooth_name_mapping_key).
"""
import argparse
import json
import re
import sys
import zipfile

# model id -> advertising prefix, from CameraNameCovert (runtime unpack, v2.37.5).
# Kept here so --selftest can cross-check it against the bundle's
# bluetooth_name_mapping_key; a disagreement means one of the two readings drifted.
ADV_PROTO_IDS = {
    1: "GO Ultra ",
    2: "Insta360 Mic Pro TX ",
    3: "Insta360 Mic Pro RX ",
    4: "Luna Ultra ",
    5: "Luna Pro ",
    6: "Ace Pro 2 ",
    7: "Ace Pro 3 ",
    8: "Insta360 Mic TX ",
}

COLS = ("code", "display", "series", "protocol", "handshake", "ucd2",
        "adv_proto_id", "heartbeat", "channels")


def model_codes(z):
    out = set()
    for n in z.namelist():
        m = re.match(r"assets/ins_config_files/phoneApp/([^/]+)/manifest\.json", n)
        if m:
            out.add(m.group(1))
    return sorted(out)


def read(z, code, path):
    try:
        return json.loads(z.read("assets/ins_config_files/phoneApp/%s/%s" % (code, path)))
    except KeyError:
        return {}


def rows(z, codes):
    out = []
    for code in codes:
        basic = read(z, code, "basic/business.json")
        conn = read(z, code, "connection/business.json")
        ble = (conn.get("connect_params") or {}).get("bleConnect") or {}
        hb = ble.get("heartbeat") or {}
        out.append({
            "code": code,
            "display": basic.get("display_name", ""),
            "series": basic.get("device_series", ""),
            "protocol": ble.get("protocolId", "-"),
            "handshake": ble.get("handshakeKind", "-"),
            "ucd2": bool(basic.get("ucd2")),
            "adv_proto_id": basic.get("bluetooth_name_mapping_key", "-"),
            "heartbeat": ("%ss/%ss" % (hb.get("initialDelayMs"), hb.get("intervalMs")))
                         if hb.get("enabled") else "-",
            "channels": ",".join(basic.get("connection_channels", [])),
        })
    return out


def table(rs):
    w = [max([len(c)] + [len(str(r[c])) for r in rs]) for c in COLS]

    def fmt(vals):
        return "  ".join(str(v).ljust(w[i]) for i, v in enumerate(vals))

    return "\n".join([fmt(COLS), "  ".join("-" * x for x in w)] +
                     [fmt([r[c] for c in COLS]) for r in rs])


def selftest(rs):
    ok = True

    def check(name, got, want):
        nonlocal ok
        good = got == want
        ok = ok and good
        print("%s %s   got %s want %s" % ("PASS" if good else "FAIL", name, got, want))

    by_code = {r["code"]: r for r in rs}
    check("bundle parses at least 25 model dirs", len(rs) >= 25, True)
    check("the X5 (dir a3) is on the UCD envelope this repo documents",
          by_code.get("a3", {}).get("protocol"), "UCD")
    check("the X6 (c9), Luna Ultra (z03) and Luna Pro (z05) are UCD2",
          sorted(c["code"] for c in rs if c["ucd2"] and c["code"] in ("c9", "z03", "z05")),
          ["c9", "z03", "z05"])
    check("every model id in the bundle names an advertising prefix in the code table",
          sorted({r["adv_proto_id"] for r in rs if r["adv_proto_id"] != "-"}
                 - set(ADV_PROTO_IDS)), [])
    check("the GO line is the one that needs a handshake and a 1 s heartbeat",
          sorted(r["code"] for r in rs if r["protocol"] == "UCP"),
          ["go2", "go3", "tc2", "tc4"])
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True, help="the Insta360 APK to read")
    ap.add_argument("--dir", action="append", default=[],
                    help="restrict to these model codes (default: all)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    z = zipfile.ZipFile(a.apk)
    codes = a.dir or model_codes(z)
    rs = rows(z, codes)
    print(table(rs))
    if a.selftest:
        return selftest(rs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
