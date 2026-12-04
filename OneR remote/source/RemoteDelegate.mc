using Toybox.WatchUi as Ui;
using Toybox.Graphics as Gfx;
using Toybox.Application;
using Toybox.Attention;
using Toybox.BluetoothLowEnergy;
using Toybox.Position;
using Toybox.System as Sys;
using Toybox.Timer;
using Toybox.Lang;
using BLEBarrel;

// The delegate of the ported RemoteView (phase 4 of the PR #2 integration). It is the
// PR's RemoteDelegate, re-welded to this app's verified machinery: the rows answer to
// Levels, the frame of an entry to entryFrame(), the write to sendCMD with the apply
// ask of the mainline flow, and the shot's answer to armPhotoAck. The PR's own
// mode-list, mode-command switch, lapseX5 half and settingMayGo gate are replaced here
// by their mainline equivalents; what stays from the PR is the interaction model -
// BACK moves the focus, UP/DOWN step the focused row, one press is one action.

function buzz(ms) {
	if (Attention has :vibrate) {
		Attention.vibrate([new Attention.VibeProfile(60, ms)]);
	}
}

// Input events in the watch log, the PR's [in] tell. The Sys.println of the app lands
// in the same file the barrel's log lines reach; no second sink.
function inLog(msg) {
	Sys.println("[in] " + msg);
}

// The one rule of the long press (the user's design A, decision of 17 nov.
// 2026): at 700 ms the press belongs to the settings page, under it the press
// belongs to START. The rule is this pure function, and the suite holds it:
// holdAtThresholdFires / holdJustUnderThresholdDoesNotFire for the threshold,
// startPressWaitsForTheRelease for the venues. Everything else here (the arm
// at the key DOWN, the release that decides under the threshold, the pump's
// leg that pages at it, the key down's SELECT that only consumes) carries
// this answer - no Timer object per gesture, the same System.getTimer()
// domain as the three debounces below. The venues are dated by the bench of
// 18 nov. 2026: the base view delivers a key press's SELECT at the key DOWN
// (see onSelect), so no decision may be taken there.
const LONG_PRESS_MS = 700;
function holdingDue(startAt as Lang.Number, now as Lang.Number) as Lang.Boolean {
	return now - startAt >= LONG_PRESS_MS;
}

// The Settings page is no longer an id at all (the user's decision of 17 nov.
// 2026, design B): it is a view pushed above the base, and the pushed view
// answers its rows through the Settings module with the family each row belongs
// to - the mode id for the option rows, "set" for sound and power. The
// pseudo-mode "set", its inSettingsUI() question and the setReturnMode
// accounting of the PR (its barrel kept the return mode as camMode; here that
// name is the camera's own reported mode, a different datum) all fall with it:
// the base view never leaves its mode, so there is nothing to remember.

// The three debounces of this delegate (the tap fallback, the mode-write
// debounce, the settings-write debounce) own no Timer object: an app's Timer
// pool is small (the API documents three by default, host-dependent) and this
// widget shares it with the barrel's one-shot asks and the view's one
// repeating timer - the PR's watch-app budget of four delegate-side timers
// was already over the wall before RemoteView.onShow started its timer, which
// is the "Too Many Timers" crash a widget run takes (the glance session and
// the opened app are one process, one pool). So the delegate books due dates
// in the System.getTimer() domain, and the view's 125 ms tick pumps them
// (RemoteView.onTick -> uiPump.pumpDue). The delegate registers itself here
// at construction; a hidden view simply stops pumping, and a due action
// runs at the next show - never lost while the app lives.
var uiPump = null;

// The id of the mode the watch is showing, kept beside currentMode (which is a frame in
// this app, not an id). The echo gate is armed with the id, never the frame.
var currentModeId = "DefaultV";

// The mode wheel and the Mode menu answer the chain, not a hand-written list: the
// rows of the level in force, [label, id] pairs in the order of the table. The ucd2
// sentinel row of the replacing level stays where the table put it (its selection
// arms the envelope). The "Settings" entry of the levels that had option rows fell
// with the pseudo-mode it named (17 nov. 2026): the wheel and the menu only ever
// name modes again, the one action that reaches the settings page is the long
// gesture and the gear, both calling openSettingsPage.
function modeList() {
	var out = [];
	var rows = Levels.rowsMain(BLEBarrel.menuLevel);
	var i = 0;
	while (i < rows.size()) {
		out.add([rows[i][Levels.RLB], rows[i][Levels.RID]]);
		i += 1;
	}
	return out;
}

// Settings writes cross only once the camera is settled: the barrel's one rule
// (its device method names it) - the echo of a mode write, or that hold's end;
// the camera answers 400 while it is still switching. This copy once asked the
// echo alone, and the wrist reproduction of 13 nov. named what that costs: a
// mode rewrite aimed at a mode the camera already holds gets an ack but no
// echo, so the echo-only gate stays shut for the whole session and the user's
// settings write never crosses (runs 5/6, the 18MP->72MP that never arrived).
// Same two datums, same rule as the barrel, no stricter copy.
function settingMayGo() {
	if (BLEBarrel.modeReqId == null) { return true; }
	return Sys.getTimer() >= BLEBarrel.modeHoldUntil;
}

class RemoteDelegate extends Ui.BehaviorDelegate {
	hidden var dev;
	hidden var dueSend = null;   // due dates, System.getTimer() domain - see pumpDue, no Timer objects
	hidden var pendingSend = false;
	hidden var dueSet = null;
	hidden var dueTap = null;
	// The press in progress of START (the user's design A, 17 nov. 2026, its
	// venues corrected by the bench of 18 nov.): the key down arms this stamp;
	// the release under the threshold (onKeyReleased, it decides) or the view's
	// tick at the threshold (pumpDue, it pages) is what answers. No due date is
	// booked and no flag is kept: the tick asks holdingDue of this stamp every
	// 125 ms, so the rule stays the only comparison in the file.
	hidden var heldStartAt = null;
	hidden var startKeyAt = null;   // time of the last START key press (onKeyPressed), null = none pending
	hidden var tapPending = false;
	hidden var pendingSetFrames = null;
	hidden var pendingSetKey = null;
	hidden var settingHeld = false;   // this write's hold has been printed once (trace hygiene)
	// One datum of the pose below: the row this session already posed and could
	// not apply (a doc row, no frame) or has no frame to write (the sentinel of
	// a replacing level). Asked a second time it answers the same absence, and
	// the pump would print that refusal every 125 ms.
	hidden var poseHeld = null;

	function initialize(device) {
		BehaviorDelegate.initialize();
		dev = device;
		// No Timer.Timer() here, deliberately: see the uiPump note above.
		uiPump = self;
	}

	// Connect IQ turns a screen tap into the SELECT behaviour first and only calls
	// onTap when onSelect returns false. A START press always reaches onKeyPressed
	// (KEY_ENTER) before onSelect, a tap never does. So onSelect without a fresh
	// START key press is a tap: hand it to onTap (which knows where the finger
	// was). If no onTap follows, the fallback deadline runs START on the next
	// pump, so a tap is never lost.
	function onSelect() {
		var key = startKeyAt != null && Sys.getTimer() - startKeyAt < 2000;
		inLog("select key=" + key);
		startKeyAt = null;
		if (!key) {
			tapPending = true;
			dueTap = Sys.getTimer() + 150;
			return false;
		}
		// The SELECT of a key press consumes and decides nothing. The bench of
		// 18 nov. 2026 (marq + epix sims, the author's runs: "ca demarre
		// directement un enregistrement") named what this port had assumed
		// away: the base view delivers this callback at the key DOWN, a few ms
		// after onKeyPressed, and that moment says nothing of the press length.
		// The decision belongs to the venues that know the length: the release
		// under the threshold (onKeyReleased, it shoots) and the tick at the
		// threshold (pumpDue, it pages). A host that never delivers the release
		// is answered by the leg too - at the threshold, as a long press - and
		// the [in] key up line of onKeyReleased names such a host at the bench.
		// The tap fallback above keeps its own deadline: a tap has no release
		// to wait for.
		return true;
	}

	function onTapTimeout() as Void {
		if (tapPending) { tapPending = false; inLog("fallback START (no tap followed)"); runStart(); }
	}

	// START (or a tap outside the rows): one press, one action, no menus. The rungs are
	// this app's verified capture flow, not the PR's: the mode frame was written at the
	// selection (flushMode), so the press only ever sends the start, the stop, or the
	// capture pair (cmdApply then the capture frame), and the capture pair arms its
	// answer (armPhotoAck). The PR's timed-photo half (lapseX5, the PR's own START /
	// STOP_TIMELAPSE pair) is not taken: this app runs interval and starlapse on the
	// 0x03 / 0x04 pair the bench verified, so a recording ends with cmdStopRec like any
	// other recording.
	function runStart() {
		var s = uiState(dev);
		inLog("START state=" + s + " mode=" + currentModeId + " focus=" + Settings.focus);
		if (s == UI_SEARCHING) {
			// A press during an open scan reaches nothing: the transport answers it
			// at its scanning guard (barrel transmit). Truth of the comment as the
			// bench of 12 nov. proved it - the barrel does NOT rescan on its own
			// after an exhausted round; that state is NOT_FOUND below, and its
			// press is the retry.
			return true;
		}
		if (s == UI_NOT_FOUND) {
			// "Retry now" is true here: the frame is sent, the transport finds no
			// device and restarts the scan (barrel transmit, the device-null leg).
			// The empty frame reaches no bond - transmit returns at that leg.
			dev.sendCMD(new [0]b);
			return true;
		}
		if (s == UI_RECORDING) {
			BLEBarrel.recState = BLEBarrel.stateStopping;
			dev.sendWakeOled();
			dev.sendCMD(BLEBarrel.cmdStopRec);
			buzz(80);
			Ui.requestUpdate();
			return true;
		}
		if (s == UI_STARTING || s == UI_STOPPING || s == UI_BUSY) {
			// Camera never confirmed: drop back to ready so the next press retries.
			BLEBarrel.recState = BLEBarrel.stateStopRec;
			BLEBarrel.mMessage = BLEBarrel.currentLabel + "\n" + BLEBarrel.startMessage;
			Ui.requestUpdate();
			return true;
		}
		// READY: start recording / take the shot
		dueSend = null;   // a pending mode write is flushed now, not later
		flushMode();
		dev.sendWakeOled();
		BLEBarrel.recState = BLEBarrel.stateStarting;
		if (BLEBarrel.photoCaptureMode) {
			var captureFrame = BLEBarrel.cmdSetPhoto;
			if (BLEBarrel.photoBurstMode) {
				captureFrame = BLEBarrel.cmdSetPhotoBurst;
			}
			Sys.println("[cap] " + currentModeId + " burst=" + BLEBarrel.photoBurstMode.toString());
			dev.sendCMD(BLEBarrel.cmdApply);
			dev.sendCMD(captureFrame);
			dev.armPhotoAck();
		} else {
			Sys.println("[start] " + currentModeId);
			dev.sendCMD(BLEBarrel.cmdStartRec);
		}
		buzz(150);
		Ui.requestUpdate();
		return true;
	}

	// Touch: a tap on a base-page row focuses it (the modern touch way, kept by
	// the user's decision 5 of 17 nov. 2026, validated at the epix bench); a tap
	// on the gear pushes the settings page; a tap elsewhere is START. Swipes
	// arrive as onPreviousPage / onNextPage, so swiping up / down changes the
	// focused value.
	function onTap(evt) {
		tapPending = false;
		dueTap = null;   // the tap answered itself: no fallback
		if (gearTapped(evt)) { openSettingsPage(); return true; }
		if (focusRowAt(evt)) { return true; }
		return runStart();
	}

	// A long press at the screen is the settings page, the same single action as
	// a long press on the START key (the user's decision 2 of 17 nov. 2026,
	// "boutons comme tactiles" - one gesture, one action, on both generations).
	// The per-row focus this entry used to answer gave way to the gesture; the
	// tap still focuses a row, above.
	function onHold(evt) {
		openSettingsPage();
		return true;
	}

	// The gear's target is the circle the view published for the icon it drew
	// this frame (RemoteView.drawSettingsCue writes gearHit, and a frame that draws
	// no gear publishes no target): the area of the entry follows the drawn
	// affordance, at whatever angle the icon stands - it moves with decision 6
	// and the target needs no second edit.
	hidden function gearTapped(evt) {
		if (gearHit == null) { return false; }
		var xy = evt.getCoordinates();
		var dx = xy[0] - gearHit[0];
		var dy = xy[1] - gearHit[1];
		return dx * dx + dy * dy <= gearHit[2] * gearHit[2];
	}

	hidden function focusRowAt(evt) {
		if (uiState(dev) != UI_READY || Settings.hitYs == null) { return false; }
		var xy = evt.getCoordinates();
		var i = Settings.rowAt(xy[0], xy[1]);
		inLog("tap " + xy[0] + "," + xy[1] + " -> entry " + i);
		if (i < 0) { return false; }
		Settings.focus = i;
		buzz(20);
		Ui.requestUpdate();
		return true;
	}

	// START key timestamp for the tap discrimination (see onSelect). The same
	// instant arms the press in progress (heldStartAt): the release below or
	// the view's tick will decide its length - the press owns no Timer.
	function onKeyPressed(evt) {
		if (evt.getKey() == Ui.KEY_ENTER) {
			startKeyAt = Sys.getTimer();
			heldStartAt = startKeyAt;
		}
		return false;
	}

	// The release of START: under the threshold it is where a short press
	// decides. A release at or after the threshold says nothing more - the tick
	// has already booked the press as long, and what it pages, it does not
	// undo. Whether every host delivers this callback is design risk 1, unknown
	// #1 of the bench, still open on real hardware: the [in] key up line below
	// names the hosts that answer it, and where none answers, the threshold
	// leg of pumpDue is what answers.
	function onKeyReleased(evt) {
		if (evt.getKey() != Ui.KEY_ENTER) { return false; }
		var now = Sys.getTimer();
		inLog("key up ENTER held=" + (heldStartAt != null ? (now - heldStartAt).toString() : "none") + "ms");
		if (heldStartAt == null) { return false; }
		if (holdingDue(heldStartAt, now)) { return false; }
		heldStartAt = null;
		runStart();
		return false;
	}

	// BACK: never overloaded (the user's ruling, 17 nov. 2026 evening — "le back
	// doit etre propre et servir uniquement a sortir de l'app"). This class owns
	// no onBack anymore: from the base view the system answers the gesture by
	// its own standard mechanism, and on the widget-loop devices that mechanism
	// is the only clean exit there is - System.exit() is a firmware no-op (the
	// SDK's own table names the forty such products), the base view of a true
	// widget may not be popped, and Garmin's engineers on its forum name no
	// other way ("a clean exit always requires the user to press BACK at the
	// top level"). On a glance device the same unclaimed BACK is what the
	// glance list answers. The exit ladder of that same morning lived exactly
	// one commit in this file's history: the user's benches judged it twice -
	// it hid the one pure exit, and on that generation the values it climbed
	// toward were out of the app's reach anyway, the SDK being formal ("will
	// never receive either the up/down button or up/down swipe events" on the
	// base view). Reaching a setting moves, by the same ruling the same day,
	// to a pushed view where every key does answer. Long-press BACK stays the
	// OS's; the menu a hold-UP opens is the Mode menu of onMenu, it carries no
	// exit row.

	// UP / DOWN in ready state: change the focused row (the mode, or a setting).
	hidden function stepFocused(dir) {
		if (Settings.focus == 0) { stepMode(dir); return; }
		var rows = Settings.rows(currentModeId);
		if (Settings.focus > rows.size()) { Settings.focus = 0; stepMode(dir); return; }
		var row = rows[Settings.focus - 1];
		if (row[3] == :power) { return; }
		stepRow(currentModeId, row, dir);
	}

	// One setting step, one leg: the base page above and the pushed settings
	// page (SettingsPageDelegate, through the live delegate uiPump) write
	// identically here - the frames built, the deferred write booked, the pump
	// and its mode-change guard answering (the user's design B of 17 nov.
	// 2026: "l'écriture différée et sa attente de changement de mode sont
	// gardées telles quelles"). The family id names the row's family to the
	// module: the current mode's id for its option rows, "set" for the page's
	// sound and power rows - the pseudo-mode passed "set" everywhere by
	// construction, and the page must not lose that distinction quietly.
	// Public, like pumpDue: the pushed page's delegate reaches it through
	// uiPump, the same way RemoteView reaches the pump (hidden would ask the
	// compiler a class-vs-file visibility question this file never tests).
	function stepRow(id, row, dir) {
		pendingSetFrames = Settings.step(id, row, dir);
		pendingSetKey = Settings.key(id, row);
		settingHeld = false;   // this write's deferral, when it comes, is named once
		dueSet = Sys.getTimer() + 800;
		Ui.requestUpdate();
	}

	// The one action of every settings entry - long press START (the pump's
	// threshold leg), long press at the screen (onHold), tap of
	// the gear (onTap): push the settings page above the base (the user's
	// decisions 2 and 3 of 17 nov. 2026). It is this class's method rather
	// than the file-level function the plan first named: the page writes
	// through this instance's deferred-write state (the stepRow note above),
	// and the live instance is already what every caller here reaches (the
	// uiPump note). One gesture named, one action, on both generations.
	function openSettingsPage() {
		var fams = collectSettingsRows();
		var view = new SettingsWheelView(fams);
		var del = new SettingsWheelDelegate(self, dev, view, fams);
		Ui.pushView(view, del, Ui.SLIDE_UP);
	}

	function flushSetting() as Void {
		if (pendingSetFrames == null) { return; }
		if (!settingMayGo()) {
			// the camera is still switching modes: the pump re-enters this
			// function 300 ms later (a due date, never a Timer object). The
			// wait was once silent - the 13 nov. reproduction searched a whole
			// session for a write that never crossed; one line, once per armed
			// write, names the wait from now on.
			if (!settingHeld) {
				settingHeld = true;
				Sys.println("[set] " + pendingSetKey + " held, a mode write is still in its window");
			}
			dueSet = Sys.getTimer() + 300;
			return;
		}
		var frames = pendingSetFrames;
		pendingSetFrames = null;
		dev.sendWakeOled();
		var i = 0;
		while (i < frames.size()) {
			dev.sendCMD(frames[i]);
			i += 1;
		}
		// the last frame's answer decides the row's ok / refused mark (the PR's
		// sendSettingX5 discipline, on this app's armWriteAck witness)
		dev.armWriteAck(pendingSetKey);
		// The crossing gets its own line: the bench of 18 nov. judged a
		// setting only from the camera's silence. One line per write, at the
		// moment the frames go to the transport, the same [set] prefix as the
		// held leg - together they name every write's fate at the bench.
		Sys.println("[set] " + pendingSetKey + " sent x" + frames.size().toString());
		Ui.requestUpdate();
	}

	// UP: highlight while recording, otherwise previous mode (-)
	function onPreviousPage() {
		var s = uiState(dev);
		if (s == UI_RECORDING) {
			dev.sendCMD(BLEBarrel.cmdHighlight);
			buzz(40);
			toast("Highlight added");
			return true;
		}
		if (s == UI_READY) { stepFocused(-1); return true; }
		return false;
	}

	// DOWN: Track That while recording, otherwise next mode (+)
	function onNextPage() {
		var s = uiState(dev);
		if (s == UI_RECORDING) {
			dev.sendCMD(BLEBarrel.cmdTrackThat);
			buzz(40);
			toast("Track That");
			return true;
		}
		if (s == UI_READY) { stepFocused(1); return true; }
		return false;
	}

	// Change the shown mode at once; tell the camera only once the user settles.
	// Public, like stepRow and pumpDue: the level-0 wheel vector (the store's
	// ERA report of 19 nov. 2026) names this function by name - its callers,
	// stepFocused and the record-state guards, sit behind a READY state no unit
	// route leads to (the note at the absent-camera vector in UiTest).
	function stepMode(dir) {
		var items = modeList();
		if (items.size() == 0) {
			// Level 0 names an empty menu by decision (the CdC note at the
			// barrel's model chain, BLEBarrel :4050): a wheel with no row
			// does not move. The rotation below is a modulo by that size -
			// the Invalid Value of the store's report of 19 nov. 2026
			// (Forerunner 970, 1.0.0, the chain 441 <- 330 <- 428).
			return;
		}
		var idx = 0;
		var i = 0;
		while (i < items.size()) {
			if (items[i][0].equals(BLEBarrel.currentLabel)) { idx = i; break; }
			i += 1;
		}
		idx = (idx + dir + items.size()) % items.size();
		applyMode(dev, items[idx][1], items[idx][0], false);
		BLEBarrel.modeHoldUntil = Sys.getTimer() + 3800;   // browsing: don't let late camera echoes move the cursor
		pendingSend = true;
		dueSend = Sys.getTimer() + 800;
		Ui.requestUpdate();
	}

	function flushMode() as Void {
		if (pendingSend) {
			pendingSend = false;
			sendCurrentMode(dev);
		}
	}

	// The one pump of the three debounces, entered from the view's single
	// repeating timer (RemoteView.onTick calls this through uiPump). Writes
	// first, so a START fallback that becomes due in the same window acts on
	// a settled state - the same order the PR's three one-shot timers reached
	// their callbacks, without owning three Timer objects.
	function pumpDue() as Void {
		// The pose first: it is a due of the same kind as the three below (the
		// screen's own pair of data became incoherent), and it owns no frame of
		// its own - it arms the mode write through pendingSend/dueSend below.
		poseMode();
		var now = Sys.getTimer();
		if (dueSend != null && now >= dueSend) {
			dueSend = null;
			flushMode();
		}
		if (dueSet != null && now >= dueSet) {
			dueSet = null;
			flushSetting();
		}
		if (dueTap != null && now >= dueTap) {
			dueTap = null;
			onTapTimeout();
		}
		// The long-press leg, last of the four: at the threshold the press belongs
		// to the page. A release under the threshold has already disarmed the stamp
		// and decided; the key down's SELECT owns nothing here. Where a host never
		// delivers the release, this leg is also where a short press lands, as a
		// long one - the [in] key up line of onKeyReleased is what names such a
		// host at the bench.
		if (heldStartAt != null && holdingDue(heldStartAt, now)) {
			inLog("long press " + (now - heldStartAt).toString() + " ms: settings page");
			heldStartAt = null;
			openSettingsPage();
		}
	}

	// The pose of the mode when the screen's two data no longer name one row of
	// the level in force. The rule and its order live in one place,
	// Levels.poseFor: the mode this camera last CONFIRMED holding (the barrel
	// kept it under the name at that echo), else the first row of the level -
	// the normal video of that line. This is the screen's truth, not a guess
	// about the camera: the X5 never names its mode at a connect (the 0x2017
	// push is the periodic ack, a 0x2053 echo only follows OUR write,
	// GET_OPTIONS is cut at octet 20 - the bench of 12 nov. re-reads all three),
	// so no read could fill this screen. Two observations named this rule: the
	// title "Default Video" (open()'s own pose) over the eleven dots of the
	// measured ladder with an empty row list, and that same title over the
	// TIMER/SIZE/EV/LENS rows of the photo row after the camera was
	// power-cycled - the title is the barrel's datum, the rows are this class's,
	// and only a pose applied to both puts them back on one row.
	//
	// The write below is what makes the claim an action: the same pair the
	// wheel's selection sends (the frame, then the apply), armed at the
	// barrel's echo gate by sendCurrentMode. It is booked 3 s after the bond,
	// past the three connect asks (auth 500 ms, cam state 1500 ms, card
	// 2500 ms), so the pose never slips between them. A row this barrel has
	// no frame for is refused by applyMode and changes nothing - the mode the
	// camera holds stays, as the chain's rule says.
	hidden function poseMode() as Void {
		// Never pose or reset a mode while a recording or capture transition is active:
		// applyMode() resets recState to stateStopRec, which wiped a recording restored
		// across an app close/reopen or mid-recording BLE link drop.
		if (BLEBarrel.recState != BLEBarrel.stateStopRec) { return; }
		var level = BLEBarrel.menuLevel;
		// A mode belongs to a camera: no bond, no pose. The absence screen
		// (UI_NOT_FOUND) is what the screen shows there, and the pose stays
		// due for the bond that answers it.
		if (dev == null || !dev.hasLink()) { return; }
		var pose = Levels.poseFor(level, dev.peekKeptModeId(), currentModeId, BLEBarrel.currentLabel);
		if (pose == null) { return; }
		var id = pose[Levels.RID] as Lang.String;
		var label = pose[Levels.RLB] as Lang.String;
		if (poseHeld != null && poseHeld.equals(id)) { return; }
		Sys.println("[pose] level=" + level.toString() + " title=" + BLEBarrel.currentLabel + " rows=" + currentModeId + " do not name one row, taking " + id);
		applyMode(dev, id, label, false);
		if (pose[Levels.RFAM].equals("x")) {
			// The sentinel row of a replacing level arms the envelope and has no
			// frame to write (the row's family says so) - the pose is over.
			poseHeld = id;
			return;
		}
		if (!currentModeId.equals(id) || !BLEBarrel.currentLabel.equals(label)) {
			// applyMode refused (no frame for that row): the mode the camera
			// holds stays, and so does the name the screen carries for it.
			poseHeld = id;
			Sys.println("[pose] " + id + " refused, the mode stays " + BLEBarrel.currentLabel);
			return;
		}
		BLEBarrel.modeHoldUntil = Sys.getTimer() + 3800;
		pendingSend = true;
		dueSend = Sys.getTimer() + 3000;
	}

	function onMenu() {
		if (uiState(dev) == UI_RECORDING) {
			return true; // don't change mode mid-recording
		}
		var items = modeList();
		var menu = new Ui.Menu2({:title => "Mode"});
		var focus = 0;
		var i = 0;
		while (i < items.size()) {
			var cur = items[i][0].equals(BLEBarrel.currentLabel);
			if (cur) { focus = i; }
			menu.addItem(new Ui.MenuItem(items[i][0], cur ? "current" : null, items[i][1], {}));
			i += 1;
		}
		// The row of the position intent is a permanent option, independent of
		// the level in force (the user's ruling, 13 nov.): it stands in the menu
		// wherever the menu stands. Selecting it keeps the flag and calls
		// Main.gpsSync, which names the flip at [gps]. The subtitle states the
		// user's intent, the same reading the mainline's row gives; the fact of
		// the radio belongs to the [gps] line, never here.
		if (BLEBarrel.menuLevel >= 2) {
			menu.addItem(new Ui.MenuItem("Settings", null, "settingsopen", {}));
		}
		menu.addItem(new Ui.MenuItem("GPS overlay", BLEBarrel.GPSon ? "on" : "off", "GPSon", {}));
		// the bench axis of the level chain: forcing a model, the same choices as the
		// mainline menu, so the Phase 5 runs keep their forcing entry in the new UI too
		menu.addItem(new Ui.MenuItem("Force model", null, "forceopen", {}));
		// Power off camera lives explicitly in this menu (reached only by scrolling
		// with UP/DOWN buttons), never inside Settings auto-advance.
		if (BLEBarrel.menuLevel >= 2) {
			menu.addItem(new Ui.MenuItem("Power off camera", null, "poweroff", {}));
		}
		// No "Exit app" row here anymore (decision of 17 nov. 2026): on the
		// widget-loop devices Sys.exit() is the firmware's no-op, and leaving
		// stands in BACK alone on both generations - BACK is never overloaded.
		menu.setFocus(focus);
		Ui.pushView(menu, new ModeDelegate(dev), Ui.SLIDE_UP);
		return true;
	}

	// Le geste de l'indicateur d'action (regle de l'utilisateur, 16 nov.) :
	// les montres sans comportement menu - Venu 4, Venu X1, vivoactive 6,
	// Approach S72 - ne connaissent que celui-la, et c'est le geste qu'elles
	// montrent a l'ecran hors application, donc deja connu de l'utilisateur.
	// Le delegue ne remplace pas onMenu, il s'y range : un seul menu, deux
	// gestes. La vue active l'indicateur (RemoteView.onShow) ; sur les cinq
	// boutons le systeme n'appelle pas ce geste ici, onMenu reste la voie.
	function onActionMenu() {
		return onMenu();
	}
}

// Select a mode: this app's own selection flow - the row of the chain answers the
// family and the key (one datum, no second list), entryFrame() answers the frame, and
// a row the chain never measured over BLE is refused here and writes nothing. The
// start/stop patches of the reference-app rungs (HDR video, Timelapse, Interval) are
// the mainline's, kept for the levels whose entries ride those rungs.
function applyMode(dev, id, label, send) {
	// Reset start/stop commands; some rungs patch them below (the PR's reset, the same
	// arrays the mainline's selection flow reassigns at its own top).
	BLEBarrel.cmdStartRec = [0x12, 0, 0, 0, 0x4, 0, 0, 0x4, 0, 0x2, 0xff, 0, 0, 0x80, 0, 0, 0x8, 0x1]b;
	BLEBarrel.cmdStopRec = [0x12, 0, 0, 0, 0x4, 0, 0, 0x5, 0, 0x2, 0xff, 0, 0, 0x80, 0, 0, 0x10, 0x1]b;
	BLEBarrel.recState = BLEBarrel.stateStopRec;

	// GPS photo of the legacy lines (the mainline's measured path, case p0 and case
	// Photo): the fix is written into the photo header before the mode. That header
	// is a frame of the older envelope - at the X5 line the rows carry other ids,
	// and a header of another protocol is refused by the barrel's ceiling - so this
	// only ever runs where it was verified at the bench.
	if ((id.equals("p0") || id.equals("Photo")) && BLEBarrel.GPSon) {
		var ginfo = Position.getInfo();
		if (ginfo != null && ginfo.position != null) {
			var gloc = ginfo.position.toDegrees();
			if (gloc != null && gloc.size() >= 2) {
				BLEBarrel.cmdSetPhoto = dev.photoGpsHeader(gloc[0], gloc[1], ginfo.altitude);
			}
		}
	}

	var row = Levels.rowOfId(BLEBarrel.menuLevel, id);
	var fam = "v";
	var key = id;
	if (row != null) {
		fam = row[Levels.RFAM];
		key = row[Levels.RKEY];
	}
	var frame = entryFrame(id);
	if (frame == null) {
		// A doc row, or an id this barrel has no verified frame for: the entry is shown
		// and refused at its selection, and writes nothing (the chain's rule, kept from
		// the mainline's menu - the mode the camera holds stays).
		Sys.println("[refused] " + id + " writes nothing, the mode stays " + BLEBarrel.currentLabel);
		return;
	}

	var photoFam = fam.equals("p");
	BLEBarrel.videoMode = !photoFam;
	BLEBarrel.photoBurstMode = id.equals("p3") || key.equals("PhotoBurst");
	BLEBarrel.photoCaptureMode = photoFam;
	Sys.println("[vw] " + id + " photoFam=" + photoFam.toString() + " after=" + BLEBarrel.videoMode.toString());

	// The reference-app rungs of the levels below the X5 line: HDR video, Timelapse and
	// Interval ride patched start/stop commands (the mainline's switch, case for case).
	if (id.equals("HDR") || id.equals("HDRVideo")) {
		BLEBarrel.cmdStartRec[17] = 0x03; BLEBarrel.cmdStartRec[7] = 0x04;
		BLEBarrel.cmdStopRec[17] = 0x03; BLEBarrel.cmdStopRec[7] = 0x05;
	} else if (id.equals("TimeLapse")) {
		BLEBarrel.cmdStartRec[7] = 0x16;
		BLEBarrel.cmdStopRec[16] = 0x08; BLEBarrel.cmdStopRec[7] = 0x17;
	} else if (id.equals("BulletTime")) {
		BLEBarrel.cmdStartRec[17] = 0x02; BLEBarrel.cmdStopRec[17] = 0x02;
	} else if (id.equals("PhotoInterval")) {
		BLEBarrel.currentMode = frame;
		BLEBarrel.cmdStartRec[17] = 0x02; BLEBarrel.cmdStartRec[7] = 0x16;
		BLEBarrel.cmdStopRec[17] = 0x02; BLEBarrel.cmdStopRec[16] = 0x08; BLEBarrel.cmdStopRec[7] = 0x17;
		BLEBarrel.currentLabel = label;
		currentModeId = id;
		BLEBarrel.mMessage = label + "\n" + BLEBarrel.startMessage;
		if (send) { sendCurrentMode(dev); }
		return;
	}

	currentModeId = id;
	BLEBarrel.currentMode = frame;
	BLEBarrel.currentLabel = label;
	BLEBarrel.mMessage = label + "\n" + BLEBarrel.startMessage;
	Sys.println("[mode] " + id + " -> " + label + " frame=" + frame.size().toString() + " o");
	if (send) { sendCurrentMode(dev); }
}

// Write the mode the watch settled on: the mainline's verified apply pair (the frame,
// then the state ask), armed at the barrel's echo gate with the id - the gate the
// mainline built in phase 3, fed here as the PR fed its own modeReq.
function sendCurrentMode(dev) {
	if (currentModeId.equals("DefaultV")) { return; }
	var m = BLEBarrel.currentMode;
	if (!(m instanceof Lang.ByteArray)) { return; }
	BLEBarrel.modeReqId = currentModeId;
	BLEBarrel.modeHoldUntil = Sys.getTimer() + 3000;
	Sys.println("[apply] " + currentModeId + " frame=" + m.size().toString());
	dev.sendWakeOled();
	dev.sendCMD(m);
	dev.sendCMD(BLEBarrel.cmdApply);
}

class ModeDelegate extends Ui.Menu2InputDelegate {
	hidden var dev;

	function initialize(device) {
		Menu2InputDelegate.initialize();
		dev = device;
	}

	function onSelect(item) {
		var id = item.getId() as Lang.String;
		if (id.equals("settingsopen")) {
			if (uiPump != null) {
				uiPump.openSettingsPage();
			}
			return;
		}
		if (id.equals("poweroff")) {
			confirmPowerOff(dev, true);
			return;
		}
		if (id.equals("forceopen")) {
			// CdC item 159, the ceiling of a visit of the axis — the same rule the
			// mainline's entry of the same name answers (InputDelegate :657-668): a
			// fresh opening of the forcing submenu is a fresh ceiling, the way a
			// fresh bond is one. Without this site the ported app carries the defect
			// the sim bench named on 15 nov.: the only reset of the counter lived in
			// the MenuLevel entry, an entry this UI does not carry, so a forced run
			// died for good at the tenth write ([hook] refused) and no choice could
			// re-arm it before an app restart. The entry that opens the submenu of
			// the axis in this UI is the one below — it ends one visit and takes the
			// counter of the forcing back; the print answers at the site that decides
			// it (criterion 14 of 11.3), never by the absence of a count.
			BLEBarrel.hookSent = 0;
			Sys.println("[hook] reset sent=0");
			var menu = new Ui.Menu2({:title => "Force model"});
			addMenuLevelItems(menu);
			Ui.pushView(menu, new ForceModelDelegate(), Ui.SLIDE_IMMEDIATE);
			return;
		}
		if (id.equals("GPSon")) {
			BLEBarrel.GPSon = !BLEBarrel.GPSon;
			mainApp.gpsSync();
			item.setSubLabel(BLEBarrel.GPSon ? "on" : "off");
			return;
		}
		applyMode(dev, id, item.getLabel(), true);
		Ui.popView(Ui.SLIDE_DOWN);
		Ui.requestUpdate();
	}
}

// The forcing choices of the level chain (the mainline's addMenuLevelItems list:
// force<model> / forceother / forceoff). Same datums the mainline's Menu2Delegate sets: the forcing
// lands at the selection of the choice, where the datum of the run changes.
class ForceModelDelegate extends Ui.Menu2InputDelegate {
	function initialize() {
		Menu2InputDelegate.initialize();
	}

	function onSelect(item) {
		var id = item.getId() as Lang.String;
		// What a forcing choice answers is the same datum the generated route answers at
		// its own selection (InputDelegate :604-641): the pair (testModel, testLevel)
		// the chain clears at the next link, the level and the model in force for the
		// run, the envelope that follows the model, the radio that follows the position
		// axis, and the confirmation kept under the name on air. This site set only the
		// pair, and called noteConfirmedLevel() without arguments — a latent crash
		// since the weld of 60304c7, named at the sim bench of 15-nov-2026: a line
		// "[force] X6 level=3" followed by "Not Enough Arguments" and the app's death.
		// The entry is the one the user reaches (the "Force model" item of the main
		// menu), so it answers the question the user asked.
		var forcedModel = "";
		var forcedLevel = -1;
		if (id.equals("forceoff")) {
			// "off" answers again by the model the bond named: the choice names it,
			// and the level answers the chain at the index of that name, so off can
			// never disagree with a detection.
			forcedModel = BLEBarrel.detectedModel;
			forcedLevel = Levels.levelOfName(forcedModel);
		} else if (id.equals("forceother")) {
			// "Other" names no model of the table: the level 0 base, the app of
			// start, stop and state alone. The level is dictated here, the datum
			// the mainline's selecteur of the same choice dictates (the user's
			// ruling of 16 nov. 2026) — the substring below would hand a name the
			// chain does not answer, so this branch stands before it.
			forcedModel = "Other";
			forcedLevel = 0;
		} else {
			forcedModel = id.substring(5, id.length());
			forcedLevel = Levels.levelOfName(forcedModel);
		}
		if (forcedLevel != -1) {
			BLEBarrel.testLevel = forcedLevel;
			BLEBarrel.testModel = forcedModel;
			BLEBarrel.menuLevel = forcedLevel;
			BLEBarrel.capModel = forcedModel;
			if (forcedLevel == 3) {
				// The UCD2 envelope, the state a real X6 connection arms at the bond.
				BLEBarrel.ucd2Armed = true;
				BLEBarrel.x5Armed = false;
			} else {
				BLEBarrel.ucd2Armed = false;
				// The arming of the X5 follows the model of the matrix in force, not its
				// level: the prefix chain of the barrel arms the X5 protocol for the X5
				// only (BLEBarrel.mc:2040), and leaves it disarmed for the models of the
				// older envelope and of the X4 line, so the arming follows the model the
				// way a connection does, and never the level of a gate.
				BLEBarrel.x5Armed = forcedModel.equals("X5");
			}
			// The position axis re-asks its decision at the site that changes the
			// family in force (Main.gpsSync, item 8 of the integration).
			mainApp.gpsSync();
			// The user's confirmation of a model and level, kept by the name on air
			// beside the chain's answer (item 7 of the integration) — the call the
			// crash left without arguments; the body of noteConfirmedLevel guards the
			// absent name itself.
			bleDevice.noteConfirmedLevel(BLEBarrel.deviceName, forcedLevel);
			// The choice that names the camera the user owns - "off", or a model equal
			// to the one the bond named - sends no frame of another protocol over this
			// bond, so the ceiling of the axis never applies and the forcing answers
			// disarmed: the same rule the generated route of the submenu already
			// answers at InputDelegate :646-657, now in the words the barrel owns
			// (clearForcing, :3190). Without it this site left the pair set to the
			// detected model:
			// hookForced() stayed true for an ordinary run, the ceiling counted that
			// run's writes, and past the ceiling every write of the user's own camera
			// was refused with "[hook] refused" - found by the named review of
			// 15-nov-2026. This is the third difference between these two sites found
			// the hard way (52e2549, 05f6e7b, this one); naming the rule once is where
			// the drift ends. The line below names the state in force for the rest of
			// the selection, never an absence (criterion 14 of 11.3).
			if (forcedModel.equals(BLEBarrel.detectedModel)) {
				// The clearing is answered by the class that owns the forcing
				// machinery (BleDevice, the single instance of the run), the way
				// this delegate already asks the link its other questions.
				bleDevice.clearForcing();
			}
			Sys.println("[force] " + forcedModel + " level=" + forcedLevel.toString()
				+ " forced=" + (!BLEBarrel.testModel.equals("")).toString()
				+ " sent=" + BLEBarrel.hookSent.toString());
		} else {
			// A name the chain does not answer: no model in force, no envelope
			// forced - the datum named once, in the barrel's link class.
			bleDevice.clearForcing();
			Sys.println("[force] off, the detected model answers again");
		}
		Ui.popView(Ui.SLIDE_IMMEDIATE);
		Ui.popView(Ui.SLIDE_IMMEDIATE);
		Ui.requestUpdate();
	}
}

// "Power off camera?" -> SET_SHUTDOWN. The camera then drops the link; the app keeps scanning.
// A menu, not Ui.Confirmation: on the Mk3i the native confirmation has no visible focus and a
// second START press confirms it. Here "No" is the first, focused item, so START twice = No.
// When opened from another Menu2 (replace = true), switchToView replaces the parent Menu2 so
// PowerOffDelegate only ever issues a single popView (avoids double-popping native Menu2s).
function confirmPowerOff(dev, replace) {
	var menu = new Ui.Menu2({:title => "Power off camera?"});
	menu.addItem(new Ui.MenuItem("No", "keep it on", :no, {}));
	menu.addItem(new Ui.MenuItem("Yes, power off", null, :yes, {}));
	menu.setFocus(0);
	if (replace) {
		Ui.switchToView(menu, new PowerOffDelegate(dev), Ui.SLIDE_IMMEDIATE);
	} else {
		Ui.pushView(menu, new PowerOffDelegate(dev), Ui.SLIDE_UP);
	}
}

class PowerOffDelegate extends Ui.Menu2InputDelegate {
	hidden var dev;
	function initialize(device) { Menu2InputDelegate.initialize(); dev = device; }
	function onSelect(item) {
		Ui.popView(Ui.SLIDE_DOWN);
		if (item.getId() == :yes) {
			dev.sendWakeOled();
			dev.sendCMD(BLEBarrel.cmdShutdownX5);
			Sys.println("[power] shutdown sent ucd2=" + BLEBarrel.ucd2Armed.toString()
				+ " link=" + dev.hasLink().toString());
			buzz(150);
			toast("Camera powering off");
		}
	}
}

// Collect all adjustable settings rows for the current mode followed by
// camera-wide ("set") rows, deliberately excluding :power so Settings never
// auto-advances into camera shutdown (Power off lives explicitly in Mode menu).
function collectSettingsRows() as Lang.Array {
	var fams = [] as Lang.Array;
	var fam = currentModeId;
	var rows = Settings.rows(fam);
	var i = 0;
	while (i < rows.size()) {
		if (rows[i][3] != :power) {
			fams.add([fam, rows[i]]);
		}
		i += 1;
	}
	fam = "set";
	rows = Settings.rows(fam);
	i = 0;
	while (i < rows.size()) {
		if (rows[i][3] != :power) {
			fams.add([fam, rows[i]]);
		}
		i += 1;
	}
	return fams;
}

// Single-screen bidirectional settings wheel (WatchUi.View):
// - Zero heap allocations during draw(), zero extra Timer objects (reuses uiTimer
//   for 600 ms BLE write coalescing while RemoteView is hidden), zero sub-screens.
// - Top bar: active setting tab + neighbor tab hints + tab dots.
// - Center: vertical 3-slot wheel showing previous (above), current (amber pill),
//   and next (below), controlled bidirectionally via UP/DOWN, swipes, or direct taps.
// - START / horizontal swipe / top tap switches tabs; BACK flushes and exits.
const WHEEL_DEBOUNCE_MS = 600;

class SettingsWheelView extends Ui.View {
	var fams as Lang.Array;
	var tabIdx as Lang.Number = 0;
	var dirty as Lang.Boolean = false;
	var lastCx as Lang.Number = 0;
	var lastCy as Lang.Number = 0;
	var lastR as Lang.Number = 0;

	function initialize(famsArr as Lang.Array) {
		View.initialize();
		fams = famsArr;
	}

	function onHide() as Void {
		if (uiTimer != null) {
			uiTimer.stop();
		}
	}

	function currentPair() as Lang.Array or Null {
		if (fams.size() == 0) { return null; }
		if (tabIdx < 0 || tabIdx >= fams.size()) { tabIdx = 0; }
		return fams[tabIdx] as Lang.Array;
	}

	hidden function tabName(idx as Lang.Number) as Lang.String {
		var p = fams[idx] as Lang.Array;
		var row = p[1] as Lang.Array;
		if (row[3] == :power) { return "POWER"; }
		return row[1] as Lang.String;
	}

	function onUpdate(dc as Gfx.Dc) as Void {
		var w = dc.getWidth();
		var h = dc.getHeight();
		var cx = w / 2;
		var cy = h / 2;
		var r = (w < h ? w : h) / 2;
		lastCx = cx;
		lastCy = cy;
		lastR = r;

		if (dc has :setAntiAlias) { dc.setAntiAlias(true); }
		dc.setColor(C_BG, C_BG);
		dc.clear();

		// Subtle outer ring framing the wheel screen
		dc.setPenWidth(3);
		dc.setColor(C_FAINT, Gfx.COLOR_TRANSPARENT);
		dc.drawCircle(cx, cy, r - 6);
		dc.setPenWidth(1);

		var pair = currentPair();
		if (pair == null) {
			dc.setColor(C_DIM, Gfx.COLOR_TRANSPARENT);
			dc.drawText(cx, cy, Gfx.FONT_SMALL, "No settings",
				Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);
			return;
		}

		var fam = pair[0] as Lang.String;
		var row = pair[1] as Lang.Array;
		var nTabs = fams.size();

		// --- Top tab bar: active setting name + neighbor hints + indicator dots ---
		var yTab = cy - (r * 62) / 100;
		var curTabTxt = tabName(tabIdx);
		var tabW = dc.getTextWidthInPixels(curTabTxt, Gfx.FONT_XTINY) + 18;
		var tabH = dc.getFontHeight(Gfx.FONT_XTINY) + 6;
		dc.setColor(C_FOCUS_BG, Gfx.COLOR_TRANSPARENT);
		dc.fillRoundedRectangle(cx - tabW / 2, yTab - tabH / 2, tabW, tabH, tabH / 2);
		dc.setColor(C_AMBER, Gfx.COLOR_TRANSPARENT);
		dc.drawText(cx, yTab, Gfx.FONT_XTINY, curTabTxt,
			Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);

		if (nTabs > 1) {
			var nextT = tabName((tabIdx + 1) % nTabs);
			var prevT = tabName((tabIdx - 1 + nTabs) % nTabs);
			dc.setColor(C_MUTED, Gfx.COLOR_TRANSPARENT);
			var gap = 10;
			var halfChord = (r * 74) / 100;
			var sideAvail = halfChord - tabW / 2 - gap;
			if (sideAvail > 24 && nTabs > 2 && dc.getTextWidthInPixels(prevT, Gfx.FONT_XTINY) <= sideAvail) {
				dc.drawText(cx - tabW / 2 - gap, yTab, Gfx.FONT_XTINY, prevT,
					Gfx.TEXT_JUSTIFY_RIGHT | Gfx.TEXT_JUSTIFY_VCENTER);
			}
			if (sideAvail > 24 && dc.getTextWidthInPixels(nextT, Gfx.FONT_XTINY) <= sideAvail) {
				dc.drawText(cx + tabW / 2 + gap, yTab, Gfx.FONT_XTINY, nextT,
					Gfx.TEXT_JUSTIFY_LEFT | Gfx.TEXT_JUSTIFY_VCENTER);
			}
			// Tab indicator dots directly under the active tab
			var yDots = yTab + tabH / 2 + 8;
			var dotPitch = 12;
			var xStart = cx - ((nTabs - 1) * dotPitch) / 2;
			for (var t = 0; t < nTabs; t++) {
				if (t == tabIdx) {
					dc.setColor(C_AMBER, Gfx.COLOR_TRANSPARENT);
					dc.fillCircle(xStart + t * dotPitch, yDots, 4);
				} else {
					dc.setColor(C_FAINT, Gfx.COLOR_TRANSPARENT);
					dc.fillCircle(xStart + t * dotPitch, yDots, 3);
				}
			}
		}

		// --- Power-off tab: safe red action card (START only switches tabs) ---
		if (row[3] == :power) {
			var pw = (r * 145) / 100;
			var ph = (r * 38) / 100;
			dc.setColor(0x4A1210, Gfx.COLOR_TRANSPARENT);
			dc.fillRoundedRectangle(cx - pw / 2, cy - ph / 2, pw, ph, ph / 2);
			dc.setColor(C_RED, Gfx.COLOR_TRANSPARENT);
			dc.setPenWidth(2);
			dc.drawRoundedRectangle(cx - pw / 2, cy - ph / 2, pw, ph, ph / 2);
			dc.setPenWidth(1);
			dc.setColor(C_TEXT, Gfx.COLOR_TRANSPARENT);
			dc.drawText(cx, cy, Gfx.FONT_SMALL, row[2][0],
				Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);
			dc.setColor(C_MUTED, Gfx.COLOR_TRANSPARENT);
			dc.drawText(cx, cy + (r * 58) / 100, Gfx.FONT_XTINY, "DOWN / TAP to confirm",
				Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);
			return;
		}

		// --- Center vertical 3-item wheel: previous / [ CURRENT ] / next ---
		var prevTxt = Settings.prevLabel(fam, row) as Lang.String;
		var curTxt = Settings.label(fam, row) as Lang.String;
		var nextTxt = Settings.nextLabel(fam, row) as Lang.String;
		var choices = row[2] as Lang.Array;
		var curIdx = Settings.currentIndex(fam, row);

		var yPrev = cy - (r * 24) / 100;
		var yCur = cy + (r * 5) / 100;
		var yNext = cy + (r * 34) / 100;

		// Previous item (above)
		if (prevTxt.length() > 0) {
			dc.setColor(C_MUTED, Gfx.COLOR_TRANSPARENT);
			dc.drawText(cx, yPrev, Gfx.FONT_SMALL, prevTxt,
				Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);
		}

		// Current item (center highlighted pill)
		var curFont = Gfx.FONT_LARGE;
		if (curTxt.length() > 8) {
			curFont = Gfx.FONT_SMALL;
		} else if (curTxt.length() > 5) {
			curFont = Gfx.FONT_MEDIUM;
		}
		var cw = dc.getTextWidthInPixels(curTxt, curFont);
		var ch = dc.getFontHeight(curFont);
		var pillW = cw + 36;
		var maxPillW = (r * 150) / 100;
		if (pillW > maxPillW) { pillW = maxPillW; }
		var pillH = ch + 10;
		dc.setColor(C_FOCUS_BG, Gfx.COLOR_TRANSPARENT);
		dc.fillRoundedRectangle(cx - pillW / 2, yCur - pillH / 2, pillW, pillH, pillH / 2);
		dc.setColor(dirty ? C_AMBER : C_GREEN, Gfx.COLOR_TRANSPARENT);
		dc.setPenWidth(2);
		dc.drawRoundedRectangle(cx - pillW / 2, yCur - pillH / 2, pillW, pillH, pillH / 2);
		dc.setPenWidth(1);
		dc.setColor(C_TEXT, Gfx.COLOR_TRANSPARENT);
		dc.drawText(cx, yCur, curFont, curTxt,
			Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);

		// Next item (below)
		if (nextTxt.length() > 0) {
			dc.setColor(C_MUTED, Gfx.COLOR_TRANSPARENT);
			dc.drawText(cx, yNext, Gfx.FONT_SMALL, nextTxt,
				Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);
		}

		// Subtle UP/DOWN side chevrons beside the left buttons
		dc.setColor(C_DIM, Gfx.COLOR_TRANSPARENT);
		var ax = cx - (r * 78) / 100;
		if (prevTxt.length() > 0) {
			dc.fillPolygon([[ax, yPrev - 6], [ax - 6, yPrev + 4], [ax + 6, yPrev + 4]]);
		}
		if (nextTxt.length() > 0) {
			dc.fillPolygon([[ax, yNext + 6], [ax - 6, yNext - 4], [ax + 6, yNext - 4]]);
		}

		// Bottom status line: index counter + sync / exit cue
		var yFoot = cy + (r * 67) / 100;
		var foot = (curIdx + 1).toString() + "/" + choices.size().toString();
		var drawCheck = false;
		if (dirty) {
			foot = foot + "  •";
		} else if (tabIdx >= nTabs - 1) {
			foot = foot + "  START";
			drawCheck = true;
		} else if (nTabs > 1) {
			foot = foot + "  START ›";
		}
		dc.setColor(dirty ? C_AMBER : C_MUTED, Gfx.COLOR_TRANSPARENT);
		if (drawCheck) {
			// System fonts lack U+2713; draw a crisp two-segment check mark beside "START".
			var fw = dc.getTextWidthInPixels(foot, Gfx.FONT_XTINY);
			var chkGap = 6;
			var chkW = 10;
			var leftX = cx - (fw + chkGap + chkW) / 2;
			dc.drawText(leftX, yFoot, Gfx.FONT_XTINY, foot,
				Gfx.TEXT_JUSTIFY_LEFT | Gfx.TEXT_JUSTIFY_VCENTER);
			var x0 = leftX + fw + chkGap;
			dc.setPenWidth(2);
			dc.drawLine(x0, yFoot + 1, x0 + 3, yFoot + 4);
			dc.drawLine(x0 + 3, yFoot + 4, x0 + chkW, yFoot - 4);
			dc.setPenWidth(1);
		} else {
			dc.drawText(cx, yFoot, Gfx.FONT_XTINY, foot,
				Gfx.TEXT_JUSTIFY_CENTER | Gfx.TEXT_JUSTIFY_VCENTER);
		}
	}
}

class SettingsWheelDelegate extends Ui.BehaviorDelegate {
	hidden var pump;
	hidden var dev;
	hidden var view;
	hidden var fams;

	function initialize(pumpRef, device, viewRef, famsArr) {
		BehaviorDelegate.initialize();
		pump = pumpRef;
		dev = device;
		view = viewRef;
		fams = famsArr;
	}

	// Step the active tab's setting by dir (-1 = previous, +1 = next) with
	// 600 ms BLE write coalescing on the shared uiTimer.
	function stepActive(dir as Lang.Number) as Lang.Boolean {
		var pair = view.currentPair();
		if (pair == null) { return true; }
		var fam = pair[0] as Lang.String;
		var row = pair[1] as Lang.Array;
		if (row[3] == :power) {
			if (dir > 0) { confirmPowerOff(dev, false); }
			return true;
		}
		pump.stepRow(fam, row, dir);
		view.dirty = true;
		buzz(15);
		if (uiTimer != null) {
			uiTimer.stop();
			uiTimer.start(method(:onDebounceFlush), WHEEL_DEBOUNCE_MS, false);
		}
		Ui.requestUpdate();
		return true;
	}

	function flushNow() as Void {
		if (uiTimer != null) {
			uiTimer.stop();
		}
		view.dirty = false;
		pump.flushSetting();
	}

	function onDebounceFlush() as Void {
		view.dirty = false;
		pump.flushSetting();
		Ui.requestUpdate();
	}

	function switchTab(dir as Lang.Number) as Lang.Boolean {
		var n = fams.size();
		if (n <= 1) { return true; }
		flushNow();
		view.tabIdx = (view.tabIdx + dir + n) % n;
		buzz(20);
		Ui.requestUpdate();
		return true;
	}

	// START advances through settings tabs and exits cleanly after the last setting
	// (never auto-entering Power off camera).
	function advanceOrClose() as Lang.Boolean {
		var n = fams.size();
		if (n == 0 || view.tabIdx >= n - 1) {
			flushNow();
			buzz(20);
			Ui.popView(Ui.SLIDE_DOWN);
			return true;
		}
		return switchTab(1);
	}

	// UP button (or swipe down): previous value (-1)
	function onPreviousPage() as Lang.Boolean {
		return stepActive(-1);
	}

	// DOWN button (or swipe up): next value (+1)
	function onNextPage() as Lang.Boolean {
		return stepActive(1);
	}

	// START button: advance to next setting or exit after last; decline screen taps so onTap handles coordinates.
	hidden var selectKeyAt = null;
	function onKeyPressed(evt) as Lang.Boolean {
		if (evt.getKey() == Ui.KEY_ENTER) {
			selectKeyAt = Sys.getTimer();
		}
		return false;
	}

	function onSelect() as Lang.Boolean {
		var isKey = selectKeyAt != null && (Sys.getTimer() - selectKeyAt) < 1500;
		selectKeyAt = null;
		if (!isKey) {
			return false;
		}
		return advanceOrClose();
	}

	// Horizontal swipe switches setting tabs; vertical swipes fall through to onPreviousPage/onNextPage.
	function onSwipe(evt) as Lang.Boolean {
		var dir = evt.getDirection();
		if (dir == Ui.SWIPE_LEFT) { return switchTab(1); }
		if (dir == Ui.SWIPE_RIGHT) { return switchTab(-1); }
		return false;
	}

	// Touch zones: top tab bar switches tab; upper half steps -1; lower half steps +1; center confirms power / flushes.
	function onTap(evt) as Lang.Boolean {
		var xy = evt.getCoordinates();
		var y = xy[1];
		var cy = view.lastCy;
		var r = view.lastR;
		if (r <= 0) { return switchTab(1); }
		if (y < cy - (r * 40) / 100) {
			return switchTab(1);
		}
		var pair = view.currentPair();
		if (pair != null && (pair[1] as Lang.Array)[3] == :power) {
			confirmPowerOff(dev, false);
			return true;
		}
		if (y < cy - (r * 10) / 100) {
			return stepActive(-1);
		}
		if (y > cy + (r * 20) / 100) {
			return stepActive(1);
		}
		flushNow();
		Ui.requestUpdate();
		return true;
	}

	function onBack() as Lang.Boolean {
		flushNow();
		Ui.popView(Ui.SLIDE_DOWN);
		return true;
	}
}
