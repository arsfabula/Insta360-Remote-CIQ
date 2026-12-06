#!/usr/bin/env python3
"""Pre-recording probe for the Insta360 X5, run on Windows (bleak, no gatttool).

The request from the field: with the camera's pre-recording active, the widget's
Start does nothing and Stop restarts the pre-record timer. This probe measures,
on the bench and in one session, the class-D facts the design needs:

  sequence   - the measured command sequence against a camera whose pre-recording
               is ACTIVE (camera menu, Video normal): status ask, the bare START
               the camera ignored, the APK candidates 74 START_CAPTURE_WITH_PARAM,
               213 CTRL_PRE_RECORD (also the flow the owner wants: the WIDGET
               activates pre-recording, then Start), 123 STOP_PRE_REC,
               155 SET_PRE_REC_TIME. A status ask (GET_OPTIONS id 15) follows
               every write: the state between is the evidence.
  optwall    - the toggle-diff that names the pre-recording option id: read the
               option wall, the owner flips pre-recording in the camera menu,
               read again, print what moved. (The same method as the indicator
               light, x5-protocol section 6.)

Frame facts (x5-protocol sections 2 and 6, BLE Barrel): [u32 LE length] 04 00 00
| code u16 LE | 02 | seq u24 LE | 0x80 | 00 00 | body; a reply echoes seq and
carries the status as its code (C8=200, 190=400); notifications are code >=
2000. GET_OPTIONS (8) takes packed ids in field 1 and answers with one entry per
id at protobuf field <id>. --selftest checks this builder against the static
frames of the barrel and the corpus tool's documented example.

Usage (camera in normal Video, NOT connected to the watch):
    python tools/x5_probe_prerec.py --scan
    python tools/x5_probe_prerec.py --selftest
    python tools/x5_probe_prerec.py                 # the sequence, then follow
    python tools/x5_probe_prerec.py --optwall       # reads, asks, prompts, diffs
"""

import argparse
import asyncio
import sys
import time

SERVICE = "0000be80-0000-1000-8000-00805f9b34fb"

STATUS_OK = 0x00C8
STATUS_REFUSED = 0x0190
STATUS_ERR = (0x00C8, 0x0190, 0x01F4, 0x01F5)
NOTIF_CAPTURE = 0x2010

CMD_START = 0x04
CMD_STOP = 0x05
CMD_GET_OPTIONS = 0x08
CMD_START_WITH_PARAM = 74
CMD_STOP_PRE_REC = 123
CMD_SET_PRE_REC_TIME = 155
CMD_CTRL_PRE_RECORD = 213
OPT_CAPTURE_STATUS = 15

SEQ_MAX = 254


def varints(buf, i=0, end=None):
    """yield (field_number, wire_type, value_or_bytes, next_index) top-level entries."""
    end = len(buf) if end is None else end
    while i < end:
        tag = 0
        shift = 0
        start = i
        while True:
            if i >= end or i - start > 4:
                return
            b = buf[i]
            i += 1
            tag |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        f, wt = tag >> 3, tag & 7
        if wt == 0:
            v = 0
            shift = 0
            while i < end:
                b = buf[i]
                i += 1
                v |= (b & 0x7F) << shift
                shift += 7
                if not b & 0x80:
                    break
            yield f, wt, v, i
        elif wt == 2:
            ln = 0
            shift = 0
            while i < end:
                b = buf[i]
                i += 1
                ln |= (b & 0x7F) << shift
                shift += 7
                if not b & 0x80:
                    break
            yield f, wt, bytes(buf[i:i + ln]), i + ln
        else:
            return


def packed_ids(ids):
    """GET_OPTIONS body: repeated ids packed into field 1 (x5_corpus_options header)."""
    payload = bytearray()
    for n in ids:
        while True:
            b = n & 0x7F
            n >>= 7
            payload.append(b | (0x80 if n else 0))
            if not n:
                break
    return bytes(bytearray([0x0A, len(payload)]) + payload)


class Builder:
    """The barrel's framing: u32 LE length, MESSAGE header, seq stamped, 0x80."""

    def __init__(self):
        self.seq = 0

    def frame(self, code, body=b""):
        self.seq = self.seq % SEQ_MAX + 1
        head = bytearray(16)
        total = 16 + len(body)
        head[0:4] = total.to_bytes(4, "little")
        head[4] = 0x04
        head[7] = code & 0xFF
        head[8] = (code >> 8) & 0xFF
        head[9] = 0x02
        head[10] = self.seq & 0xFF
        head[11] = (self.seq >> 8) & 0xFF
        head[12] = (self.seq >> 16) & 0xFF
        head[13] = 0x80
        return bytes(head) + bytes(body)

    def keepalive(self):
        return bytes([0x07, 0x00, 0x00, 0x00, 0x05, 0x00, 0x00])


def parse_frame(data):
    """(code, seq, body) of one full MESSAGE frame, or None."""
    if len(data) < 16 or data[4] != 0x04:
        return None
    code = data[7] | (data[8] << 8)
    seq = data[10] | (data[11] << 8) | (data[12] << 16)
    return code, seq, data[16:]


def fmt_body(body):
    """top-level protobuf entries as a compact field=value map, for the console."""
    if not body:
        return ""
    parts = []
    for f, wt, v, _ in varints(body):
        parts.append("%d=%s" % (f, v.hex() if isinstance(v, bytes) else v))
    return " {" + " ".join(parts) + "}"


def describe(code, body):
    """A line a human reads: status replies and the capture pushes, named."""
    if code in STATUS_ERR:
        name = {0x00C8: "200 OK", 0x0190: "400 refused", 0x01F4: "500", 0x01F5: "501"}[code]
        return "status " + name + fmt_body(body)
    if code >= 0x2000:
        extra = ""
        if code == NOTIF_CAPTURE:
            for f, wt, v, _ in varints(body):
                if f == 1:
                    extra = ", state=%s" % v
                    break
        return "notification 0x%04x%s%s" % (code, extra, "" if extra else fmt_body(body))
    return "frame code=%d%s" % (code, fmt_body(body))


class Probe:
    def __init__(self, client, bld):
        self.client = client
        self.bld = bld
        self.rx = bytearray()          # notification stream, frames split by length
        self.seen = []                 # (t, code, seq, body) of every full frame
        self.t0 = time.time()

    def on_notify(self, _char, data):
        self.rx.extend(data)
        while True:
            if len(self.rx) < 4:
                return
            total = int.from_bytes(self.rx[0:4], "little")
            if total < 7 or total > 4096:
                # not a frame start: realign to the next plausible header
                del self.rx[0]
                continue
            if len(self.rx) < total:
                return
            frame = bytes(self.rx[:total])
            del self.rx[:total]
            p = parse_frame(frame)
            if p:
                code, seq, body = p
                self.seen.append((time.time() - self.t0, code, seq, body))
                print("  %7.3fs CAM->APP %s" % (time.time() - self.t0, describe(code, body)))

    def has_status_for(self, seq, window=6.0):
        return [s for s in self.seen if time.time() - self.t0 - s[0] <= window and s[1] in STATUS_ERR and s[2] == seq]

    def last_capture_state(self):
        for s in reversed(self.seen):
            if s[1] == NOTIF_CAPTURE or s[1] == 0x2017:
                for f, wt, v, _ in varints(s[3]):
                    if f == 1:
                        return v
        return None

    async def ask_status(self):
        """GET_OPTIONS id 15: the capture state, the read the widget uses at connect."""
        return await self.send("status ask (id 15)", CMD_GET_OPTIONS, packed_ids([OPT_CAPTURE_STATUS]), 2.5)

    async def send(self, label, code, body=b"", listen=4.0):
        f = self.bld.frame(code, body)
        print("\n>>> %s   [code=%d seq=%d len=%d]" % (label, code, f[10], len(f)))
        print("    APP->CAM " + f.hex())
        await ble_write(self.client, _write_char(self.client), f)
        end = time.time() + listen
        while time.time() < end:
            await asyncio.sleep(0.05)
        answers = self.has_status_for(f[10])
        if not answers:
            print("    <- nothing in the window: no status frame echoed our seq")
        return answers


def ble_write(client, char, data):
    """bleak renamed its methods; take whichever this version ships."""
    if hasattr(client, "write_characteristic"):
        return client.write_characteristic(char, data)
    return client.write_gatt_char(char, data, response=False)


def ble_subscribe(client, char, cb):
    if hasattr(client, "start_characteristic_notify"):
        return client.start_characteristic_notify(char, cb)
    return client.start_notify(char, cb)


def _find_char(client, suffix):
    """beak 3.0.2 indexes its collection by handle: walk the values, match uuid."""
    for ch in client.services.characteristics.values():
        if ch.uuid.lower().startswith(suffix):
            return ch
    raise RuntimeError("no characteristic ending in %s (is this an Insta360?)" % suffix)


def _write_char(client):
    return _find_char(client, "0000be81")


def _notify_char(client):
    return _find_char(client, "0000be82")


async def find_camera():
    from bleak import BleakScanner
    print("Scanning 12 s for the X5 ...")
    devs = await BleakScanner.discover(timeout=12.0)
    for d in devs:
        name = (d.name or "")
        if name.startswith("X5 ") or "Insta360" in name:
            print("found: %s  %s" % (name, d.address))
    cands = [d for d in devs if (d.name or "").startswith("X5 ") or "Insta360" in (d.name or "")]
    if not cands:
        print("no camera found")
        return None
    return cands[0]


async def session(args, steps=None, optwall=False):
    from bleak import BleakClient
    addr = args.addr
    if not addr:
        dev = await find_camera()
        if dev is None:
            return 1
        addr = dev.address
    bld = Builder()
    probe = None
    async with BleakClient(addr) as client:
        print("connected to %s, mtu=%s" % (addr, getattr(client, "mtu_size", "?")))
        probe = Probe(client, bld)
        nc = _notify_char(client)
        await ble_subscribe(client, nc, probe.on_notify)

        async def keepalive():
            while True:
                await asyncio.sleep(2.0)
                try:
                    await ble_write(client, _write_char(client), bld.keepalive())
                except Exception:
                    return

        ka = asyncio.create_task(keepalive())
        try:
            if optwall:
                await optwall_readings(probe)
            elif args.start74:
                await start74(probe)
            else:
                await run_sequence(probe)
        finally:
            ka.cancel()
        print("\nsummary: %d CAM->APP frame(s) seen" % len(probe.seen))
    return 0


async def run_sequence(probe):
    print("\nPre-record the camera: normal Video, pre-recording ON in the camera")
    print("menu (30 s). Watch the camera screen during the sequence and note it.")
    await asyncio.sleep(5)  # let the pre-record buffering settle
    await probe.ask_status()
    await probe.send("START (bare, the press the user reports as ignored)", CMD_START, bytes([0x08, 0x01]))
    await probe.ask_status()
    await probe.send("START_CAPTURE_WITH_PARAM 74, empty body", CMD_START_WITH_PARAM)
    await probe.send("START_CAPTURE_WITH_PARAM 74, {1:1}", CMD_START_WITH_PARAM, bytes([0x08, 0x01]))
    await probe.ask_status()
    await probe.send("STOP 5 (the press that restarts the pre-record timer)", CMD_STOP)
    await asyncio.sleep(3)
    await probe.ask_status()
    print("\n>>> the flow the owner wants: the WIDGET turns pre-recording on,")
    print(">>> then Start. Watch the camera screen: does a pre-record countdown")
    print(">>> appear at CTRL_PRE_RECORD?")
    await probe.send("CTRL_PRE_RECORD 213, {1:1}", CMD_CTRL_PRE_RECORD, bytes([0x08, 0x01]))
    await probe.ask_status()
    await probe.send("START after the widget-side pre-record", CMD_START, bytes([0x08, 0x01]))
    await asyncio.sleep(3)
    await probe.ask_status()
    await probe.send("STOP after that start", CMD_STOP)
    await asyncio.sleep(2)
    await probe.send("CTRL_PRE_RECORD 213, {1:2} (unknown second form)", CMD_CTRL_PRE_RECORD, bytes([0x08, 0x02]))
    await probe.send("CTRL_PRE_RECORD 213, {1:0} (off?)", CMD_CTRL_PRE_RECORD, bytes([0x08, 0x00]))
    await probe.send("STOP_PRE_REC 123, empty", CMD_STOP_PRE_REC)
    await probe.send("SET_PRE_REC_TIME 155, {1:30}", CMD_SET_PRE_REC_TIME, bytes([0x08, 0x1e]))
    await probe.ask_status()


async def option_wall(probe, ids_lo=1, ids_hi=195, batch=20):
    """GET_OPTIONS in batches; returns {option_id: hex value bytes} top-level fields."""
    table = {}
    seqs = []
    for lo in range(ids_lo, ids_hi + 1, batch):
        ids = list(range(lo, min(lo + batch, ids_hi + 1)))
        f = probe.bld.frame(CMD_GET_OPTIONS, packed_ids(ids))
        seqs.append(f[10])
        await ble_write(probe.client, _write_char(probe.client), f)
        await asyncio.sleep(0.4)
    await asyncio.sleep(3.0)
    for t, code, seq, body in probe.seen:
        if code == STATUS_OK and seq in seqs:
            for fld, wt, v, _ in varints(body):
                if fld >= 1:
                    table.setdefault(fld, []).append(v if isinstance(v, bytes) else str(v))
    return table


async def start74(probe):
    """The decisive measurement: does 74 open a real recording from pre-buffering?

    Reads the capture state (option 15) before and after, waits long enough to
    tell a real recording from a momentary blip, stops, and tells the owner to
    check the gallery: a VID whose duration starts before the press is the
    pre-record buffer converted."""
    print("\nKeep pre-recording ON. After this run: check the camera gallery for")
    print("a VID_ file, and read its duration - buffer included or not is the answer.")
    await asyncio.sleep(3)
    await probe.ask_status()
    await probe.send("START_CAPTURE_WITH_PARAM 74, empty body", CMD_START_WITH_PARAM, listen=3.0)
    print("    ... letting it run 10 s on purpose: a real recording keeps going")
    await asyncio.sleep(10)
    await probe.ask_status()
    await probe.send("STOP after the 74", CMD_STOP, listen=8.0)
    await asyncio.sleep(2)
    await probe.ask_status()


async def optwall_readings(probe):
    print("\nReading the option wall with pre-recording OFF ...")
    a = await option_wall(probe)
    print("  %d option fields answered" % len(a))
    await asyncio.to_thread(input, ">>> turn pre-recording ON in the camera menu, then press Enter ...")
    await asyncio.sleep(3)
    b = await option_wall(probe)
    print("  %d option fields answered" % len(b))
    print("\ndiff (the pre-recording option is here):")
    keys = sorted(set(a) | set(b))
    moved = 0
    for k in keys:
        if a.get(k) != b.get(k):
            moved += 1
            print("  option %d: OFF=%s -> ON=%s" % (k, a.get(k), b.get(k)))
    if not moved:
        print("  nothing moved between 1 and 195: the state is not an option of this wall")


def selftest():
    ok = True

    def check(name, got, want):
        nonlocal ok
        good = got == want
        ok = ok and good
        print("%s %s\n     got  %s\n     want %s" % ("PASS" if good else "FAIL", name, got.hex() if isinstance(got, bytes) else got, want.hex() if isinstance(want, bytes) else want))

    b = Builder()
    # the barrel's static shutdown frame with the framing's first stamp (seq 1):
    # same bytes as BLEBarrel cmdShutdownX5 except the seq slot, which transmit
    # always overwrites before the wire.
    check("shutdown frame matches BLE Barrel cmdShutdownX5 (seq slot stamped 1)",
          b.frame(0xDB),
          bytes([0x10, 0x00, 0x00, 0x00, 0x04, 0x00, 0x00, 0x0DB, 0x00, 0x02,
                 0x01, 0x00, 0x00, 0x80, 0x00, 0x00]))
    # the barrel's wrap: seq 254 gives way to 1, exactly as transmit() does
    b.seq = 254
    check("seq wraps at 254 like the barrel", b.frame(0xDB)[10], 1)
    # what the camera echoes back must read back out of our own frame
    f = b.frame(74, bytes([0x08, 0x01]))
    p = parse_frame(f)
    check("parse round-trip of a 74 frame", (p[0], p[1], p[2]), (74, f[10], bytes([0x08, 0x01])))
    # the console prints what a 200 body carries: option 15 answer = field 15
    check("status body formatting names the option values",
          fmt_body(bytes([0x78, 0x00])), " {15=0}")
    # x5_corpus_options header: ids 11,15,16,20,30,48 packed in field 1
    check("packed ids match the corpus tool's example",
          packed_ids([11, 15, 16, 20, 30, 48]),
          bytes.fromhex("0a060b0f10141e30"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--addr")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--optwall", action="store_true", help="option wall toggle-diff")
    ap.add_argument("--start74", action="store_true", help="does 74 open a real recording from pre-buffering")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())
    if args.scan:
        asyncio.run(find_camera())
        sys.exit(0)
    sys.exit(asyncio.run(session(args, optwall=args.optwall)))


if __name__ == "__main__":
    main()
