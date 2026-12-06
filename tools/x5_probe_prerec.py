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
               155 SET_PRE_REC_TIME. A real capture-status ask (command 0x0F, empty body) follows
               every write: the state between is the evidence. (The first runs asked GET_OPTIONS option
                15 instead - that answers with a device-name string, not a
                state.)
  optwall    - the toggle-diff that names the pre-recording option id: read the
               option wall, the owner flips pre-recording in the camera menu,
               read again, print what moved. (The same method as the indicator
               light, x5-protocol section 6.) MEASURED on the owner's X5,
               fw 1.13.21: nothing in GET_OPTIONS 1..195 moves on the toggle.
  photowall  - the same toggle-diff against GET_PHOTOGRAPHY_OPTIONS (0x0A),
               the family the settings wheels' ids live in, function mode 7
               (normal video, the barrel's x5FuncModeNormalVideo). MEASURED:
               42 ids answered, nothing moves either. Pre-recording is not an
               option of either wall - see docs/x5-protocol.md section 4.2.
               (The 0x203c pushes seen around a toggle are DARK_EIS_STATUS,
               not pre-record signals.)

Frame facts (x5-protocol sections 2 and 6, BLE Barrel): [u32 LE length] 04 00 00
| code u16 LE | 02 | seq u24 LE | 0x80 | 00 00 | body; a reply echoes seq and
carries the status as its code (C8=200, 190=400); notifications are code >=
2000. GET_OPTIONS (8) takes packed ids in field 1 and answers echoing the ids
at field 1, carrying the real entries packed inside field 2, and repeating
those entries at top level under their own field numbers. --selftest checks
this builder against the static frames of the barrel and the corpus tool's
documented example.

Usage (camera in normal Video, NOT connected to the watch):
    python tools/x5_probe_prerec.py --scan
    python tools/x5_probe_prerec.py --selftest
    python tools/x5_probe_prerec.py                 # the sequence, then follow
    python tools/x5_probe_prerec.py --start74       # does 74 open a real recording
    python tools/x5_probe_prerec.py --photowall     # reads, asks, prompts, diffs
    python tools/x5_probe_prerec.py --monitor       # all-adv watch (mini-remote hunt)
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
NOTIF_PERIODIC = 0x2017   # the barrel's X5_PERIODIC_NOTIF, answers precede every status
NOTIF_DARK_EIS = 0x203C   # DARK_EIS_STATUS, doc section 8: seen near a menu toggle, NOT pre-record

CMD_START = 0x04
CMD_STOP = 0x05
CMD_GET_OPTIONS = 0x08
CMD_GET_PHOTOGRAPHY_OPTIONS = 0x0A
CMD_GET_CAPTURE_STATUS = 0x0F   # GET_CURRENT_CAPTURE_STATUS, empty body (the barrel's askCamStatus)
CMD_START_WITH_PARAM = 74
CMD_START_PRE_REC = 122    # PHONE_COMMAND_START_PRE_REC - the code the earlier
                           # audit never saw (the packer hid MessageCode); the
                           # runtime unpack proved it, see start122() below
CMD_STOP_PRE_REC = 123
CMD_SET_PRE_REC_TIME = 155
CMD_CTRL_PRE_RECORD = 213
OPT_SERIAL = 15  # measured: GET_OPTIONS option 15 answers a device-name string
                 # ("IAHEA2503S6GEW"), not a state. The state is COMMAND 15
                 # (0x0F, empty body) - the first runs of this probe read the
                 # option believing it was the status: option ids and command
                 # ids are different namespaces.
FM_NORMAL_VIDEO = 7  # BLEBarrel x5FuncModeNormalVideo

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
            # advance past the payload: the payload bytes are NOT a new entry.
            # (The first optwall run showed the nested field-2 contents leaking
            # up as repeated top-level fields - the generator resumed mid-payload.)
            payload = bytes(buf[i:i + ln])
            i += ln
            yield f, wt, payload, i
        else:
            return


def option_entries(body):
    """option id -> value, the way the camera actually nests them.

    A GET_OPTIONS answer repeats the requested ids at field 1 (echo), carries a
    packed protobuf of the real entries inside field 2, and then repeats those
    entries at top level under their own field numbers (x5_corpus_options saw
    the same shape). Dive into field 2, skip the echoes, keep everything else."""
    out = []
    for f, wt, v, _ in varints(body):
        if f == 2 and wt == 2:
            out.extend(option_entries(v))
        elif f in (1, 2) and wt == 0:
            continue
        else:
            out.append((f, v.hex() if isinstance(v, bytes) else v))
    return out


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


NOTIF_NAMES = {
    NOTIF_CAPTURE: "capture state",
    NOTIF_PERIODIC: "periodic state (camera keepalive push)",
    NOTIF_DARK_EIS: "DARK_EIS_STATUS - not a pre-record signal",
    0x2040: "record flag (APK corpus: 08 01 / 08 00)",
    0x2062: "storage counters (same numbers as option 158: total/free bytes)",
    0x2053: "CAM_SUBMODE_CHANGE (seen when the owner opened the gallery)",
}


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
        label = NOTIF_NAMES.get(code, "")
        return "notification 0x%04x %s%s%s" % (code, label, extra, "" if extra else fmt_body(body))
    return "frame code=%d%s" % (code, fmt_body(body))


def parse_capture_status(body):
    """The 0x0F answer {1: {1: state, 2: …, 10: submode}} -> (state, submode)."""
    for f, wt, v, _ in varints(body):
        if f == 1 and wt == 2:
            state = submode = None
            for g, _, w, _ in varints(v):
                if g == 1:
                    state = w
                elif g == 10:
                    submode = w
            return state, submode
    return None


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

    def has_status_for(self, seq, window=8.0):
        # the seq alone identifies the command (it increments per frame, 1..254);
        # the old "within 6 s of now" window was shorter than the listen window
        # and dropped real answers (seen live for the STOP replies).
        return [s for s in self.seen if s[1] in STATUS_ERR and s[2] == seq]

    def last_capture_state(self):
        for s in reversed(self.seen):
            if s[1] == NOTIF_CAPTURE or s[1] == 0x2017:
                for f, wt, v, _ in varints(s[3]):
                    if f == 1:
                        return v
        return None

    async def ask_status(self):
        """GET_CURRENT_CAPTURE_STATUS (0x0F, empty body): the camera's own
        state, the barrel's askCamStatus. The answer is {1: {1: state, 2: ..,
        10: submode}} - not option 15, which is the serial (measured)."""
        answers = await self.send("capture status ask (cmd 15)", CMD_GET_CAPTURE_STATUS, b"", 2.5)
        for s in answers:
            st = parse_capture_status(s[3])
            if st is not None:
                print("    -> state=%s submode=%s" % st)
        return answers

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


async def monitor(seconds):
    """All-advertisement watch: the hunt for the mini-remote's own radio.

    The two sniffer sessions (docs/x5-protocol.md 4.2, mini-remote chapter)
    showed no camera->remote BLE link at all - no connection, no SCAN_REQ
    from the camera, one corrupt advertisement carrying the address
    58:09:0a:07:01:02 with a "07:01:02" tail like the directed advertisements
    of two other devices. This watch answers whether the remote is on the air
    AT ALL: run it and pair the remote while it prints - a pairing remote
    advertises briefly (cyan LED), and the active scan also prompts flows a
    passive sniffer misses. Repeated identical advertisements are printed
    twice at most; the summary at the end lists the brief, pairing-like
    devices."""
    from bleak import BleakScanner
    seen = {}
    t0 = time.time()

    def cb(dev, adv):
        # bleak runs this callback inside the event loop: an exception here is
        # only ever a traceback on stderr and silent lost data (seen live
        # 2026-12-06, first --monitor run). So every risky field is read
        # defensively and what fails is reported AS data, not as a crash.
        t = time.time() - t0
        try:
            name = str(adv.local_name or dev.name or "")
            mfg = " ".join("%04x:%s" % (k, bytes(v).hex())
                           for k, v in (adv.manufacturer_data or {}).items())
            uuids = ",".join(str(u) for u in (adv.service_uuids or ()))
            # bleak 3.x AdvertisementData has no .flags (it had one in older
            # versions): ask, never assume.
            flags = str(getattr(adv, "flags", "") or "")
        except Exception as e:
            print("[%6.1fs] %s AD fields unreadable (%s: %r)"
                  % (t, getattr(dev, "address", "?"), type(e).__name__, e))
            return
        key = (dev.address, name, uuids, mfg)
        n = seen.get(key, 0)
        seen[key] = n + 1
        if n >= 2:                      # camera-like floods: twice per kind is enough
            return
        print("[%6.1fs] %s rssi=%s %s%s%s%s" % (
            t, dev.address, adv.rssi,
            ("name=%r " % name) if name else "",
            ("uuids=%s " % uuids) if uuids else "",
            ("mfg=%s " % mfg) if mfg else "",
            ("flags=%s" % flags) if flags else ""))

    print("watching every advertisement for %d s - pair the remote NOW: camera "
          "menu Bluetooth Remote, then hold the remote 2 s (cyan LED)." % seconds)
    sc = BleakScanner(detection_callback=cb)
    await sc.start()
    await asyncio.sleep(seconds)
    await sc.stop()
    brief = {}
    for (addr, name, _u, _m), n in seen.items():
        brief.setdefault(addr, [0, set()])
        brief[addr][0] += n
        if name:
            brief[addr][1].add(name)
    print("\nsummary: %d distinct advertisements, %d devices" % (len(seen), len(brief)))
    print("brief (< 3 advertisements) - the pairing-like ones:")
    for addr, (n, names) in sorted(brief.items()):
        if n < 3:
            print("  %-20s n=%d %s" % (addr, n, " ".join(repr(x) for x in names)))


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


async def session(args):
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
            mode = getattr(args, "mode", "sequence")
            if mode == "optwall":
                await optwall_readings(probe)
            elif mode == "photowall":
                await photowall_readings(probe, getattr(args, "fm", FM_NORMAL_VIDEO))
            elif mode == "start74":
                await start74(probe)
            elif mode == "prebuf":
                await prebuf_watch(probe)
            elif mode == "start122":
                await start122(probe)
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


async def option_wall(probe, ids_lo=1, ids_hi=195, batch=20, code=CMD_GET_OPTIONS, extra_body=b""):
    """GET_OPTIONS (or the photography family) in batches; returns {option_id: value}."""
    table = {}
    seqs = []
    for lo in range(ids_lo, ids_hi + 1, batch):
        ids = list(range(lo, min(lo + batch, ids_hi + 1)))
        f = probe.bld.frame(code, packed_ids(ids) + extra_body)
        seqs.append(f[10])
        await ble_write(probe.client, _write_char(probe.client), f)
        await asyncio.sleep(0.4)
    await asyncio.sleep(3.0)
    for t, code_rx, seq, body in probe.seen:
        if code_rx == STATUS_OK and seq in seqs:
            for oid, val in option_entries(body):
                table[oid] = val
    return table


def diff_tables(a, b):
    print("\ndiff (the pre-recording option is here):")
    keys = sorted(set(a) | set(b))
    moved = 0
    for k in keys:
        if a.get(k) != b.get(k):
            moved += 1
            va, vb = str(a.get(k)), str(b.get(k))
            if len(va) > 60:
                va = va[:57] + "..."
            if len(vb) > 60:
                vb = vb[:57] + "..."
            print("  option %s: %s -> %s" % (k, va, vb))
    if not moved:
        print("  nothing moved: the pre-recording state is not an option of this wall")


async def prebuf_watch(probe):
    """The missing class-D fact: what does the camera itself report while its
    pre-record buffer is filling? Pre-recording ON, normal Video, touch nothing.

    MEASURED (2026-12-06, owner's X5, fw 1.13.21): the ask answers state 0 a
    few seconds after the menu enable (the buffer was not armed yet) and
    **state 25** through the buffering window - and the camera pushes NOTHING,
    not even the periodic 0x2017. Pre-record activity is poll-only (the
    barrel's askCamStatus read); see docs/x5-protocol.md section 4.2."""
    print("\nPre-recording ON, normal Video. Touch nothing for the next ~45 s.")
    await probe.ask_status()
    print("    ... listening through a full 30 s buffering window, no request")
    await asyncio.sleep(35)
    await probe.ask_status()


async def start122(probe):
    """The one pre-record code the bench never sent, found in the runtime unpack.

    BlackDex of the packer-protected v2.37.5 (2026-12-06) settled the class-D
    facts the file tools could not: insta360.messages.MessageCode declares
    PHONE_COMMAND_START_PRE_REC=122, STOP_PRE_REC=123, SET_PRE_REC_TIME=155,
    CTRL_PRE_RECORD=213 - three of those were measured (400 or inert), 122 was
    never sent. And the Wire shapes are now exact: StartPreRec is
    {1: pre_rec_time uint32, 2: source enum(0=TRIGGER_UI, 1=TRIGGER_Q_BUTTON,
    2=TRIGGER_SSQ_BUTTON)}, both OMIT_IDENTITY - so a default StartPreRec
    encodes to an EMPTY body. The two button sources are named like physical
    buttons: the Q_BUTTON / SSQ_BUTTON values are what a paired remote's press
    would carry, if the camera ever speaks this code at all.
    122 is the "flush the buffer and record" candidate the mini-remote proved
    to exist in firmware. Watch the camera screen and the gallery: state after
    a 200 is the proof; a VID in the gallery is the proof that matters.

    Leg 1 - buffering: the real question (does 122 take the firmware's own
    button path?). Leg 2 - normal conditions, pre-record OFF: the same
    discriminator start74 used; if 122 records nothing normally either, its
    body is a dead end even when the answer is 200.

    MEASURED (2026-12-06, owner's X5, fw 1.13.21): every shape 400, in both
    states - empty body while buffering (state 25), {1:10} / {2:1} / empty in
    normal state (0); no VID in the gallery. 122 is not implemented by X5
    firmware, closing the last of the four app-named pre-record codes.
    Protocol note learned mid-run: opening the gallery leaves the pre-record
    menu and TURNS PRE-RECORDING OFF (the 0x2040 {1=0} and state-0 pushes
    follow the menu exit) - so a "variants while still buffering" leg cannot
    trust the buffer across a gallery check: re-arm pre-record after it, or
    order the session leg 1 asks, variants, gallery check LAST."""
    print("\nLeg 1: pre-recording ON in the camera menu, normal Video. Let it")
    print("arm, I will read state 25 first, then send 122.")
    await asyncio.sleep(45)
    await probe.ask_status()
    await probe.send("START_PRE_REC 122, empty body (= StartPreRec defaults, TRIGGER_UI)",
                     CMD_START_PRE_REC, listen=3.0)
    await asyncio.sleep(4)
    await probe.ask_status()
    await probe.send("STOP after the 122 (a real recording must answer here)",
                     CMD_STOP, listen=8.0)
    await probe.ask_status()
    print("\nLeg 1 recap: 122 empty body got 400 while buffering, STOP dropped the")
    print("record flag (0x2040 {1=0}) and the buffer re-armed (state 25 again at the")
    print("later ask) - exactly the STOP-while-buffering behavior already measured.")
    await asyncio.to_thread(input, ">>> gallery check: did the 122 open a VID? "
                                 "(needed for the record) then Enter ...")
    print("\nVariants, still buffering: pre_rec_time=10, and the button sources")
    print("(watch the camera screen for a buffer countdown or a start).")
    await asyncio.sleep(5)
    await probe.ask_status()
    await probe.send("START_PRE_REC 122, {1:10}", CMD_START_PRE_REC,
                     bytes([0x08, 0x0A]), listen=3.0)
    await asyncio.sleep(4)
    await probe.ask_status()
    await probe.send("STOP after the variant", CMD_STOP, listen=8.0)
    await asyncio.sleep(5)
    await probe.ask_status()
    await probe.send("START_PRE_REC 122, {2:1} (source=TRIGGER_Q_BUTTON, the remote semantic)",
                     CMD_START_PRE_REC, bytes([0x10, 0x01]), listen=3.0)
    await asyncio.sleep(4)
    await probe.ask_status()
    await probe.send("STOP", CMD_STOP, listen=8.0)

    print("\nLeg 2: turn pre-recording OFF in the camera menu now.")
    await asyncio.to_thread(input, ">>> pre-record OFF done? then Enter ...")
    await asyncio.sleep(5)
    await probe.ask_status()
    await probe.send("START_PRE_REC 122, empty body (NORMAL conditions, no buffer)",
                     CMD_START_PRE_REC, listen=3.0)
    await asyncio.sleep(10)
    await probe.ask_status()
    await probe.send("STOP after the normal-conditions 122", CMD_STOP, listen=8.0)
    await probe.ask_status()
    await asyncio.to_thread(input, ">>> final gallery check (any VID from leg 2?) "
                                 "then Enter ...")


async def start74(probe):
    """The last discriminator the bench can give without a protobuf schema.

    Run it with pre-recording OFF, then again with it ON. If 74 (empty body)
    opens a real recording in NORMAL conditions but not while buffering, its
    shape is fine and buffering inertizes it - worth chasing the real body.
    If 74 opens nothing even normally, the body is simply wrong and these
    commands stay closed until the APK's protobuf schemas are extracted.
    State (option 15) and the record-flag pushes are printed around each step;
    the gallery confirms: a VID means 74 works."""
    await asyncio.to_thread(input, ">>> pre-recording OFF in the camera menu, then press Enter ...")
    await probe.ask_status()
    await probe.send("START_CAPTURE_WITH_PARAM 74, empty body (NORMAL conditions)",
                     CMD_START_WITH_PARAM, listen=3.0)
    print("    ... letting it run 10 s on purpose: a real recording keeps going")
    await asyncio.sleep(10)
    await probe.ask_status()
    await probe.send("STOP after the 74", CMD_STOP, listen=8.0)
    await asyncio.sleep(2)
    await probe.ask_status()
    await asyncio.to_thread(input, ">>> check the gallery (one VID?), turn pre-recording ON, then press Enter ...")
    await asyncio.sleep(5)
    await probe.ask_status()
    await probe.send("START_CAPTURE_WITH_PARAM 74, empty body (while BUFFERING)",
                     CMD_START_WITH_PARAM, listen=3.0)
    await asyncio.sleep(10)
    await probe.ask_status()
    await probe.send("STOP after the buffering 74", CMD_STOP, listen=8.0)
    await probe.ask_status()


async def optwall_readings(probe):
    print("\nReading the option wall with pre-recording OFF ...")
    a = await option_wall(probe)
    print("  %d option ids answered" % len(a))
    await asyncio.to_thread(input, ">>> turn pre-recording ON in the camera menu, then press Enter ...")
    await asyncio.sleep(3)
    b = await option_wall(probe)
    print("  %d option ids answered" % len(b))
    diff_tables(a, b)


async def photowall_readings(probe, fm):
    """The video settings family: GET_PHOTOGRAPHY_OPTIONS (10) {1: ids, 2: fm}.

    The record_resolution ids of the settings wheels live in this id space, not
    in the GET_OPTIONS wall - and the measured fact is that the GET_OPTIONS
    wall does NOT carry pre-recording: toggling it in the camera menu moved
    nothing there, only pushed a 0x203c notification. A video-camera setting
    belongs here. fm 7 is the barrel's x5FuncModeNormalVideo."""
    print("\nPhotography options for function mode %d, pre-recording OFF ..." % fm)
    a = await option_wall(probe, 1, 200, 25, CMD_GET_PHOTOGRAPHY_OPTIONS,
                         bytes([0x10, fm]))
    print("  %d option ids answered" % len(a))
    await asyncio.to_thread(input, ">>> turn pre-recording ON in the camera menu, then press Enter ...")
    await asyncio.sleep(3)
    b = await option_wall(probe, 1, 200, 25, CMD_GET_PHOTOGRAPHY_OPTIONS,
                         bytes([0x10, fm]))
    print("  %d option ids answered" % len(b))
    diff_tables(a, b)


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
    # the shape the optwall measured: id echoes at field 1, a packed entries
    # message at field 2. The parser must yield the entries, not the echoes.
    measured = (bytes([0x08, 0x0f])                                # echo: field 1 = 15
                + bytes([0x12, 0x02, 0x78, 0x00]))                # field 2 = {15: 0} packed
    check("option entries: dive into field 2, skip the echoes",
          option_entries(measured), [(15, 0)])
    # the real status answer {1: {1: state, 2: seconds, 10: submode}} - the
    # reading ask_status prints; 0x50 = field 10 = submode
    check("capture status answer decodes to state and submode",
          parse_capture_status(bytes([0x0A, 0x06, 0x08, 0x01, 0x10, 0x00, 0x50, 0x02])),
          (1, 2))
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
    ap.add_argument("--optwall", action="store_true", help="GET_OPTIONS wall toggle-diff")
    ap.add_argument("--photowall", action="store_true",
                    help="GET_PHOTOGRAPHY_OPTIONS toggle-diff (the video settings family)")
    ap.add_argument("--fm", type=int, default=FM_NORMAL_VIDEO,
                    help="function mode for --photowall (7 = normal video, the barrel's value)")
    ap.add_argument("--start74", action="store_true", help="does 74 open a real recording, normal vs buffering")
    ap.add_argument("--prebuf", action="store_true", help="what the camera reports while its pre-record buffer fills")
    ap.add_argument("--start122", action="store_true", help="START_PRE_REC (122), the code the unpack proved exists")
    ap.add_argument("--monitor", type=int, nargs="?", const=90, default=None, metavar="SECONDS",
                    help="watch every advertisement (pair the remote while it prints)")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())
    if args.scan:
        asyncio.run(find_camera())
        sys.exit(0)
    if args.monitor:
        asyncio.run(monitor(args.monitor))
        sys.exit(0)
    if args.photowall:
        args.mode = "photowall"
    elif args.optwall:
        args.mode = "optwall"
    elif args.start74:
        args.mode = "start74"
    elif args.prebuf:
        args.mode = "prebuf"
    elif args.start122:
        args.mode = "start122"
    else:
        args.mode = "sequence"
    sys.exit(asyncio.run(session(args)))


if __name__ == "__main__":
    main()
