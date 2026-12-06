# Insta360 X5 remote-control protocol (BLE and Wi-Fi)

An interoperability reference for controlling an Insta360 X5 from your own software: a watch, a
script or a bike computer. Everything here was observed or tested against a retail X5 that we own.

* **Camera firmware:** `v1.13.21` (read from the camera itself, option 30)
* **Tested:** November 2026, from a Mac (BLE, ATT MTU 515) and from a Garmin Descent Mk3i through
  Connect IQ (BLE, 20-byte notifications)
* **Status markers used below**
  * ✅ **verified:** sent to the camera and the effect was confirmed (reply, read-back and/or the
    camera screen)
  * ☑️ **answers:** the camera replied 200 OK, but the effect was not checked further
  * ⚠️ **caveat:** works with a limitation, as noted
  * ❌ **rejected:** 400 / no effect

Not affiliated with Insta360. No firmware or app code was decompiled; message names come from the
community protobuf schema [iliakonnov/insta360-nas](https://github.com/iliakonnov/insta360-nas)
(made for older cameras), checked against real X5 traffic. The BLE framing was first documented by
[soul667/insta360-x5-toolkit](https://github.com/soul667/insta360-x5-toolkit).

---

## 1. Transport

| | BLE | Wi-Fi |
|---|---|---|
| Discovery | advertises as `X5 <serial-suffix>`, service `0xBE80` | camera AP `X5 <serial-suffix>.OSC`, the camera is the gateway of its own network |
| Channel | write `0xBE81` (write + read), notify `0xBE82` (enable its CCCD), `0xBE83` read-only (always `11 22 33 44`) | TCP port `6666` |
| Framing | identical: see §2 | identical: see §2 |
| Max frame | the host must split writes into ≤ 20-byte chunks; **keep each request frame small (see §2.4)** | no practical limit |

The BLE GATT table exposes only `0xBE80` (plus GAP/GATT). No separate "watch" service exists.

## 2. Framing

Every frame is `[u32 LE total_length, including these 4 bytes][payload]`. Payload byte 0 is the
packet type:

| Type | Name | Payload |
|---|---|---|
| `0x04` | MESSAGE | 12-byte header + protobuf body |
| `0x05` | KEEPALIVE | `05 00 00` (frame: `07 00 00 00 05 00 00`) |
| `0x06` | SYNC | `06 00 00` + ASCII `syNceNdinS`; the camera echoes it |
| `0x09` | (unknown) | the camera sends `0a 00 00 00 09 00 00 01 02 01` right after SYNC |

MESSAGE header (bytes after the length):

```
04 00 00 | code u16 LE | 02 | seq u24 LE | flags | 00 00 | protobuf body...
```

* Host → camera: `flags = 0x80`, `seq` = your counter. The reply echoes `seq`, and its `code` is the
  status: `0x00C8` 200 OK, `0x0190` 400, `0x01F4` 500, `0x01F5` 501.
* Camera notifications: `code >= 0x2000`, `flags = 0xF4`, `seq` = a per-session constant.

### 2.1 Session

1. Connect, then enable notifications on `0xBE82`.
2. Send SYNC (optional on current firmware, but harmless).
3. Send a KEEPALIVE about every 2 s. The camera sends one per second.

### 2.2 Authorization (optional)

`CHECK_AUTHORIZATION` (0x27) with `{1: id string, 2: initiator_type}` makes the camera show an
**"allow this device?" prompt**. The phone app sends `initiator_type = 2` (Android); `17` is
`WATCH_GARMINOS`. The camera answers `{1: 1}` (UNAUTHORIZED) immediately, then sends notification
`0x2011` AUTHORIZATION_RESULT `{1: 0}` once the user taps Allow.

**Control and reads work without it** (§3–§6 were all tested unauthorized). Sending it from a host
whose BLE address rotates, such as macOS, re-prompts on every connection. Approval does **not**
unlock longer or extra replies.

### 2.3 Field encoding

Bodies are protobuf. Defaults are often omitted (proto3): an empty body or a missing field means 0.
Values are mostly plain varints. Signed fields (`exposure_bias`) are zig-zag `sint32`.

### 2.4 ⚠️ Request-size limit

A single ~230-byte request (GET_PHOTOGRAPHY_OPTIONS for 111 option types at once, sent as 12 BLE
chunks) made the camera drop the link. Afterwards **no command was answered, even after reconnecting,
until the camera was power-cycled.** Frames up to ~40 bytes were always fine. Likewise, a chunk lost
or interleaved inside a multi-chunk frame desyncs the camera's stream parser. Use one writer at a
time and never insert keep-alives between the chunks of one frame.

---

## 3. Modes

### 3.1 Select a mode ✅

`SET_OPTIONS` (0x07) with `{1: [option type], 2: Options{field: value}}`:

| Purpose | Body |
|---|---|
| Video sub-mode *n* | `08 29 12 03 c8 02 <n>` (OptionType 41 VIDEO_SUB_MODE, Options field 41) |
| Photo sub-mode *n* | `08 28 12 03 c0 02 <n>` (OptionType 40 PHOTO_SUB_MODE, Options field 40) |
| *n* = 0 | `08 29 12 00` / `08 28 12 00` |

The camera confirms with notification `0x2053` (see §3.2). All 13 values below were set one by one
and confirmed by that notification and by read-back:

| Kind | Value | Camera catalog name (§7) | Notes |
|---|---:|---|---|
| video | 0 | `VIDEO_NORMAL` | Video |
| video | 1 | `VIDEO_BULLETTIME` | Bullet Time |
| video | 2 | `VIDEO_TIMELAPSE` | Timelapse |
| video | 4 | `VIDEO_TIMESHIFT` | TimeShift |
| video | 6 | `VIDEO_LOOPRECORDING` | Loop Recording |
| video | 11 | `VIDEO_PURE` | PureVideo |
| video | 12 | not in catalog | the camera showed "Starlapse" for it |
| video | 14 | `VIDEO_DASHCAM` | Road / dash-cam mode |
| video | 15 | `VIDEO_GIMBAL` | Gimbal (4K flat, record_resolution 24) |
| photo | 0 | `PHOTO_SINGLE` | Photo |
| photo | 2 | `PHOTO_INTERVAL` | Interval |
| photo | 3 | `PHOTO_BURST` | Burst |
| photo | 7 | `PHOTO_STARLAPSE` | Starlapse |

Value 100 means "none": in photo modes video = 100, and the other way round.

### 3.2 Read / follow the mode ✅

* **Push:** notification `0x2053` CAM_SUBMODE_CHANGE `{1: photo sub-mode, 2: video sub-mode,
  3: active lens}`. It is sent on every change, **including changes made on the camera's own
  screen**. Lens: 3 = both (360°), 1 = front, 2 = rear.
* **Pull:** `GET_OPTIONS` (0x08) `08 28 08 29` → `{1:[40,41], 2:{40: photo, 41: video}}`.

### 3.3 360° / single lens ✅ (front) ⚠️ (rear)

`SET_ACTIVE_SENSOR` (0x41 = 65), body `{1: sensor}`: `08 03` both (360°), `08 01` front only.
Switching to front put the camera into single-lens Video at 4K (confirmed on screen).
`08 02` (rear) is accepted and read back as 2, but nothing visible changed. `GET_ACTIVE_SENSOR`
(0x42) returns `{1: sensor, 2: <lens calibration string>}`.

### 3.4 InstaFrame 2.0 and Smart Tracking (X6) ⚠️ mode switchable, ❌ not headless

Measured on a retail X6 over UCD2 (gonguru, PR #5), to decide whether an InstaFrame entry belongs
in the watch menu. The mode switch itself works: live `0x2053` (`CAM_SUBMODE_CHANGE`) distinguishes
360° Video (`08 64 10 00 18 03` → `photo=100, video=0, active_sensor=3`) from InstaFrame flat
(`08 64 10 0f 18 01` → `video=15, active_sensor=1`), and `SET_ACTIVE_SENSOR` (65) `{1: 1}` followed
by `SET_OPTIONS` (7) `VIDEO_SUB_MODE = 15` puts the X6 into InstaFrame flat. On
`FunctionMode = 64` (`FUNCTION_MODE_PTZ`), `GET_PHOTOGRAPHY_OPTIONS` option 31 reads
`record_resolution = 43` (0x2b); `GET_PTZ_TRACK_STATE` (239) answers 200 OK `{1: 0}` on the X6,
where the X5 (fw 1.13.21) answered 400. Target selection is the blocker: Smart Tracking enables by
double-tapping a subject on the camera's preview screen ("Smart tracking enabled"), and while doing
so the camera emits no BLE notification (keepalives only). Every coordinate-free trigger failed to
lock onto a person: `START_TRACK_AUTO_DETECT` (246, empty and `{1: 1}`), `OPEN_TRACKING` (230,
same), `SWITCH_TRACK_TARGET` (243), `SET_PHOTOGRAPHY_OPTIONS` (9) `AUTO_TRACKING_SWITCH` (97) = 1
on FM 64 and 7. Tracking needs `OPEN_TRACKING_WITH_RECT` (237) coordinates — a live preview — so
no InstaFrame menu entry ships: a half-working shortcut is worse than none.

---

## 4. Capture

| Action | Code | Body | Result |
|---|---|---|---|
| Start recording | `0x04` START_CAPTURE | `08 01` | ✅ 200; capture state → 1. ❌ **while pre-record buffering → 400 refused** (§4.2) |
| Stop recording | `0x05` STOP_CAPTURE | (empty) | ✅ 200, body `{1:{1:"/DCIM/Camera01/VID_….insv"}}` |
| Single photo | `0x03` TAKE_PICTURE | `20 03 30 03` | ✅ 200, body `{1:{1:"/DCIM/Camera01/IMG_….jpg"}}`; the reply can take >15 s |
| Burst | `0x03` TAKE_PICTURE | `08 03 20 03 30 03` | ✅ shoots; saving takes minutes, and the camera is busy (state 10) meanwhile |
| Interval start / stop | `0x16` / `0x17` START/STOP_TIMELAPSE | `08 02` | ✅ state → 3 while running |
| Starlapse start / stop | `0x16` / `0x17` | `08 05` | ✅ state → 19 while running |
| Highlight while recording | `0x3C` | (empty) | ❌ 400; needs a body (not found yet) |

Notes:

* TAKE_PICTURE with an **empty** body is ignored. The phone app sends `{2: GPS metadata,
  4: raw_capture_type = 3, 6: focus_sensor = 3}`. Fields 4 and 6 are enough.
* START_CAPTURE in a photo mode returns 200 **without** taking a photo. Use TAKE_PICTURE.
* A photo is also visible from notifications: `0x2010` state 4 (SINGLE_SHOOTING) → `0x2006` storage
  update → `0x2010` state 0.

### 4.1 Capture status ✅

`GET_CURRENT_CAPTURE_STATUS` (0x0F), empty body → `{1: {1: state, 2: …, 10: submode}}`. Push
version: notification `0x2010`. States seen: 0 idle, 1 recording, 3 interval shooting, 4 single photo,
10 burst, 19 starlapse, 24 PureVideo recording (named by PR #2's bench), 25 **pre-record buffering**
(this doc §4.2, poll-only - never pushed) (enum `CameraCaptureState`). On connect, this tells you
whether, and in which mode, the camera is already capturing.

### 4.2 Pre-record buffering ❌ (not startable, not readable over BLE)

Measured on the owner's X5 (fw 1.13.21, 2026-12-06, `tools/x5_probe_prerec.py`) in normal Video
with pre-recording ON in the camera menu, during the 30 s buffering:

| Action | Code | Body tried | Result |
|---|---|---|---|
| Start while buffering | `0x04` START_CAPTURE | `08 01` | ❌ 400 refused ×2. This is the field report "the widget's Start does nothing": the watch retries, gets nothing joinable, returns to Ready |
| Start with param | `0x4A` START_CAPTURE_WITH_PARAM | empty, `08 01` | ❌ 200 OK, but **nothing records - not in normal conditions either** (tried pre-record OFF, same bench, same body: no file in the gallery, and the following STOP answered `{1:{1:""}}` - the file path of a closed capture, **empty**: protocol-level "nothing was closed") |
| Control pre-record | `0xD5` CTRL_PRE_RECORD | `08 00/01/02` | ❌ 400 |
| Stop pre-record | `0x7B` STOP_PRE_REC | empty | ❌ 400 |
| Pre-record time | `0x9B` SET_PRE_REC_TIME | `08 1E` | ❌ 400 |
| Stop | `0x05` | empty | ✅ 200; while buffering it also pushes `0x2040 {1:0}`, `0x2010 {1:0}`, `0x2062` - and restarts the pre-record timer (the owner, watching the camera) |

* **STOP while buffering restarts the buffer.** The camera's pre-record holds the record flag
  (`0x2040`); STOP drops it (`0x2040 {1:0}`), reports state 0 and re-arms the countdown. That is
  the field behavior, confirmed at the protocol level.
* STOP's 200 answer carries **the path of the closed file** (§4, `{1:{1:"/DCIM/…"}}`). Here that
  path was **empty** - the protocol itself testifies no capture was closed.
* **While buffering the camera reports state 25** (`--prebuf`, 2026-12-06): asked twice, `0x0F`
  answered state 0 at +3 s (right after the menu enable - the buffer was not armed yet) and
  **state 25** at +40 s. 25 is not in the documented `CameraCaptureState` list this doc carried
  (0/1/3/4/10/19/24) - it is the pre-record buffering state, and the runtime unpack named it
  a day later: **25 = `PRE_RECORD`** in the app's own enum (docs/model-registry.md §4). And the camera **pushed nothing**
  through the whole 35 s window, not even the periodic `0x2017`: pre-record activity is
  poll-only (`0x0F`), never announced.
* The pre-recording state is **not an option**: toggling it in the camera menu moves nothing in
  the Options wall (ids 1..195, §6) and nothing in PhotographyOptions (fm 7, §5) — only live
  calibration/service counters differ between reads. The `0x203c` pushes that accompany a menu
  toggle are DARK_EIS_STATUS (§8), not pre-record signals.
* The official app **never sends** 74/123/155/213 — its complete builder set is codes
  3, 4, 5, 7, 8, 10, 15, 22, 23, 39, 40, 60, 65, 66 (PROTOCOL_APK.md, builder table). The
  message classes exist in the APK (`StartPreRec`, `CtrlPreRecord`, `StopPreRec`,
  `SetPreRecTime`) but the app has no call site: pre-recording is a camera-side feature the
  phone protocol never drives. No reference body for these commands exists anywhere yet.
  **(Corrected by the runtime unpack, 2026-12-06, see the MessageCode bullets below: v2.37.5
  DOES send 213 through a newer plugin layer; the old audit could not see it because the
  packer hid that code. The older versions' builder table stands for those versions.)**
* The bench discriminator resolved as the pessimistic branch: 74 with the empty body is inert
  in **normal** conditions too - the body is not a buffering detail.
* A byte-level witness closes the "our body is wrong" half for the plain Start: the official
  app's real start, captured in the corpus, is `code 4 body 08 01` (PROTOCOL_APK.md, action →
  push timeline) - **exactly the frame the X5 answers 400 to while buffering**. The refusal is
  not an artifact of what we send; the app's own frame is refused the same way.
* The APK itself (v2.37.5, 1.7 GB) was put on this bench and read directly (tools/apk_dex_fields.py):
  its `classes.dex` is **packer-protected** - the header declares a 121-string stub with one
  class while the zip member is 164 MB, and the message classes exist only as plaintext type
  descriptors in the appended payload (`Linsta360/messages/StopPreRec;` at offset 86 823 488).
  Neither jadx nor the raw reader reaches their fields; reading them needs a runtime unpack
  (BlackDex/frida on a phone), not a file tool.
* The official app's X5 UI carries **no pre-recording option at all** (the owner looked,
  2026-12-06): the app never mentions pre-record for this camera. Combined with the builder
  table (no send site) and the 400 answers, pre-recording on X5 is a **camera-menu-only**
  feature end to end.
* v2.37.5 does carry a newer path the old call-site audit could not see: Kotlin plugin classes
  `com.arashivision.inskmp.device.plugin.camera.op.CtrlPreRecordOp(+Handler)` - pre-record
  plumbing for cameras whose app exposes it, not this one. The message classes (StartPreRec,
  StopPreRec, CtrlPreRecord, SetPreRecTime) remain defined in the APK, so their exact field
  numbers are still reachable: the last closed door is body SHAPE, and a runtime unpack gets it.
   (Since the HID finding below, the unpack is **optional**: the control verdict no longer
   depends on it - it would only document what the camera refuses, not change what it answers.)
* **Runtime unpack done** (2026-12-06, BlackDex on the owner's rooted phone: dump, `adb pull`,
  then apk_dex_fields.py and jadx `--single-class` on the bare dumped dex files - the reader
  takes them directly). The dumps are real dexes, 49k-87k strings each; the 156 MB packer
  member dumps too but keeps its stub tables, and the app code is split across ~22 hook
  dumps. Results:
  * `insta360.messages.MessageCode` names the wire codes: **`PHONE_COMMAND_START_PRE_REC=122`,
    `STOP_PRE_REC=123`, `SET_PRE_REC_TIME=155`, `CTRL_PRE_RECORD=213`**. The bench already
    sent 123/155/213 - and the unpack proves the bodies it guessed were the TRUE shapes
    (empty StopPreRec; `{1:30}` for SetPreRecTime; `{1:1/2/0}` for CtrlPreRecord): the 400
    answers were given **to their own correct bodies**. **122 was never sent** before
    `--start122`; it is now measured in full (2026-12-06, two runs): 122 with the default
    empty body **while buffering is answered 400** (buffer untouched, state 25 at the next
    ask, STOP behaved as the chapter above describes), and 122 with `{1:10}`, with `{2:1}`
    (TRIGGER_Q_BUTTON, the remote-button shape) and with the empty body again **in normal
    state (0) is answered 400 too**. No VID in the gallery after any of them. The refusal
    is independent of state and of body: **the X5 firmware does not implement 122**, same
    as its three siblings. All four app-named pre-record codes are now closed at their
    true, unpack-proven shapes.
    Bench protocol lesson from the run: **checking the gallery requires leaving the
    pre-record menu - which turns pre-recording OFF** (state drops to 0, with the 0x2040
    {1=0} / 0x2010 state-0 pushes). A variants-while-buffering leg therefore has to
    re-arm pre-record after the gallery check, not rely on the buffer surviving it.
  * The classes are **Square Wire** (`com.squareup.wire.ProtoAdapter`), not kotlinx. Exact
    fields, every one OMIT_IDENTITY (omitted when default), so defaults encode empty:
    `StartPreRec {1: pre_rec_time uint32, 2: source enum 0=TRIGGER_UI, 1=TRIGGER_Q_BUTTON,
    2=TRIGGER_SSQ_BUTTON}` - the source enum is named for **physical buttons**, which is how
    a remote press would speak it if the camera ever took this code; `StopPreRec {}`;
    `CtrlPreRecord {1: ctrl_operate enum 0=OPERATE_UNKNOWN, 1=OPERATE_START, 2=OPERATE_CANCLE,
    2: pre_record_max_time uint32, 3: extra_metadata}`; `SetPreRecTime {1: pre_rec_time uint32}`.
  * v2.37.5 **has send sites** for 213: `InsDeviceBaseCamera.cancelPreRecord`,
    `DeviceSdkDriverFacade.setPreRecord`, and an inskmp plugin `CtrlPreRecordOp`/`Handler`
    whose `methodId()` is that MessageCode and whose body is `CtrlPreRecord.encode()` raw.
    No Op exists for 122/123/155 in this version - 213 is the current app-side path, and the
    X5 still 400s it (measured, with the now-known correct shape). The X5 app UI carries no
    pre-record control at all, so for this camera that path is never exercised.
  * Tool note: the unpack exposed a bug in our own apk_dex_fields.py - class_def_item was
    walked at a 24-byte stride where the format says 32 (eight u32) - fixed, and the selftest
    now checks that every class_def points into the type table and that the string pool is
    mostly clean text (real dexes: ~2.5 percent of strings carry control bytes; the stub: 0).
* What the camera reports while buffering: measured above - poll-only state 25. So the widget
  **can** know a pre-record buffer is active (it already asks `0x0F` at connect; it could ask
  again), even though nothing announces it. Controlling pre-record remains out of reach: the
  commands that would set it all answer 400 to the only bodies anyone has tried, and the walls
  hold no option for it. Now stronger, after the unpack and `--start122`: the four
  app-named codes (122/123/155/213) were each sent at their **true unpack-proven shape**
  and each answered 400, in buffering AND normal state for 122 - the firmware does not
  implement the pre-record control commands at all. The only pre-record trigger on X5 is
  physical: the camera menu and the HID remote button (§4.2 mini-remote chapter).
* The official Mini Remote is a **BLE HID peripheral - and that closes the control question from
  a second, independent side** (active-watch `--monitor`, 2026-12-06). The remote advertises:
  name `Insta360 Mini Remote`, service **0x1812 (Human Interface Device)**, random static
  address (F1:95:D2:90:F5:D3 observed), and an iBeacon-style manufacturer payload (company
  0x004C, type 0x21) carrying the literal `ORBIT` protocol tag, `ff 0f 00`, and the **last six
  characters of the serial of the camera it is bound to** (`335336474557` = "3S6GEW" on this
  bench - the exact suffix of the bench X5). The camera is the HID host; pairing is done from
  the camera's Bluetooth Remote menu. So the button that starts/stops recording *while
  pre-recording* travels as a **HID input report**, and the camera firmware itself turns it
  into "flush the buffer and record". That path is not on the 0xBE80 GATT protocol at all -
  which is exactly why no GATT client (app, watch, PC) can take it, and why the app's own
  Start frame is answered 400 while buffering. Two unrelated evidence lines now agree:
  pre-record control on X5 is camera-internal; a Connect IQ client can **detect** it (state 25
  via `0x0F`) and cannot **trigger** it.
  (Why the two passive sniffer sessions saw nothing: a connected HID peripheral stops
  advertising, and the camera only hunts it at pairing time; the active watch caught the
  remote in its brief pairing window. The remote binds to a camera by serial suffix, so a
  fresh advertisement is what a pairing window looks like.)
* Side observation from the same watch: the camera's own advertisements carry manufacturer
  data `1a2b:00 XX 02` - company id 0x1A2B (Arashi Vision = Insta360) followed by a byte that
  stepped down by ~1/s during 90 idle seconds (0xff to 0x25) then the constant 02. Not
  decoded; possibly an advertisement counter. Worth one focused reading later (idle vs
  recording vs buffering), not before.

---

## 5. Footage settings (per mode) ✅

These are not in `Options`. They live in **PhotographyOptions**, one block per *function mode*.

* **Read** `GET_PHOTOGRAPHY_OPTIONS` (0x0A): `{1: [type…], 2: function_mode}` →
  `{1:[types], 2: PhotographyOptions{type: value}, 3: function_mode}`
* **Write** `SET_PHOTOGRAPHY_OPTIONS` (0x09): `{1: [type], 2: PhotographyOptions{type: value},
  3: function_mode}` → `{1: [successful types]}`
* PhotographyOptions **field numbers equal the PhotographyOptionType values**.
* Request **≤ 8 types at a time** (§2.4).

Function modes used by the X5 (enum `FunctionMode`): 6 Photo, 7 Video, 3 Interval, 5 Burst,
18 Starlapse, 2 Timelapse, 12 TimeShift, 27 PureVideo, 17 Loop, 63 Dash cam, 64 PTZ/Gimbal.

Tested by changing each value and confirming it **on the camera screen**, with the camera first put
into the matching mode, because the screen only shows the current mode's settings:

| Setting | Type # | Example | Confirmed |
|---|---:|---|---|
| Video resolution + frame rate | 31 `record_resolution` (enum `VideoResolution`) | Video: 252 (5.7K 60 fps) → 10 (5.7K 30 fps) | ✅ on screen |
| Photo self-timer (s) | 26 `photography_self_timer` | Photo: 0 → 3 | ✅ on screen |
| Photo size | 40 `photo_resolution` (enum `PhotoSize`) | Photo: 11 (11968×5984, 72 MP) → 12 (5952×2976, 18 MP) | ✅ on screen |
| Exposure compensation | 7 `exposure_bias` (sint32, zig-zag) | Video: raw +3 → screen **+0.3**: value = EV × 10 (camera steps −40, −37, −33 … +40) | ✅ on screen |
| Loop segment length (s) | 29 `record_duration`, mode 17 | 180 → 300 (3 → 5 min); 0 = ∞ | ✅ on screen |
| TimeShift speed | 37 `accelerate_frequency`, mode 12 | 0 (Auto) → 10 (10×) | ✅ on screen |
| Burst | 44 shots + 51 seconds, mode 5 | 15/1 → 10/1: screen "18MP/10P/1s" | ✅ on screen |
| Remaining recording time (s) | 41 `remaining_time` | 19685 s (5 h 28 min) | ☑️ read-only |

**Video resolution values (option 31, function mode 7)**, each set from BLE and read on the
camera screen. The numbers reuse the schema's per-lens names for 8K / 5.7K (`RES_3840_3840P30`
= 8K/30, `RES_2880_2880P60` = 5.7K/60) but the full-frame names for 4K (`RES_3840_1920P120` =
4K/120), so do not derive them from the names:

| Screen | Value | Screen | Value | Screen | Value |
|---|---:|---|---:|---|---:|
| 8K/30 | 167 | 5.7K/60 | 252 | 4K/120 | 348 |
| 8K/25 | 166 | 5.7K/50 | 251 | 4K/100 | 250 |
| 8K/24 | 165 | 5.7K/30 | 10 | 4K/60 | 11 |
| 5.7K+/30 | 317 | 5.7K/25 | 19 | 4K/50 | 12 |
| 5.7K+/25 | 318 | 5.7K/24 | 20 | 4K/48 | 208 |
| 5.7K+/24 | 319 | | | 4K/30 | 0 |
| | | | | 4K/25 | 98 |
| | | | | 4K/24 | 97 |

The same values hold in the other video modes; each was set under the mode's function mode and
read on the screen (webcam pointed at the camera, label checked per value):

| Mode (function mode) | Accepted values |
|---|---|
| PureVideo (27) | 8K 30/25/24, 5.7K 30/25/24, 4K 30/25/24 (167…, 10/19/20, 0/98/97) |
| Loop Rec (17), Road / dash cam (63) | the full Video list above (incl. 4K/48 = 208) |
| Timelapse (2) | **11K/30 = 306** (`RES_5632_5632P30`), 8K/30 = 167, 5.7K/30 = 10 |
| TimeShift (12) | 8K/30 = 167, 5.7K/30 = 10 |
| Bullet Time (**4**, `HIGH_FRAME_RATE`) | **5.7K/120 = 307**, **3K/240 = 262** |
| Gimbal (64) | flat output: 4K/30 = **24** (`RES_3840_2160P30`). GET in function mode 64 answers empty, SET works; writing 360° values there makes the screen show "Unknown" |

5.7K/48 (listed in the catalog) could not be set: 476 (`RES_2880_2880P48`), 316, 367 and 448
were refused (200 but the value read back unchanged); 290 was turned into 10. At 4K/120 the
camera shows Active HDR and AdaptiveTone as "Not supported". Switching HDR / AdaptiveTone on the
camera moved options 61, 86 and 87 (not yet mapped).

**Changes made on the camera's own screen** are not pushed to a BLE client and only reach the
options once the camera's menu is closed; while its menu is open, SETs from BLE are also not
applied.

The camera's own catalog (§7) lists every settable attribute and its allowed values per mode:
EV −4…+4 in ⅓ steps, white balance auto or 2000–10000 K, ISO, shutter, colour/log profile, FOV and
more. Values for the X5 enums may differ from the names in the community schema (built for older
cameras): trust the catalog strings (`3840_2160_60`) over enum names.

Notification `0x2065` (CAMERA_NOTIFICATION_WATCH_RES) pushes PhotographyOptions changes:
`{1: [types], 2: {type: value}, 3: ?}`. For example, after a mode change: `{1:[30,40], 2:{30:0,40:12}}`.

### 5.1 Interval / timelapse timing ✅

`GET_TIMELAPSE_OPTIONS` (0x11) `{1: TimelapseMode}` →
`{1: TimelapseOptions{1: duration_s, 2: lapse_time_ms, 3: output_type, 4: accelerate}}`.
`SET_TIMELAPSE_OPTIONS` (0x12) `{1: TimelapseOptions{…}, 2: TimelapseMode}`.

TimelapseMode 2 = interval shooting (default 3000 ms, duration 0 = unlimited), 1 = timelapse video
(2000 ms), 5 = starlapse. Confirmed on the camera screen:

| Mode | Change | Body |
|---|---|---|
| Interval photo (2) | interval 3 → 5 s ("5 s, ∞, 72 MP") | `0a 03 10 88 27 10 02` |
| Timelapse video (1) | interval 2 → 5 s | `0a 03 10 88 27 10 01` |
| Starlapse (5) | total time ∞ → 10 min (field 1 = 600 s) | `0a 03 08 d8 04 10 05` |

For Starlapse the time on screen is this `duration`, not PhotographyOptions type 29 (setting 29 in
mode 18 is stored but not shown).

---

## 6. Camera status (`GET_OPTIONS` 0x08, one type at a time)

The full table, with reply sizes, is in [`data/x5-ble-survey-fw1.13.21.md`](data/x5-ble-survey-fw1.13.21.md).
The useful ones:

| OptionType | Reply value |
|---|---|
| 11 battery_info | `{1: power_type (1 = USB power), 2: level %, 4: ?}` |
| 20 storage_state | `{1: card_state, 2: free bytes, 3: total bytes, 4: location}` |
| 30 firmware revision | `"v1.13.21"` |
| 40 / 41 | current photo / video sub-mode |
| 48 camera type | `"Insta360 X5"` |
| 93 camera posture | number (5 = upright in our test) |

Not supported on this firmware (200 with an empty value): video resolution, photo size, remaining
pictures/time, self-timer, LED, beep and auto power-off as *Options*. Use PhotographyOptions (§5)
for the per-mode equivalents.

**Sound** ✅: `MUTE` (14) is supported. `GET_OPTIONS 08 0e` → `08 0e 12 02 70 <0|1>` (22 B, so the
watch's 20-byte cut loses the value); `SET_OPTIONS 08 0e 12 02 70 01` mutes (mute shown on the camera),
`… 70 00` restores. `LED_SWITCH` (120, `08 78 12 03 c0 07 <v>`) and `BEEP_SWITCH` (121,
`08 79 12 03 c8 07 <v>`) answer 200 to a SET but the value is not stored (read-back stays empty) and
nothing changes: no LED or beep control over BLE on firmware 1.13.21.

**Indicator light and screen lock are not Options.** Every option type 1–195 was read before and after
switching *Indicator Light* off, and again after toggling the screen lock, both in the camera's
swipe-down menu: only battery level (11) and media time (29) changed. `CHILD_MODE` (151,
`ChildModeInfo{enable, close_sound, close_led, close_button}`) answers 200 to a SET but is not stored;
`GET_INTERVALREC_FEEDBACK_CFG` (206) answers 400. No BLE route to the LED or the lock was found.

**Power.** `SET_STANDBY_MODE` (56, `08 01` low energy / `08 02` wake) answers 400. `SET_SHUTDOWN`
(219, empty body) answers 200 and powers the camera off; it then sends no advertisements at all, so it
sends nothing while off.

**Remote power-on ✅ (wake beacon, like Wake-on-LAN).** With `BT_WAKEUP_SW` (97) = 1 (camera setting
*Bluetooth Wake-up*), the off camera listens for an Apple iBeacon advertisement sent by the phone:

```
4C 00 02 15  09 'O' 'R' 'B' 'I' 'T' 09 FF 0F 00  <S1..S6>  00 00 00 00  E4
iBeacon      UUID bytes 0-9 (constant)          UUID 10-15 major minor tx power
```

`S1..S6` = the last six ASCII characters of the camera serial (= the suffix in its BLE name). Format
from the X3 / ONE RS reverse engineering in pchwalek/insta360_ble_esp32. On the X5 (fw 1.13.21) a
Mac advertising it (CoreBluetooth, `kCBAdvDataAppleBeaconKey`; tool `tools/wake.swift`) woke the
camera 14 s after a `SET_SHUTDOWN`. A Connect IQ watch app cannot advertise (central role only), so
the watch itself cannot wake the camera.

**Wake from standby ✅ (X6).** `PHONE_COMMAND_OPEN_OLED` (49 = 0x31, empty body) answers 200 OK
and wakes the camera from screen-sleep / standby while the BLE link is still up — measured on a
retail X6 over UCD2 (gonguru, PR #5). It does nothing for a powered-off camera (there is no link
to answer), but with the link live an idle-slept camera answers nothing else, so the watch sends
one wake before every user command. Its 200 OK carries UCD2 request_id 2, which the watch never
matches as a command ack (acks use 1); the wake arms no retry. `SET_SHUTDOWN` (219) was likewise
re-verified on the retail X6: 200 OK, then the `0x2005` shutdown notification (§8) and the link
drops.

**`GET_STORAGE` (0xA6)** ✅ takes `{1: location}`:

| Body | Reply (code 200) |
|---|---|
| empty | 400 |
| `08 00` (SD card) | 36 B, `{1: {1: card_state, 2: free bytes, 3: total bytes, 4: 0}}` |
| `08 01`, `08 02`, `08 03` | 26 B, `{1: {1: 1 (no card), 2: 0, 3: 0, 4: 1}}`: other storage location |
| `10 xx`, `12 00` | same as `08 00` |
| `12 01` | 400 |

`card_state` is `CardState`: 0 OK, 1 no card, 2 full, 3 invalid format, 4 write-protected,
5 other error. On a 20-byte link the `08 00` reply ends exactly after `card_state`
(`0a 12 08 <state>`), so **the card state can be read at connect time on a watch**; the sizes
(bytes, varints at offset 22 and later) cannot.

`GET_CAMERA_PARAMS_JSON` (0xD8) returns a **zip containing `camera_params.json`** (~126 KB): the
camera's own capability catalog (§7).

---

## 7. Capability catalog (`camera_params.json`)

Two lens layouts: `Sphere06C` (360°, 14 modes) and `Fisheyes06C` (single lens: Photo, Video,
Loop, Selfie/"Me", Super). For each mode it lists `support_attrs`, and for each attribute its allowed
values (`list`), sometimes depending on other attributes (`depend_on`). A summary is in
[`data/x5-mode-catalog-fw1.13.21.md`](data/x5-mode-catalog-fw1.13.21.md).

The `video_sub_mode` / `photo_sub_mode` arrays in it list the available modes per lens layout.

---

## 8. Notifications seen

Names below are the `MessageCode` enum of the official app (v2.37.5 runtime unpack,
2026-12-06) - the full enum, all 591 codes, is in docs/data/messagecode-2.37.5.txt and the
model/registry reading in docs/model-registry.md. Where an X5 observation disagrees with the
enum's suggested meaning, the observation stands and is kept.

| Code | Name | Body |
|---|---|---|
| `0x2003` | BATTERY_UPDATE | `{1: {1: power_type 0 battery / 1 USB, 2: level %, 4: 0}}`, 24 B, e.g. `0a 06 08 01 10 31 20 00`; pushed on plug / unplug |
| `0x2004` | BATTERY_LOW | meaning is in the header |
| `0x2005` | CAMERA_NOTIFICATION_SHUTDOWN | follows the 200 OK of `SET_SHUTDOWN` (seen on a retail X6, gonguru PR #5) |
| `0x2006` | STORAGE_UPDATE (the app enum's name; this doc called it CARD_UPDATE) | `{1: card state, 2: location}`, 20 B, e.g. `08 00 10 00`; also after a file is written. No sizes |
| `0x2010` | CURRENT_CAPTURE_STATUS | `{1: state, 2: …, 7: …}` (the state enum, PRE_RECORD=25 included: docs/model-registry.md) |
| `0x2011` | AUTHORIZATION_RESULT | `{1: 0}` = user tapped Allow |
| `0x2017` | CAM_WIFI_START | empty |
| `0x201b` | (LIVEVIEW_BEGIN_ROTATE in schema) | small varint |
| `0x203c` | DARK_EIS_STATUS | `{1: n}` |
| `0x2040` | SUPPORT_TAKE_PHOTO_ON_REC_STATUS | `{1: 0/1}` - named as a take-photo-during-recording capability; on the X5 it tracks the recording window exactly (1 at record start, 0 at stop - the barrel's X5_RECORD_STATE_NOTIF). The true RECORD_STATUS push, `0x2026`, was never seen on the X5 |
| `0x2053` | CAM_SUBMODE_CHANGE | `{1: photo, 2: video, 3: lens}` (§3.2); opening the gallery on the camera pushes it live with `1: 100` (sub-mode not applicable), bench 2026-12-06 |
| `0x2062` | DASH_CAM_INFO | `{1: card bytes, 2: free bytes, …}` - named for dash-cam mode; on the X5 it carries the storage counters: the same numbers the Options answer carries under id 158 (bench 2026-12-06); observed after STOP while pre-record buffering, not after a closed file |
| `0x2065` | WATCH_RES | PhotographyOptions change push (§5) |
| `0x2067` | WIFI_INTERFERENCE_STATUS | `{1: …, 4: channel}` |

`0x2003` is pushed only when the power source changes (seen three times in 3 s for one cable
replug, as the contact bounced), not on level changes during hours on battery.
The BLE advertisement (manufacturer id 0x1a2b, data `00 XX 01`) carries no status: `XX` counts
down about once per second.

---

## 9. Wi-Fi (TCP 6666): what the phone app does

Decrypted from an 802.11 capture of the official Android app (same framing as BLE). In order:

1. `GET_OPTIONS` (camera type, serial, battery, …), `GET_CURRENT_CAPTURE_STATUS`, then a large
   `GET_OPTIONS`
2. `CHECK_AUTHORIZATION` (initiator 2 = Android)
3. Cloud and status housekeeping (`0xA0`, `0xD9`, `0xE1`, `0x26`, `0x0D` GET_FILE_LIST, `0xC9`)
4. **Mode changes:** `SET_OPTIONS` sub-mode (§3.1), followed by `GET_OPTIONS 08 14 08 b0 01 08 b1 01`
   (storage) and `GET_PHOTOGRAPHY_OPTIONS 08 29 08 63 10 <mode>` (remaining time for that mode)
5. **Photo:** `TAKE_PICTURE {2: GPS, 4: 3, 6: 3}`; **video:** `START_CAPTURE 08 01`, then `UPLOAD_GPS`
   (0x35) during recording, then `STOP_CAPTURE {1: GPS, 2: 1}`

Over Wi-Fi the camera also streams preview and thumbnails. Message counts and bodies are in the
capture analysis (`tools/insta_frames.py`). Note that GPS metadata in captures contains your location.

---

## 10. Limits on Garmin Connect IQ

Connect IQ delivers **at most 20 bytes per notification**, has no MTU request, does not expose the
standard Battery Service and does not implement long reads/writes. The X5 does not split replies, so
on a watch you get the 16-byte header plus the first 4 body bytes only.

| Readable on Connect IQ (≤ 20 B) | Cut off (> 20 B) |
|---|---|
| all control acks (200 / 400) | battery (28 B), storage (41 B), current mode via GET_OPTIONS (28 B) |
| `0x2053` mode push: first two fields (photo, video) | remaining time (≥ 23 B), PhotographyOptions replies |
| capture-status reply: first field (state) | photo / video file name in the ack |
| `0x2011`, `0x2010` (first fields), `0x2006` | `0x2065` WATCH_RES (25–30 B) |
| `0x2003` battery push: power_type only (`0a 06 08 01`) | battery level in the same push (bytes 20–21) |
| `0x2004` low battery; `GET_STORAGE 08 00`: card_state | card free / total space |

Checked against the watch logs: 72 notifications, none longer than 20 bytes, and the notification
after a cut frame always starts a new frame header (the camera never continues a cut frame).
This matches independent measurements by the upstream project on an Epix 2 Pro
([Insta360-Remote-CIQ `PROTOCOL_APK.md`](https://github.com/arsfabula/Insta360-Remote-CIQ) §15,
which also disassembled the official Garmin app v4.27.2: it reads battery with the same
`GET_OPTIONS [11]` and `0x2003`, and storage with option 20 after `0x2006`, so on this firmware it
receives the same cut frames). Garmin tracks the 20-byte limit as an open developer-forum bug.

## 11. Reproduce / extend

Tools are in [`../tools/`](../tools/); see [`tools.md`](tools.md). Contributions welcome, especially:
results from other firmware versions, the highlight-marker body, the unit of `exposure_bias`, and how
long values could reach a 20-byte client.
