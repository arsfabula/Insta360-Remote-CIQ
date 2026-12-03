#!/usr/bin/env python3
"""Probe exact VideoResolution enum IDs on a real Insta360 X6 (UCD2 envelope).

Usage:
  1) Turn on your Insta360 X6 and set it on-screen to Video -> 8K 50fps
     (and make sure your phone/watch is NOT connected to it over BLE).
  2) Read the current record_resolution enum ID over BLE (macOS / Linux):
       uv run --with bleak python3 tools/x6_probe_res.py --ble
     or over the camera's Wi-Fi AP (no dependencies):
       python3 tools/x6_probe_res.py --wifi
  3) Optionally verify setting a specific enum ID on the X6 screen:
       uv run --with bleak python3 tools/x6_probe_res.py --ble --set <ENUM_ID>
"""

import argparse
import asyncio
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta360_proto as proto
import insta360_ucd2 as ucd2

SERVICE_UUID = "0000be80-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000be81-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000be82-0000-1000-8000-00805f9b34fb"

CMD_SET_PHOTOGRAPHY_OPTIONS = 0x09
CMD_GET_PHOTOGRAPHY_OPTIONS = 0x0A


def build_get_resolution_frame(seq, function_mode=proto.FM_NORMAL_VIDEO):
    # GET_PHOTOGRAPHY_OPTIONS (0x0A): {1: [31], 2: function_mode}
    body = proto.PbWriter()
    body.repeated_uint32(1, [proto.OPT_RECORD_RESOLUTION])
    body.enum(2, function_mode)
    return ucd2.build_file_command(seq, CMD_GET_PHOTOGRAPHY_OPTIONS, 1, body.bytes())


def build_set_resolution_frame(seq, resolution_id, function_mode=proto.FM_NORMAL_VIDEO):
    # SET_PHOTOGRAPHY_OPTIONS (0x09): {1: [31], 2: {31: resolution_id}, 3: function_mode}
    opts = proto.encode_photography_options(record_resolution=resolution_id)
    body = proto.encode_set_photography_options(
        option_types=[proto.OPT_RECORD_RESOLUTION],
        photography_options=opts,
        function_mode=function_mode,
    )
    return ucd2.build_file_command(seq, CMD_SET_PHOTOGRAPHY_OPTIONS, 1, body)


def decode_ucd2_reply(frame):
    info = ucd2.describe_frame(frame)
    code = info.get("code")
    payload = info.get("payload", b"")
    # Strip trailing 4-byte CRC from payload slice when frame is complete
    if info.get("complete") and len(payload) >= ucd2.TRAILER_LEN:
        payload = payload[:-ucd2.TRAILER_LEN]

    print(
        f"[RX] type=0x{info['type']:02x} seq={info['seq']} code=0x{code:04x} "
        f"crc_ok={info['trailer_ok']} payload={proto.to_hex(payload)}"
    )
    if payload:
        try:
            described = proto.describe_set_photography_options(payload)
            if described["present"] or described["record_resolution"] is not None:
                res_id = described["record_resolution"]
                fm = described["function_mode"]
                name = proto.RESOLUTION_NAMES.get(res_id, f"NEW/UNMAPPED({res_id})")
                print(
                    f"  ==> record_resolution = {res_id} ({name}) "
                    f"function_mode={fm} option_types={described['option_types']}"
                )
            else:
                print(f"  ==> raw protobuf fields: {proto.decode_nested(payload)}")
        except proto.CodecError as exc:
            print(f"  ==> protobuf decode note: {exc}")


async def run_ble(args):
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError:
        print(
            "ERROR: 'bleak' is not installed.\n"
            "Run with: uv run --with bleak python3 tools/x6_probe_res.py --ble\n"
            "Or install: python3 -m pip install bleak",
            file=sys.stderr,
        )
        return 2

    target = None
    if args.addr:
        target = args.addr
    else:
        print("Scanning BLE for Insta360 X6 (8 s)...")
        devices = await BleakScanner.discover(timeout=8.0, return_adv=True)
        for dev, adv in devices.values():
            name = dev.name or adv.local_name or ""
            uuids = [u.lower() for u in (adv.service_uuids or [])]
            if name.startswith("X6 ") or SERVICE_UUID in uuids:
                print(f"  Found: {name!r} ({dev.address})")
                target = dev
                if name.startswith("X6 "):
                    break

    if target is None:
        print("No Insta360 X6 found. Make sure the camera is ON and disconnected from phone/watch.")
        return 1

    reasm = ucd2.Reassembler()

    def on_notify(_handle, data):
        raw = bytes(data)
        for full in reasm.feed(raw):
            decode_ucd2_reply(full)

    async with BleakClient(target) as client:
        print(f"Connected to {target}")
        await client.start_notify(NOTIFY_UUID, on_notify)

        async def send_frame(label, frame):
            print(f"[TX] {label} ({len(frame)} B): {proto.to_hex(frame)}")
            for chunk in ucd2.split_notifications(frame, limit=20):
                await client.write_gatt_char(WRITE_UUID, chunk, response=True)

        seq = 1
        if args.set is not None:
            await send_frame(
                f"SET record_resolution={args.set} (fm={args.fm})",
                build_set_resolution_frame(seq, args.set, args.fm),
            )
            seq += 1
            await asyncio.sleep(1.0)

        await send_frame(
            f"GET record_resolution (fm={args.fm})",
            build_get_resolution_frame(seq, args.fm),
        )
        await asyncio.sleep(args.listen)
        await client.stop_notify(NOTIFY_UUID)
    return 0


def run_wifi(args):
    host = args.host
    port = args.port
    print(f"Connecting to {host}:{port} over TCP...")
    reasm = ucd2.Reassembler()
    with socket.create_connection((host, port), timeout=5.0) as sock:
        sock.settimeout(0.5)
        seq = 1
        if args.set is not None:
            f = build_set_resolution_frame(seq, args.set, args.fm)
            print(f"[TX] SET record_resolution={args.set} ({len(f)} B): {proto.to_hex(f)}")
            sock.sendall(f)
            seq += 1
            time.sleep(0.8)

        f = build_get_resolution_frame(seq, args.fm)
        print(f"[TX] GET record_resolution ({len(f)} B): {proto.to_hex(f)}")
        sock.sendall(f)

        deadline = time.monotonic() + args.listen
        while time.monotonic() < deadline:
            try:
                data = sock.recv(4096)
                if not data:
                    break
                for full in reasm.feed(data):
                    decode_ucd2_reply(full)
            except socket.timeout:
                continue
    return 0


def main():
    p = argparse.ArgumentParser(description="Read/test VideoResolution enum IDs on Insta360 X6")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ble", action="store_true", help="Connect over BLE (requires bleak)")
    mode.add_argument("--wifi", action="store_true", help="Connect over camera Wi-Fi TCP :6666")
    mode.add_argument("--dry-run", action="store_true", help="Print sample frames without connecting")
    p.add_argument("--addr", help="BLE device address/UUID (optional; auto-scans for X6 otherwise)")
    p.add_argument("--host", default="192.168.42.1", help="Camera Wi-Fi IP (default 192.168.42.1)")
    p.add_argument("--port", type=int, default=6666, help="Camera TCP port (default 6666)")
    p.add_argument("--fm", type=int, default=proto.FM_NORMAL_VIDEO, help="FunctionMode (default 7 = Video)")
    p.add_argument("--set", type=int, default=None, help="Optional: SET record_resolution to this enum ID before GET")
    p.add_argument("--listen", type=float, default=4.0, help="Seconds to listen for replies/notifications")
    args = p.parse_args()

    if args.dry_run:
        f_get = build_get_resolution_frame(1, args.fm)
        print("GET frame:", proto.to_hex(f_get))
        if args.set is not None:
            f_set = build_set_resolution_frame(2, args.set, args.fm)
            print("SET frame:", proto.to_hex(f_set))
        return 0
    if args.ble:
        return asyncio.run(run_ble(args))
    return run_wifi(args)


if __name__ == "__main__":
    sys.exit(main())
