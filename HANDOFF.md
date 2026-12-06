# Handoff: Insta360 Garmin protocol extraction (for the next AI)

Author context: this work was started on a Linux PC. The original author's
machine cannot run the Garmin Connect IQ SDK (broken install), so dynamic
tests must be done with the PC's raw BLE adapter (no Garmin SDK). Final
reintegration (step 4) happens on a separate Windows PC. This document is the
single source of truth for continuing.

> **Update 2026-11-08, the axis of the model (closing)** — the three artefact sites of the
> axis answer at their tell instead of by silence, and the rung **S-31 closes as a measured
> negative** (the transport's `[hook] sent n=… left=…` / `[hook] refused ceiling=10 sent=10`
> line is the tell of the forcing; the notification half is refused by the design of the axis,
> and no acceptance of this axis closes on a reply — EF-22). Closed at the artefacts, on `main`,
> nothing pushed (commits `445e166`, `ec1155f`, and the tree of the third fix):
>
> - the gate of the menu decides and prints the measured cell of the model **once, above**
>   `switch (BLEBarrel.menuLevel)`, so the four levels pass the tell (delegate :564 / :565 today);
> - the selection of the entry `MenuLevel` gives back the value that names no frame, so a visit
>   of the axis costs no write of the family in force (the new `case` at delegate :1133, mirroring
>   the choice site at :806);
> - the armings of the Burst and of the Interval stop read the **key of the cell** of the row in
>   force beside the id of the X5 — `PhotoBurst`, `PhotoInterval` (delegate :1045 and :938) —
>   and the Starlapse stays keyed to `v12` (:954), since an entry of that cell is `official`,
>   its selection answers `[refused]` and its press never exists.
>
> The delegate as it sits: **1328 lines / 77 107 o / sha1 `2302042a053848fc8484860b3261fe65947d65b7`**
> (128/128 braces, 656/656 parentheses; the CRLF working copy answers 78 434 o). Unchanged by this
> work: `BLE Barrel/BLEBarrel.mc` at 2938 lines / 78 808 o / sha1 `538d4972077aca8dbda055514ac7024dadff88f0`
> and `Capacites Barrel/source/Capacites.mc` at 579 lines / 22 252 o / sha1 `b0cede5f…`, the emitter
> still answering **18 controls** and regenerating the module byte-for-byte. The **gate of this axis is the
> `monkeyc.bat` of the SDK 9.1.0** (`connectiq-sdk-win-9.1.0-2026-03-09-6a872a80b`, `-d epix2pro51mm` for the host
> gate, `-d epix2pro51mm_sim -w` for the simulator device): the bench stays on that SDK with the s132 5.1.0 dongle
> firmware and the newer SDKs carry the problem of the nRF52840 dongle of this bench, so the 9.3.0 route answers the
> workstation only and grades no rung (item 164); the two routes carry the same program, **Data 16 793 o + Code 28 850
> o = 45 643 o** on both, the totals of a `.prg` not being comparable (note 51). Their VS Code program `OneR remote\bin\OneRremote.prg`
> answers **Code 28 771 o**, 79 o under the tree of the axis, at an mtime of 17:16 against the 18:40 of the gate's artefacts —
> **it predates the three fixes and owes a rebuild before any paste**: a tell pasted on that program answers an older
> artefact and grades no rung of this axis (item 106, note 21). The bound of a family
> forced is `const HOOK_WRITE_CEILING = 10;` at `BLE Barrel/BLEBarrel.mc:146`, asked at the two send
> sites of that artefact, the counter back at nothing at a fresh bond. Two sites stay **findings, not
> fixes**: the classification of the bond can never name the X4 Air (`deviceName.substring(0, 7).equals("X4 Air")`
> at `BLE Barrel/BLEBarrel.mc:2583` today, seven characters against six) and the opener of a resolution
> submenu of a model of the matrix stays keyed on the X5 datum `v0` (delegate :1217, the call at :1230) —
> no measured datum says that such a menu opens one. **What is still owed is a paste of the simulator the
> user starts, ONE session per tell**: the choice `forceoff` of the axis with ONE entry of the X5 and ONE
> press of start (S-36, the state print answering `[hook] forced=false model= level=-1 sent=0` and then no
> `[hook] sent` of that press and no refusal at all), and a forced session kept past the bound then ONE
> re-connect (S-32, the line `[relink]` answering with the model and the level it detects and the count of
> the family at nothing). **All three sessions of the row S-37 have now been made** and its three faces
> answer at their tell while its verdict stays owed: the Interval session of the ONE X (items 168 and 169)
> gives the first `[hook] sent n=1 left=9` of the family of a model forced after a reset of the submenu
> and arms the stop of an Interval **by the key** of its cell (`[stop] cmd=23 declared=18 body=2` beside
> the `[stop2]` bytes of the library's stop of a Timelapse, the arming at delegate :938 and the pick site
> at :1306…:1309); the Burst session of the X4 Air (items 170 and 171) answers the tier, the key and the
> shape at the selection and then the press of start at the site that picks the frame, `[cap] photo=true
> burst=true slp=false frame=16` beside `[shape] o1p4 cmd=3 declared=16 body=0`, which pins that paste at
> the tree of item 162 and reaches the cell by `selKey.equals("PhotoBurst")` at delegate :1045; and the
> Starlapse session of the X4 Air (item 172) answers the refusal face, `[tier] id=o1p2 model=X4 Air
> tier=official key=` with the key answering the empty String beside `[refused] id=o1p2 tier=official
> model=X4 Air`, so that refusal costs the family nothing and the press of that entry never existed to
> arm. The row keeps its verdict owed to the receipt at a camera of a model of the matrix over BLE (the
> finding of item 47) and to the attribution of one report of a new opening to one frame of such a model.
> Two wordings of that tell moved on the bytes of the artefact, never on a decision of the test:
> `cmdSetPhoto` and `cmdSetPhotoBurst` are the SAME 16 octets (`BLE Barrel/BLEBarrel.mc:229` and :231,
> command 3, empty body), so the flag names the arming and no size of a frame does (item 171); and NO
> `[st]` line exists anywhere in the tree, the thirteen modules of the repository answering none at HEAD,
> so the stop rule of that tell reads the `[stop]`/`[stop2]` pair beside the `[obs]` family of the bond
> (item 172). Item **165** of that file draws the protocol of those sessions — the setup is made OUTSIDE
> the graded session (note 30), ONE selection is graded per session (note 33), an absence never grades
> (criterion 14) and a refusal re-runs rather than being read; the pin of a screen is the paste of its
> build log, item 164's rule. The items **166**…**172** read seven pastes of it: S-29 is **Green at its
> tell** (the gate answers a model of the level 1 — the X3 — and the level-2 face of the X4 Air answers on
> the artefact of the axis), the second and third visits of the submenu of `MenuLevel` carry a fresh
> ceiling and take another model, the ONE X answers the 9 entries of its row of the matrix, and the
> interval session of that model gives the first `sent n=1` of a family forced after such a reset and the
> stop armed by the key. S-35's verdict moved once, at the interval session of the ONE X, and no other
> reading of the axis re-marks a rung (item 106, note 21). The decisions of this axis sit at **items
> 160…172** of
> `…\Documents\Default Project\Insta360 Remote\Cahier-des-charges-CIQ-decisions-20261108.md`; the ladder of §11.4 of `Cahier-des-charges-CIQ.md` keeps **38 rows, S-0…S-37**, and
> adds none. Out of scope by design: the X6/UCD2 hardware leg (no camera of that model on this bench) and the
> `0b` keepalive fork.
>
> **Update 2026-11-08** — the branch `feature/x6-ace-go` was finished and
> merged into `main` (fast-forward, pushed); the branch is deleted both locally
> and on GitHub. `main` is the only branch, at the work described below. The
> `BLE Probe` app was
> removed from the repo (commit `1cf039d`) and the `Framing Probe` bench
> artifacts likewise: both are archived dead ends in the scratch area
> (`...\Documents\Default Project\Insta360 Remote\Archive\Probes-20261108\`,
> see its README for the verdict). The framing question — can a >20-byte
> camera answer reach the watch leg — is answered NO by the v10 run:
> continuation bytes arrive as separate text pushes, never as the tail of the
> head; battery and storage stay out of reach through the options. Do not
> rebuild either probe.

## 1. Goal

Reverse-engineer the **watch <-> Insta360 camera BLE protocol** used by the
official Insta360 Connect IQ app, so that `BLE Barrel/BLEBarrel.mc` (and the
`Capacites Barrel`) can be extended with commands and capability values that
are currently missing (X4 / X5 / GO Ultra support, full mode set).

Official app (closed source):
`https://apps-developer.garmin.com/apps/18293a9e-d16f-42d7-ab90-73a47510f46e`
Store listing: `https://apps.garmin.com/en-US/apps/18293a9e-d16f-42d7-ab90-73a47510f46e`
Version at time of writing: 4.27.2 (CIQ 5.1.1 build, target epix Pro Gen 2).

## 2. Repository layout (relevant)

```
BLE Barrel/BLEBarrel.mc          # the BLE client: GATT UUIDs, cmd* byte arrays, UCD2 framing
BLE Barrel/README.md             # partial protocol spec (16-byte envelope + protobuf)
tools/insta360_proto.py          # Python reference codec (golden-tested)
tools/insta360_ucd2.py           # X6 UCD2 envelope codec
tools/ciq_arrays.py              # parses cmd* arrays out of BLEBarrel.mc
tools/test_golden.py             # golden byte tests
tools/prg_dump.py                # NEW: .prg container parser (CIQ 3/4/5)
Capacites Barrel/                # per-camera capability model (provenance tags)
OneR remote/, OneR remote DF/    # shipped widget + datafield
# BLE Probe and Framing Probe are no longer in the repo: archived dead ends
# in the scratch area (Archive\Probes-20261108), see the update note above.
```

## 3. How to obtain the official app's .prg

The store serves a per-device binary. The download URL pattern (captured from
Garmin Express logs) is:

```
https://services.garmin.com/appsLibraryBusinessServices_v0/rest/apps/
  18293a9e-d16f-42d7-ab90-73a47510f46e/
  versions/<versionId>/binaries/<productId>
  ?customerId=<id>&unitId=<id>&currentFirmware=<fw>
```

- `<versionId>` for 4.27.2: `ff40061d-961e-4937-aadb-1d72f1e9168d`
- `<productId>` is the device product code, e.g. `epixpro51`. Use the code that
  matches the test watch so the binary's device table matches.
- The file is wrapped: first u4 = wrapper size (29), then 4+4+4+16+1 bytes, then
  the inner PRG starts at offset `4 + wrapper_size` (0x21 in our capture).

If the direct URL stops working, fall back to:

- Android Connect IQ Store app cache + `adb` (no root needed on most builds), or
- Garmin Express on Windows + Process Monitor filtered on `Path ends with .prg`.

Keep the downloaded `.prg` OUT of the public git repo (store ToS).

## 4. Parsing the .prg (already implemented)

`tools/prg_dump.py <file.prg> [flags]`:

```
--sections          section list (default on)
--head / --entry / --permissions
--classes           class defs + fields
--strings           string pool (521 entries)
--containers        structured containers (57 entries)
--arrays            byte arrays from ByteArray/Array fields
--proto             filter strings to protobuf message names
--grep SUBSTR       filter strings/classes
--out DIR           write strings.txt / classes.txt / containers.txt
```

Section layout (CIQ 5.1.1, all big-endian except the store wrapper):

```
0x21  HeadVersioned (33)
0x4a  EntryPoints (38)        # 1 entry, type=App, uuid 72a36e85-...
0x78  Data (51059)           # class defs + string pool + containers
0xc7f3 Code (135515)         # P-code
0x2d956 CodeTable (2)        # EMPTY -> release build, no source paths
0x2d960 LinkTable (2402)     # Toybox imports
0x2e2ca Resources (5424043)  # icons/layouts/strings
0x55a67d Permissions (14)
0x55a693 Exceptions (182)
0x55a751 Settings (0)
0x55a759 DevSignature (1540)
0x55ad65 AppStoreSig (512)
0x55af6d End
```

Data section format (CIQ 5.x, unified v1/v2 class defs): see the Kaitai spec
`ciq.ksy` from anvilsecure/garmin-ciq-app-research. Key points:

- sentinel byte 0xc1 (v1) or 0xc2 (v2), then 3-byte fragment `a5 5d ef`.
- v2 class def: flags u1, then conditionally extends/static/parent/module offsets,
  app_types u2, nfields u2, then nfields * 9-byte field defs.
- field: code_offset u4 (symbol = code_offset>>8, type = code_offset&0xF,
  flags = (code_offset>>4)&0xF), type_raw u1 (v2 only), field_value u4.
- data entries: 0x01 = string_def (length u2, data size length+1),
  0x03 = container_def (len_data u4 + data), 0xc1/0xc2 = class_def.
- There is 0x00 padding between entries.

## 5. Protocol findings so far

Already in `BLE Barrel/BLEBarrel.mc` / `tools/`:

- GATT service `0000BE80-0000-1000-8000-00805F9B34FB`, write char BE81, notify BE82.
- 16-byte envelope: `LL LL 00 00 04 00 00 XX 00 02 SS SS 00 80 00 00 | PB`
  (04 = command, 05 = keep-alive), protobuf body.
- Camera->watch codes: 06 saving, 10 record started/ended, 0a photo, C8 OK, f4 busy.
- X5 notification constants: 0x2053 sub-mode, 0x2010 capture status, 0x2040 record state,
  0x2003/0x2004 battery, 0x2006/0x2007 storage, ...
- X6 uses UCD2 envelope (`tools/insta360_ucd2.py`).
- GPS telemetry frame layout documented in `BLE Barrel/README.md`.
- `cmdHighlight`/`cmdTrackThat` embed `com.insta360.keyTime.highlight` / `.trackThat`.

New findings from the official .prg (this work):

- `cmdStartRec` / `cmdStopRec` protobuf payloads are **byte-identical** to the
  official app's stored constants -> codec validated.
- No complete frame is stored as a constant: the 16-byte header (length, seq) is
  built at runtime in P-code. The frame builder is the primary RE target.
- Resolution/mode settings commands (`cmdSet*`) are NOT stored as constants:
  the official app builds them dynamically from option tables -> settings path is
  the secondary RE target.
- Protobuf message dictionary (strings in the Data section, 54 message names):
  `BatteryStatus`, `ButtonFollowOptions`, `ButtonPressOptions`, `CameraCaptureStatus`,
  `CaptureStatus`, `ChargeboxConnectedStatus`, `CheckAuthorization (+Resp)`,
  `ExposureOptions`, `ExtraMetadata`, `GetActiveSensorDevice (+Resp)`,
  `GetCurrentCaptureStatusResp`, `GetOptions (+Resp)`, `GetPhotographyOptions (+Resp)`,
  `GyroFilterConfig`, `GyroInfo`, `IntervalRecInfo`,
  `NotificationAuthorizationResult`, `NotificationBatteryUpdate`,
  `NotificationCaptureStopped`, `NotificationCardUpdate`, `NotifyCameraSubMode`,
  `Options`, `Photo`, `PhotographyOptions`, `Sensor`, `SetActiveSensorDevice (+Resp)`,
  `SetKeyTimePoint (+Resp)`, `SetOptions (+Resp)`, `SetPhotographyOptions (+Resp)`,
  `StartCapture (+Resp)`, `StartTimelapse (+Resp)`, `StopCapture (+Resp)`,
  `StopTimelapse (+Resp)`, `StorageState`, `TakePicture (+Response)`, `TempState`,
  `Video`, `WifiChannelList`, `WifiInfo`, `WindowCropInfo`.
- Option key strings (camera settings dictionary, for Capacites Barrel):
  `assistive_grid_enable`, `dark_eis_enable`, `dark_eis_enable_global`,
  `double_click`, `double_zoom_enable`, `enableInternalFlowstate`,
  `enableInternalSplicing`, `flowstate_base_enable`, `flowstate_horizon_enable`,
  `freeframe_grid_enable`, `long_battery_mode_enabled`, `mctf_enable`,
  `metering_enable`, `metering_enable_global`, `preview_mctf_enable`,
  `preview_sport_mode_enable`, `quick_capture`, `sport_mode_enable`,
  `video_flowstate_base_enable`, `cache_capture_enable`, `shutdown_double_click`, ...
  plus version keys: `ble_version`, `box_bt_version`, `box_ota_pkg_version`,
  `box_version`, `bt_remote_version`, `go3_version`, `ota_pkg_version`,
  `passwd_version`, `isInstaPanoEnabled`.
- App classes: `Insta360GarminApp`, `Insta360GarminConnectMenuDelegate`,
  `Insta360GarminSearchView`, `Insta360GarminAuthorizationDelegate`,
  `Insta360GarminChronographSearchView`, `Insta360GarminConnnectingDelegate`.
- GATT service UUID string: `0000BE80-0000-1000-8000-00805F9B34FB`.

## 6. What remains (next steps)

### 6.1 Ghidra P-code decompilation (step 2)

- Install Ghidra + the `anvilsecure/GhidraGarminApp` SLEIGH processor/loader.
- Load `insta360-epixpro51.prg`. The loader handles CIQ 5.x class defs.
- Targets (in priority order):
  1. Frame builder: find `BluetoothLowEnergy.writeCharacteristic` call sites via the
     LinkTable/ClassTable, decompile the surrounding function -> exact header layout,
     sequence counter, keep-alive (05) cadence, any checksum/trailer.
  2. Notification handler: search P-code immediates for 0x2003, 0x2006, 0x2010,
     0x2040, 0x2053 -> confirm/complete camera->watch codes and parsing.
  3. Settings path: how option tables are serialized into protobuf (to obtain the
     missing `cmdSet*` resolutions/modes).
  4. X4/X5/GO Ultra specifics: any model-gated branches.
- Note: CodeTable (PC2Line) is empty (2 bytes) -> no source paths; rely on
  symbol names from the Data string pool.

### 6.2 Dynamic verification (step 3)

- Constraint: Garmin SDK does NOT work on the original Linux PC. Do NOT depend on
  it. Use the PC's raw BLE adapter directly.
- Insta360 LBS uses NoBonding/NoEncryption -> a passive BLE sniffer (nRF52 dongle
  + Wireshark) captures the full plaintext traffic between the official app and
    the camera. Validate each statically discovered command against real captures.
- Alternatively, replay commands with the archived `BLE Probe` ladder
  (`Archive\Probes-20261108` in the scratch area) — for replay of proven
  commands only; the framing rungs it chased are a dead end.
- Rule from Probe.mc: a reply (code 0xC8) proves the camera holds a value; only a
  pushed notification (0x8275/0x8293/0x8208/0x8256) proves it acted.

### 6.3 Reintegration (step 4) -- on the Windows PC

- Add new commands to `BLE Barrel/BLEBarrel.mc` (cmd* arrays) + update
  `tools/insta360_proto.py` / `insta360_ucd2.py`.
- Add golden tests in `tools/test_golden.py` (must reproduce byte-for-byte).
- Update `Capacites Barrel` with OFFICIAL-tagged values (provenance per its README).
- The `BLE Probe` ladder is archived: not extended, not rebuilt.
- Update `tools/README.md` and `BLE Barrel/README.md`.
- Run `tools/audit_commands.py` and `tools/verify_tables.py`.

## 7. Constraints / notes for the next AI

- Do not commit the official .prg or extracted proprietary blobs to a public repo.
- Class defs use the v2 (0xc2) format with flags; v1 (0xc1) also appears (24 of them).
- There is NO Symbols section in this build; symbol names live in the Data string
  pool, and Toybox symbols are resolved via the LinkTable + the SDK's symbol table.
- `tools/prg_dump.py` is the canonical parser; extend it rather than rewriting.
- When in doubt about a CIQ format detail, consult the Kaitai spec
  `ciq.ksy` (anvilsecure/garmin-ciq-app-research) before guessing.

## 9. Step 2/3 deliverables (done on the Linux PC)

### 9.1 P-code disassembler — `tools/prg_disasm.py`

```
python tools/prg_disasm.py insta360-epixpro51.prg --out ./prgdisasm
```

Outputs:

- `disasm.txt` — full listing (46 927 instructions, 887 methods, 29 unknown opcodes).
- `methods.txt` — method map: `code_offset  class_off  symbol  flags`.
- Method entries are marked `### METHOD entry @code+0xXXXX`.

Key analysis results:

- Frame builder candidates (methods using `newba` + byte 0x80 via `ipush2 128`):
  `@code+0x166a1` (symbol 1396) and `@code+0x16c85` (symbol 1403) in class 0x4a30.
  These are byte-array transforms (bit packing, 0x7f/0x80 masking) — likely CRC or
  varint helpers, not the frame builder itself.
- The main protocol class is at data offset 0x2346 (21 methods, symbols 242/694-719).
  None of its methods use `newba`+`aputv` with the envelope constants, which suggests
  the frame is assembled in a helper or via a different code path (possibly a shared
  utility class). Further Ghidra decompilation is needed to confirm.
- `spush` immediates (1638 occurrences) are small indices (136-199), NOT offsets into
  the Data string pool. They are likely symbol/resource indices resolved at runtime.
- Only 11 occurrences of `ipush2 128` (0x80) in the entire code section.

Recommendation: use Ghidra + GhidraGarminApp for full decompilation; the disassembler
listing is the search index (grep for `newba`, `aputv`, `invoke`, immediate 0x04/0x80).

### 9.2 Dynamic BLE probe — `tools/ble_probe.py`

Uses gatttool (no Garmin SDK, no Python BLE library needed):

```
# 1. find the camera
python tools/ble_probe.py --scan

# 2. discover characteristic handles
python tools/ble_probe.py --addr AA:BB:CC:DD:EE:FF --discover

# 3. send a command and listen for notifications
python tools/ble_probe.py --addr AA:BB:CC:DD:EE:FF \\
    --write-handle 0xXXXX --cccd-handle 0xYYYY \\
    --cmd "0e 00 00 00 04 00 00 04 00 02 00 01 00 80 00 00 08 01" \\
    --listen 5
```

Constraints (from original Linux PC):

- Garmin SDK is broken on this machine; do not depend on it.
- Camera must be powered on and discoverable; the watch must NOT be connected
  (Insta360 LBS allows only one central at a time).
- Insta360 LBS uses NoBonding/NoEncryption -> gatttool default sec-level=low works.
- Rule from Probe.mc: a reply (0xC8) proves the camera holds a value; only a
  pushed notification proves it acted.

```
# parse the official app
python tools/prg_dump.py insta360-epixpro51.prg --sections --head --entry --permissions

# list protocol-relevant strings
python tools/prg_dump.py insta360-epixpro51.prg --strings --grep enable

# protobuf message names
python tools/prg_dump.py insta360-epixpro51.prg --proto

# containers (device/resolution tables)
python tools/prg_dump.py insta360-epixpro51.prg --containers

# dump everything to a folder
python tools/prg_dump.py insta360-epixpro51.prg --out ./prgdump
```

## 11. Decompilation attempt (Ghidra + GhidraGarminApp)

### Setup status

- Ghidra 12.2 downloaded and extracted to `/tmp/ghidra_install/`.
- JDK 25 (Temurin) downloaded and extracted to `/tmp/jdk-25.0.5+8/`.
- GhidraGarminApp extension built from source against Ghidra 12.2:
  `distributeExtension` succeeded -> `ghidra_12.2_PUBLIC_20261031_GhidraGarminApp.zip`.
- Extension installed in both `~/.ghidra/.../Extensions/Ghidra/GhidraGarminApp/` and
  the Ghidra install's `Extensions/Ghidra/GhidraGarminApp/`.

### Blockers

- The extension's language definition (`data/languages/garminvm.ldefs`) has the
  `<language>` element commented out. Uncommenting it requires also compiling
  the SLEIGH spec (`garminvm.sinc` -> `garminvm.sla`), which needs the Ghidra
  SLEIGH compiler (`support/sleigh`).
- Even with the extension fully working, Ghidra produces **pseudocode (C-like)**,
  not Monkey C. Reconstructing 1045 methods of compilable `.mc` source from
  pseudocode is a manual effort that cannot be automated.
- The extension is in beta state (processor name "skel", commented-out language).

### What was produced instead

- `tools/prg_disasm.py` + `disasm.txt`: full P-code listing (46 927 instructions).
- `tools/prg_dump.py`: Data section parser (236 classes, 521 strings, 57 containers).
- `Insta360GarminApp_decompiled.mc`: structural skeleton (class/method map,
  string constants, command IDs, notification codes, state variables).
  **This is NOT compilable Monkey C** — it is a reference document.

### Recommendation

For actual decompilation, use Ghidra GUI on a machine with a display:

1. Install Ghidra 12.2 + the built extension.
2. Uncomment the language definition and compile the SLEIGH spec.
3. Import the .prg, run the decompiler on individual methods.
4. Manually translate pseudocode to Monkey C.

Camera: `B8:2D:28:F3:A5:AC` (X5 3S6GEW), BLE service `0000BE80-...`.

GATT layout (discovered):

- BE81 write char: handle 0x0029, value handle 0x002a, properties 0x0a (read+write)
- BE82 notify char: handle 0x002b, value handle 0x002c, properties 0x10 (notify)
- BE83 read char: handle 0x002e, value handle 0x002f, properties 0x02 (read) -> value `11 22 33 44`
- CCCD for BE82: handle 0x002d

Verified commands (from BLEBarrel.mc, byte-identical to the barrel):

- `cmdStartRec` (`12 00 00 00 04 00 00 04 00 02 ff 00 00 80 00 00 08 01`):
  camera responds with notification `10 00 00 00 04 00 00 17 20 02 ff 8a 43 f4 00 00`
  (command acknowledged; 0x17 0x20 = capture-status push).
- `cmdStopRec` (`12 00 00 00 04 00 00 05 00 02 ff 00 00 80 00 00 10 01`):
  camera returns to idle keep-alive (05).
- `cmdSetPhoto` (`10 00 00 00 04 00 00 03 00 02 ff 00 00 80 00 00`): accepted.
- `cmdApply` (`10 00 00 00 04 00 00 0f 00 02 ff 00 00 80 00 00`): accepted.
- `cmdGetBatStor` (`14 00 00 00 04 00 00 08 00 02 ff 00 00 80 00 00 08 0b 08 14`): accepted.

Keep-alive states observed:

- `07 00 00 00 05 00 00` = idle
- `07 00 00 00 0b 00 00` = recording (or non-idle)
- `10 00 00 00 04 00 00 17 20 02 ff 8a 43 f4 00 00` = capture-status push (0x17 0x20)

Conclusion: every command in the barrel is accepted by the real X5 camera. The codec and
envelope are correct. The exact state machine (which commands trigger which transitions)
requires further investigation (step 2/4).

## 19 nov. — a second X6 user reports; the X6 GATT table is bigger than we knew

A store user (X6 + Venu 4, building a personal Connect IQ app for the X6 — time sync
for GPS overlays, video-mode selection, start/stop) sent his findings. He confirmed
the widget starts recording on his real X6 — an independent field confirmation of
plain start/stop control on X6.

Corroborations (nothing to change on our side):

- UCD2 replaces the X3/X4/X5 framing on X6's BE81/BE82; magic/version/0x0C/type
  0x04-0x05/8-bit counter/uint32 length — as documented.
- He read byte 5 as "header length 0x0C": it is a constant flags byte; 12 coincides
  with the header size. The trap holds.
- His "affine CRC-like check value with no standard CRC-32 match" is the wall we
  solved: poly `0x04C11DB7`, init `0xFFFFFFFF`, no reflection, no final xor, each
  input byte xored into the LOW byte of the state, 4×8 MSB-first steps, appended
  little-endian, covering from byte 7 inclusive. His word "affine" is exactly the
  form the shipped `ucd2SeqXor` table exploits.
- Phone-side session start from an iPhone HCI capture: `0xF0`, then `0xF1` with a
  65-byte uncompressed EC P-256 public key (ECDH), then encrypted frames with an
  extended 43-byte header. `0xF0`/`0xF1` = 240/241 in the command table
  (`ENCRYPT_CAPABILITY_QUERY` / `ENCRYPT_KEY_EXCHANGE`). Note: the shipped widget
  sends neither, and the camera answers — the ECDH leg is the phone app's encrypted
  session, not a precondition for control. His camera ignoring his frames is the
  expected symptom of an invalid trailer, not of missing auth.
- Connect IQ's 23-byte ATT MTU truncating notifications at 20 bytes: same wall as
  ours (docs/x5-protocol.md §2.4, §6).

New to us, unverified here:

- Beyond BE81/BE82/BE83, the X6 exposes **BE84/BE85 and BE86/BE87** — two
  read-write + notify pairs the official app never touches during connection.
  Candidate for a probe when a real X6 is on the bench: unauthenticated remote
  channel? preview/stream leg? Nothing observed on our X5 survey.

The reply sent to him (same day) covers: the CRC parameters, the sequence-restamp
and 0x0C traps, "F0/F1 not required", the fact that the source is already public
(`BLE Barrel/BLEBarrel.mc`, `tools/ucd2_crc.py`, golden frames in
`tools/test_golden.py`, `docs/x5-protocol.md`), and an invitation to map
BE84–BE87 and share findings on time sync.

## 20 nov. — the store's first crash report, and the level-0 wheel

Opened the SDK's ERA viewer (`bin/era.jar`, SDK 9.3) with the developer account —
first live look at the store's own error reports. The listing answers under its
FR name **"Télécommande One R"** (the store translates the name for FR); an
ERA search for "Insta360 Remote" finds nothing, the entry is the old One R one.

One report, app version **1.0.0**, one occurrence 19 nov., **Forerunner 970**
fw 19.23, language fre:

```
Error: Invalid Value
RemoteDelegate.stepMode:441 <- stepFocused:330 <- onNextPage:428
```

Root cause, read from the shipped tree (sources unchanged since the v1.0.0 tag,
line numbers line up): a camera whose name the model table does not answer falls
to **level 0** at the scan (the barrel's default before any prefix branch), and
the level-0 menu is empty by decision — the CdC note at the model chain
(BLEBarrel:4050) already names it: "level 0, whose menu is empty". `modeList()`
answers `[]`, and `stepMode`'s wheel rotation at :441 is `(idx + dir + size) %
size` — a modulo by zero. No device on our bench reaches this: every camera we
own answers a prefix branch. The customer pressed DOWN with an unnamed camera
paired. Also noted: the store's app runs on Forerunner devices, outside our
compile matrix — the manifest coverage is wider than what we compile-test.

Fix (this tree): a guard at the top of `stepMode` — an empty wheel does not
move. `stepMode` stands public for the vector that names it (same precedent as
`stepRow`/`pumpDue`; no unit route leads to READY, the UiTest note names it).
New vector `modeWheelAtLevelZeroStaysPut` (UiTest): red before the guard with
exactly the report's `Invalid Value`, green after it — label, mode and the
barrel's booking witnesses untouched. tests41: **67/67** (the header's "62" had
gone stale against the list's own section counts; corrected to name what exists).

Decision (20 nov., the author): bumped to **1.0.1** in this tree (manifest +
`vNum`; the BLEBarrel module's own version stands, its source is unchanged).
Publication on the portal is held about a week on purpose, to see whether ERA
reports anything more before shipping. The guard alone changes no path our bench
walks.

## 21 nov. — the same defect, wider: six occurrences, four devices

ERA added two reports, both app 1.0.0, both our level-0 modulo — no new defect.
ERA groups by backtrace, which is why the same root cause now reads as two rows:

- UP leg: `stepMode:441 <- stepFocused:330 <- onPreviousPage:415`, 2 occurrences
  21 nov., fēnix 7 / quatix 7 fw 27.18, fre.
- DOWN leg: the 19 nov. aggregate grown — 4 occurrences 19-21 nov., fēnix 7 /
  quatix 7, Forerunner 970 fw 19.23, Forerunner 955/Solar fw 29.52, fre and spa.

Totals: six occurrences in three days, four devices, two languages. Every one
names a customer whose camera falls to level 0 (a name the model table does not
answer). ERA does not name the camera, so which product is popular and missing
from the table stays unknown — a candidate question if one of these users
surfaces in the community.

The shipped guard covers both legs by construction (one choke point, `stepMode`),
and the vector drives both directions (`stepMode(1)` and `stepMode(-1)`). The
fix already in this tree answers both reports; what remains is the author's
publication timing — the per-day count is the honest argument for not waiting
the full week.

Same day, decision taken: **1.0.1 published to the portal** (the author produced
the signed .iq; the tag `v1.0.1` points at this tree's state, the same
convention as v1.0.0). The watch on ERA: the two `stepMode:441` rows must stop
growing once the store serves 1.0.1 - new occurrences would then name
`App Versions: 1.0.1` and a real new defect. The old 1.0.0 rows age out of the
30-day window around 19-21 dec. First re-check worth doing around 28 nov.

Tooling notes from the day, both cost a minute each and name themselves here so
they cost nothing next time:

- `barrels.jungle` carries a machine-local absolute path to the BLE Barrel (the
  committed copy predates the folder renames - hence its permanent modified
  state and the no-commit rule). After any `git reset`/`checkout` over these
  files, re-solder both to this worktree before compiling, else: "Cannot
  resolve module '$.BLEBarrel'".
- Moving the branch to an already-pushed commit: `git update-ref`, never
  `reset --hard` - the hard form also drops the author's uncommitted work (it
  took the DF manifest device additions; restored byte-for-byte from a captured
  diff, blob hashes matching).

---

## 21 nov. (2e volet) - Le DF sur Edge : le mur du pool de Timers, l'hote qui sonne

The second store report of the week, first one naming the data-field variant
(ERA): Unhandled Exception, six occurrences, Edge 840 fw 31.33/31.74, app
0.9.30, spa. Backtrace: OneRremoteDFInputDelegate.onTap:177 -> BLEBarrel.
sendCMD:3258 -> transmit:3333 -> scheduleRetry:3496 -> armRetry:3509 ->
armLinkAlarm:2076. Line 2076 is `linkAlarm = new Timer.Timer()` - the link's
one alarm object is itself what the device refused. Every transmit arms its
write retry, so on the reporting Edge the first tap of the field was fatal.

The mechanism, and my first hypothesis corrected. I claimed "a data field owns
zero timers"; the author's bench says otherwise, and the bench outranks me. Same
0.9.30 binary, same day, two devices: refused six times at that line on an Edge
840, granted on the author's Edge Explore, where the whole link ran (the
captured log: TX labelled TimeLapse/Photo, RX ACKs, recording events, and the
already-handled "Operation already in Progress" writes). The truth measured: the
Timer pool is shared per process and the free budget varies by device, firmware
and session - the widget measured the ceiling at four objects on 12 nov. A
field app cannot know which side of the ceiling it is on. The fix is therefore
never to ask.

Design agreed with the author (same shape as the widget's pumpDue, host owns
the bell, barrel owns the dates):

- BLEBarrel: `hostRingsTheBell` (default false - the app/widget path is
  untouched); armLinkAlarm returns without building the object when set, the
  dates book exactly as before. `pumpLinkAsks()` exposed by name: it is
  onLinkAlarm, already idempotent and self-rearming.
- DF: the flag named at OneRremoteDFApp.onStart before any ask exists;
  OneRremoteDFView.compute rings the bell at the field's own once-a-second
  cycle, placed before the no-GPS early return. Accepted cost: the five delayed
  actions ring with at most one host cycle of jitter - every delay here is far
  above one second.
- Choice kept for the user: the widget still covers all 16 Edge products and
  keeps its Timer alarm (build edge840 passes); the DF is the option for those
  who want it as a field.
- DF versions aligned at 0.9.31 - three homes disagreed (store 0.9.30, manifest
  0.9.16, vNum 0.9.29).
- DF barrels.jungle re-soldered to the barrel SOURCE (it pointed at the binary
  BLE Barrel-1.0.0.barrel, frozen 15 nov. while the source moved on 17 nov.).
  The source junction is what the main app uses; the .barrel artifact stays
  out of the DF's way.

Evidence, weakest first: vector `hostBellBooksDatesAndRingsThem` (dates book,
linkAlarm stays null, the bell rings due dates, re-arm inert - the test host is
an app with a pool, so it names the DF shape, not the refusal); tests41 68/68;
Edge 840 sim 9.1.0: no crash, scan/discover/relink reached; real Edge Explore
(author's bench, the proof): link established when the X5 was powered on, the
X5 authorization prompt appeared - that prompt IS the +500 ms auth probe,
delivered with no Timer object anywhere, the design proven on hardware - then
video start/stop and photo capture, no crash.

Reading trap I fell into, recorded so nobody repeats it: the `NNN Type 0` log
lines are ONE TOUCH PER LINE, the debug print at OneRremoteDFInputDelegate.
onTap:149 (x-coordinate + event type) - not received frames. My first reading
of the sim log claimed an exchange it did not contain. The Edge logs worth
attaching are full-session exports (the on-device log is a ~60-line rotating
buffer: the interesting start is often already rotated out).

Open on this branch:

- Field scenario run the same day, at the author's bench: the X5 powered off
  mid-recording. Verdict no crash; the captured windows show the whole recovery
  machinery working - rescan while the camera is off, a tap restarting a stopped
  scan, discover + relink at power-on, open() + profile re-register on the
  fresh link, no wedge anywhere. The expired retry's own frames are NOT in the
  log, and that is a reading limit worth keeping: the on-device log is a ~150
  line rotating buffer and the scan spam writes ~2 lines a second, so anything
  worth reading must be exported within a minute or two of happening. Ask for
  the export immediately after the moment of interest.
- Published the same day (the author's signed .iq to the portal); the tag
  `df-0.9.31` names the committed state, same convention as v1.0.0/v1.0.1.
  Known mismatch, recorded on purpose: the published build also carried the
  author's still-uncommitted DF device list (edge1060, edgeexplore3/3plus in,
  epix2 out) - whether that list enters the tree is the author's call.
- The ERA watch now carries two rows, re-check 28 nov.: `stepMode:441`
  (widget, expected frozen since 1.0.1 on 21 nov.) and `armLinkAlarm:2076`
  (DF, expected frozen once the store serves 0.9.31). New occurrences naming
  the new versions mean real new defects, signed by their own backtrace.
- New project, author's ruling of today: the DF is NOT at the widget's feature
  level (no level menus, no mode wheel - a single command surface). Aligning
  them is a separate chantier, not started, no decision taken on shape.
---

## 3 dec. 2026 - PR #4 (gonguru) merge en 1.1.0 : resolutions X6 mesurees, roue de reglages, enregistrement conserve

First outside contribution to this repo. Gonguru, the cooperator who owns a
real X6, brought what our benches could not: record_resolution values measured
on a retail X6 through GET_PHOTOGRAPHY_OPTIONS (option 31) - 8K50 = 402,
8K48 = 370, 6K60 = 369. These are not in the APK-extracted tables; they are
new facts, and they are the class-D evidence the ops 7/9/15 investigation was
waiting for. The PR also replaces the pushed settings page with a single-screen
bidirectional settings wheel (SettingsWheelView/SettingsWheelDelegate), moves
"Power off camera" out of settings auto-advance into the action menu, and
persists the recording state + start clock on every confirmed transition so a
close/reopen or link drop keeps the elapsed recording.

Evaluation method, worth keeping for the next PR: an isolated git worktree of
the PR branch, then everything - unit suite (73/73: 68 existing green, zero
regressions, 5 new green), protocol tooling (test_golden 38/38, verify_tables
ALL MATCH, audit clean), and builds for every shipped shape (epix2pro51mm,
edge840 widget, edge840 data field). The owner validated the functional shape
at his bench before merge: power-off move, carousel, recording sync - all
approved; resFull's start=21 judged logical, with a recorded follow-up: extend
the full resolution list to level 2 (separate change, shape undecided).

One defect found in review, and a platform trap named: the wheel footer drew
"START U+2713"; system fonts carry U+203A and U+2022 but not U+2713, so the
last tab showed "START ?" in the sim. Source encoding was clean UTF-8 - the
bytes said so, and checking bytes before blaming the encoding was worth one
command. The author fixed it in-PR by drawing the check as two line segments
(8feee4d) and updated tests41.ps1 to name all 73 vectors - the driver stays
the source of truth.

Portability, closed: the PR committed the widget's barrels.jungle as a relative
junction; we did the same for the data field's (3211ef5). Both committed
junctions now build on any machine - the re-solder ritual after a reset is
retired. Chain merged: 435b494 + 8feee4d via merge commit 20419cc (two
parents, provenance kept), then 1.1.0 at both homes (14f1816). Version bump
and merge were the maintainer's part, as stated in the review; the review
thread itself is public on the PR.

Publication: the 1.1.0 .iq and the portal are the author's, as always; the tag
v1.1.0 goes at submission time. The ERA watch continues unchanged (stepMode:441
and armLinkAlarm:2076 expected frozen; first re-check was due 28 nov. - still
to be read).
### 3 dec. 2026 - re-check ERA fait (il etait du le 28 nov.) : serveur vide pour les deux apps

CLI du SDK 9.3 (`bin/era.bat -a <uuid>`) sur les deux id: widget et data field
renvoient `[]`, exit 0, et la base locale `era-viewer/era.db` recoit 0 ligne
dans CRASH_REPORTS apres le telechargement - croise a la main, c'est la preuve
que le serveur est vraiment vide, pas l'outil. `stepMode:441` et
`armLinkAlarm:2076` n'apparaissent pas: figes depuis les publications de
novembre, comme attendu. Deux pieges a garder: l'id ERA n'est PAS l'id du
manifest - ce sont les UUID enregistres dans `era.db` (table APPS: widget
bb53f4bb-..., DF f0cdaa9c-...), l'id hexa du manifest repond "app not found".
Et la pile `NumberFormatException ... getServerFromConfigFile` sur stderr est
un bruit sans effet: pas de fichier de config, l'outil bascule sur PRODUCTION
(verifie dans le bytecode). La veille continue pour 1.1.0 des depot en ligne.
### 3 dec. 2026 - 1.1.0 publiee sur le store Garmin

Owner's bench first: sideload on his epix pro Gen 2, tout ok. The .iq was
produced and submitted by the owner from the V1.1.0 worktree
(C:\Users\greg\git\... V1.1.0, a linked worktree at e107ac7 - the pattern
V1.0.0 used, now proven twice). Tag v1.1.0 -> e107ac7, the published tree
(the v1.0.1 precedent: the tag names HEAD at publication, not the bump
commit alone). GitHub closed the loop itself: PR #4 shows MERGED through
merge commit 20419cc, no manual close needed. DF stays 0.9.31.
---

## 5 dec. 2026 - PR #5 (gonguru) merge en 1.1.1 : wake OPEN_OLED et le crash power-off

Second contribution from the X6 cooperator, found in his own extended bench
testing. Bug one: a standby camera answered nothing - every user command now
rides behind a best-effort OPEN_OLED (49 = 0x31, measured on a retail X6,
UCD2 request_id 2 so its 200 OK is never a command ack, no retry of its own).
Bug two, and a model diagnosis: confirming power-off from the Mode menu
rebooted the watch; the author read err_log.bak himself and named the cause -
RTL Trap 0x35 at pageStackDepth 3, two native Menu2 pops with mixed
transitions. The fix keeps the stack at depth 2 with switchToView. He also
documented why InstaFrame 2.0 does not ship: the mode switches over BLE, but
Smart Tracking needs a double-tap on the camera screen - every coordinate-free
trigger failed. All three findings went to x5-protocol.md (power block, 0x2005
row, new section 3.4).

Evaluation on this bench, same method as PR #4: isolated worktree, unit suite
75/75 (zero regressions), his hard-coded reference bytes recomputed identical
by our own python codec, protocol tooling clean, builds for all three shapes.
One behavior change was flagged for the owner before merge (No from the Mode
menu now lands on the main view) and one unmeasured point accepted (the
legacy-path wake on X5) - the owner tested both fixed flows by sideload on
his epix pro Gen 2: rien a signaler. Chain: 91a2a99 + 5074d40 via merge
commit c051ab3, protocol notes 1007705, 1.1.1 at both homes (559f202).
Publication and the .iq are the author's; tag v1.1.1 goes at submission.
The ERA watch continues for 1.1.1 once installed in the field.
### 5 dec. 2026 - 1.1.1 publiee sur le store Garmin, ERA sans erreur

Owner's bench again first (sideload on the epix pro Gen 2: wake flow and
power-off flow, rien a signaler), then the owner produced the .iq and
submitted from the V1.1.1 worktree at 44dd48b. Tag v1.1.0's pattern held:
v1.1.1 names the published tree. ERA checked by the owner the same day: no
errors. The watch continues for 1.1.1 in the field.

## 6 dec. 2026 - Pre-enregistrement X5 : la demande du terrain, toute mesuree

A field user asked for Start to work while the camera's pre-recording is
active; the owner confirms the behavior on his X5 (Start retries then falls
back to Ready, Stop restarts the buffer). Five bench sessions with the new
tools/x5_probe_prerec.py (bleak on the Windows machine - the gatttool ancestor
stayed on Linux) settled the class-D facts; all are in x5-protocol.md §4.1/§4.2.

Measured: bare START while buffering is answered **400 refused** - the widget's
current behavior is the faithful reading. START_CAPTURE_WITH_PARAM (74) answers
200 but records nothing, in normal conditions exactly as while buffering, and
the following STOP returns its closed-file path **empty** - the protocol itself
testifies nothing was captured. 213/123/155 refuse every guessed body. Neither
option wall (GET_OPTIONS 1..195, PhotographyOptions fm 7) carries the
pre-record state; the 0x203c pushes near a toggle are DARK_EIS. While
buffering the camera reports **state 25** (new, §4.1) through 0x0F and pushes
nothing - poll-only. STOP while buffering drops the record flag and re-arms
the countdown, matching the field report.

The root of the closed door is in the APK: the official app's complete builder
set never sends the pre-record commands - camera-side feature, the phone
protocol never drives it. The APK itself (v2.37.5) went on the bench: its
classes.dex is packer-protected (stub header, 1 class; the message classes are
plaintext only inside a 158 MB appended payload), so jadx and the raw reader
(apk_dex_fields.py, selftest 8/8 + PACKED verdict) stop at the structure - a
runtime unpack on a phone would be needed for the bodies. v2.37.5 does name a
newer Kotlin path (inskmp CtrlPreRecordOp/Handler) the old audit could not
see. The field test then closed the app half: the owner's official app shows
NO pre-record option for the X5 at all - the feature is camera-menu-only end
to end, exactly what the field requester assumed was an app capability. The
widget's half that IS reachable: polling 0x0F can know a buffer is live
(state 25). The last door - exact command body shapes, in case the X5 would
accept well-formed 213/155/74 the firmware refuses when malformed - needs a
runtime unpack the owner can now do: BlackDex on his rooted phone, pull the
dumped dex, read it with tools/apk_dex_fields.py or jadx. The 1.2.0 form-B
design stays parked behind that one bench; if the exact bodies still get 400,
the verdict to the requester is final and fully evidenced.

Probe lessons kept in the tool: option ids and command ids are different
namespaces (option 15 = a device-name string, command 0x0F = the state - the
first runs read the wrong one); the varints length-delimited branch must
advance past the payload or nested entries leak upward; bleak 3.0.2 indexes
its GATT collection by handle. Selftest 7/7 against the barrel's bytes and
the measured answer shapes.

### 6 dec. 2026 (2e volet) - La telecommande officielle parle HID : la porte de contrôle est fermée des deux côtés

The owner reported the decisive field fact: his official one-button Mini Remote
starts and stops recording **while pre-recording is active** - so the
buffer-flush exists in X5 firmware. Finding its channel took three instruments:

- Two passive nRF sniffer sessions (~130 s of radio, 6509 + 18025 frames):
  zero connection PDUs, zero btatt. The camera advertised richly (2165
  advertisements, 0xBE80 published), the remote never appeared. capture 2's
  lone CONNECT_IND, read byte for byte, was a corrupted advertisement OF THE
  CAMERA (its name X5 3S6GEW in the hex) - the dissector mislabeling it was
  checked, not trusted. tools/ble_sniff_scan.py (commit 7d87d09) now answers
  "who was on the air" for any capture in one pass; it found the camera
  among 192 advertisers immediately.
- The reason the sniffer saw nothing, learned afterwards: a connected HID
  peripheral stops advertising, and the camera only hunts it at pairing time.
- The active watch (x5_probe_prerec.py --monitor, the PC radio scanning every
  advertisement while the owner re-paired) caught it in the pairing window:
  name "Insta360 Mini Remote", **service 0x1812 = standard BLE HID**, random
  static address, iBeacon-shaped manufacturer payload with the literal tag
  "ORBIT" and the **serial suffix of the bound camera** (3S6GEW - its own X5).

Topology settled: the CAMERA is the HID host; the button is a HID input
report the camera firmware turns into "flush the buffer and record". That is
not the 0xBE80 GATT protocol, and no GATT client - app, watch, PC - can ride
that path. Two independent evidence lines now agree: pre-record **triggering**
is camera-internal; a Connect IQ client can only **detect** it (state 25 via
0x0F, already reachable at connect). The 1.2.0 decision is now a design
choice, not a missing measurement: form A (detect + tell the user), and form
B is off the table with evidence. The BlackDex unpack stays available but is
demoted to documentation-only - it cannot change what the camera answers.
Also noted in §4.2: the camera's own manufacturer data (company 1A2B =
Arashi Vision) carries a slowly stepping byte - undecoded, one focused
reading later. The answer to the community requester can be written now.

### 6 dec. 2026 (3e volet) - L'unpack BlackDex livré : les corps exacts, les codes vrai, et un 122 jamais envoyé

The owner delivered the BlackDex unpack (23 hook dumps of the running
app). They are real dexes - the packer does not survive runtime - and they
answered everything the file tools could not:

- insta360.messages.MessageCode (Square Wire schema world, not kotlinx)
  names the wire codes: START_PRE_REC=122, STOP_PRE_REC=123,
  SET_PRE_REC_TIME=155, CTRL_PRE_RECORD=213. The bench had sent
  123/155/213 - and the unpack proves its guessed bodies were the TRUE
  shapes, so the 400s stand as refusals of the correct frames. 122 was
  NEVER sent. It is the flush-the-buffer candidate: StartPreRec
  {1: pre_rec_time, 2: source enum 0=UI/1=Q_BUTTON/2=SSQ_BUTTON} all
  OMIT_IDENTITY - defaults encode EMPTY. The enum names physical buttons.
- The old "the app never sends these commands" verdict was the packer
  lying: v2.37.5 has send sites (InsDeviceBaseCamera.cancelPreRecord,
  DeviceSdkDriverFacade.setPreRecord, an inskmp CtrlPreRecordOp/Handler
  with methodId()=213). Only 213 has an Op in this version; the X5 app UI
  still shows no pre-record control, and the X5 firmware 400s 213's own
  shape - so for THIS camera the app path stays closed. But the verdict
  to the requester now rests on exact frames, not guesses.
- Two of our own tools learned things on the way: apk_dex_fields.py had
  been walking class_def_item at 24 bytes where the format says 32 -
  every class after the first was misread (the first --cls run returned
  android.os.Build fields). Fixed plus two new selftest invariants
  (class_defs in range, string pool sanity). And the read chain proved
  out: apk_dex_fields for tables/strings/grep, jadx --single-class works
  on the bare dumped dexes for tags, enums, methodId() bodies.

Next bench, one session: --start122 (buffering leg with empty body,
{1:10}, {2:1}=the remote-button source, then a normal-conditions leg). If
122 opens a VID while buffering, the widget gains the form-B trigger the
HID discovery ruled out; if it answers 400 like its three siblings, the
verdict is FINAL on exact frames and the community answer writes itself.

### 6 dec. 2026 (4e volet) - Verdict final : les quatre codes refusés à leurs vraies trames

--start122 ran to completion on the owner's X5 (two runs, second one full
after fixing the prompt crash). 122 empty body while buffering (state 25):
400. 122 {1:10}, {2:1} (TRIGGER_Q_BUTTON), and empty again in normal
state (0): 400, 400, 400. Gallery: no VID. The refusal is independent of
state and of body - X5 firmware does not implement START_PRE_REC, and the
same stands for 123/155/213 at their now-unambiguous true shapes. The
pre-record campaign is CLOSED with evidence on every side: detection via
0x0F state 25 (ours), trigger only physical (camera menu, HID remote).

Bench lesson recorded in the tool and docs: checking the gallery means
leaving the pre-record menu, which turns pre-recording OFF - the user's
note re-read the variant leg as normal-state, which actually strengthened
the matrix (both states covered). A future session re-arming pre-record
after the gallery check would add the "variants while buffering" corner,
but nothing hinges on it.

What is owed now: nothing. The owner will answer the requester briefly
himself, and the form-A question is parked by his decision - no 1.2.0
work on pre-record. Reopen condition he set: if the pre-record option
ever appears in the official app's X5 UI, the protocol path exists again
and the campaign resumes from the docs (all four codes, their true
shapes, and the tools are already recorded here).

### 6 dec. 2026 (5e volet) - Registre des modèles de l'app : ce que GO / ACE / LUNA coûteraient

Same dumps, new vein: the APK also carries a **per-model configuration
bundle** (assets/ins_config_files/phoneApp/<code>, 27 model dirs) beside
the code tables read earlier. tools/apk_model_registry.py reads it (five
selftest checks, one of which cross-checks the bundle against the code
table, so a future re-read drifts loudly); its output is
docs/data/model-registry-2.37.5.txt and the reading is docs/model-registry.md.

What it says, in order of usefulness:
- The X5 is bundle dir **a3**, and the app declares its BLE channel as
  protocol **UCD** - the same 16-byte envelope our bench documented. Two
  independent sources agreeing; our X5 framing knowledge is what the app uses.
- Four protocol lines, not one. **UCD**: our envelope, and Ace / Ace Pro /
  Ace Pro 2 are on it - so ACE is mostly discovery + per-model option walls,
  not framing. **UCD2**: X6 plus **Luna Ultra (z03) / Luna Pro (z05)** -
  tools/insta360_ucd2.py already encodes it; only a real UCD2 camera has
  ever been missing. **UCP**: the GO line, TCBle handshake + 1 Hz heartbeat,
  frame not read yet - a genuine port. FMG: Flow gimbals, out of scope.
- Discovery: CameraNameCovert gives every advertising prefix verbatim ("X5 "
  matches our bench), and newer models carry a scan-time model id that the
  bundle's bluetooth_name_mapping_key agrees with, on all 8 ids.
- The app also names a **CE80/CE81/CE82/CE83** GATT quartet next to our
  BE80/81/82 - unverified, likely the GO line, one GATT discovery away.
- State 25 now has its name: **PRE_RECORD**, and CaptureStateSubmode has
  pre_recording(10)/running_started_with_pre_record(11) which our X5 never
  emitted (it answers submode 0 while buffering). Recorded as vocabulary, not
  as a reopened action.
- **No pre-record capability key in any of the 27 bundles**: the closed
  campaign holds across families, pre-record is not app-gated anywhere.

Docs corrected along the way (labels only, measurements untouched): 0x2006
was our misnomer CARD_UPDATE, the enum says STORAGE_UPDATE; 0x2040 and
0x2062 got their enum names while keeping the behavior we measured.

Cheapest real next step if the owner ever wants multi-family support: one
bench session on an Ace/Ace Pro (UCD already speaks our language) - a Luna
needs no new codec, only hardware; the GO line would start by reading
inskmp UcpCodec from the dumps. Nothing started, owner's pace.

Market context, and the free watch that comes with it: the owner notes
Ace Pro 3 was barely announced at this APK's date and is not on the market
yet - which is exactly why its bundle entry is half-written rather than
mysterious. So the registry carries a zero-cost re-read signal: when the
next official app version lands, run tools/apk_model_registry.py
--apk <new apk> --selftest. Seconds, no camera, no hardware risk - and it
reports what the next Ace, and any family newer than this reading, actually
speaks. No action now.