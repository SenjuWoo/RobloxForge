"""Named captures of the Studio viewport: `rbforge capture --views views.json --out shots/`.

What it fixes (live 2026-12-02, Studio 0.749, disposable place):
- a minimized or covered Studio returns a near-blank image with no error (mean 26/255, 21 KB against
  340 KB for a real frame), so Studio's own window is brought to the front first and every frame is
  checked for that signature;
- Studio draws nothing while the display is switched off (field 2026-12: black captures, right again once
  the screen was awake), so a blank frame asks Windows for the display's state and names that cause;
- a capture straight after a camera move shows LOD seams, so the camera is placed first and the view
  settles before `screen_capture`;
- a background Studio drops render quality, so quality is forced (the capture-quality probe) and put
  back afterwards whatever happens;
- in Play a game that sets the camera every frame overrides the camera arguments (field report), so
  Play is warned about and a Scriptable camera is named.

Bringing the window forward is one Win32 call on Studio's own top-level window, not input automation.
"""
import base64
import binascii
import hashlib
import json
import os
import re
import struct
import sys
import time

from .errors import ForgeError

VIEW_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,64}\Z")  # \Z: `$` let "a\n" through into a file name
# bytes per pixel below this = a frame of almost one colour (a blank capture measured 0.012; real ones 0.1-0.2)
BLANK_BYTES_PER_PIXEL = 0.03
SHOT_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def load_views(path):
    """[{name, position, look}] from a JSON list, {"views": [...]}, or {name: {position, look}}."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ForgeError("RBF-ARG-001", "cannot read views file %s: %s" % (path, exc))
    if isinstance(data, dict) and "views" in data:
        data = data["views"]
    if isinstance(data, dict):
        data = [dict(v, name=k) if isinstance(v, dict) else {"name": k} for k, v in data.items()]
    if not isinstance(data, list) or not data:
        raise ForgeError("RBF-ARG-002", "views file %s has no views" % path,
                         hint='{"views": [{"name": "spawn", "position": [0, 20, 30], "look": [0, 5, 0]}]}')
    out, seen = [], set()
    for i, v in enumerate(data):
        name = v.get("name") if isinstance(v, dict) else None
        if not isinstance(name, str) or not VIEW_NAME.match(name):
            raise ForgeError("RBF-ARG-002", "view #%d needs a name of letters, digits, '.', '_' or '-' (max 64)"
                             % (i + 1))
        if name in seen:
            raise ForgeError("RBF-ARG-002", "view name %r is used twice" % name)
        seen.add(name)
        pos, look = v.get("position"), v.get("look")
        for label, vec in (("position", pos), ("look", look)):
            if not (isinstance(vec, list) and len(vec) == 3
                    and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vec)):
                raise ForgeError("RBF-ARG-002", "view %r: %s must be [x, y, z]" % (name, label))
        if pos == look:
            raise ForgeError("RBF-ARG-002", "view %r: position and look are the same point" % name)
        out.append({"name": name, "position": [float(x) for x in pos], "look": [float(x) for x in look]})
    return out


def image_size(raw):
    """(width, height) of a JPEG or PNG from its header, or None."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        return struct.unpack(">II", raw[16:24])
    if raw[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(raw):
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", raw[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", raw[i + 5:i + 9])
            return w, h
        i += 2 + length
    return None


def looks_blank(raw):
    """True when a JPEG is so small for its size that it is one flat colour: what a minimized or covered
    Studio returns. PNGs and unknown sizes are not judged."""
    size = image_size(raw)
    if not size or raw[:2] != b"\xff\xd8" or not size[0] or not size[1]:
        return False
    return len(raw) / float(size[0] * size[1]) < BLANK_BYTES_PER_PIXEL


# ------------------------------------------------------------------ display

# GUID_CONSOLE_DISPLAY_STATE (WinNT.h, Windows 8 and later) and its MONITOR_DISPLAY_STATE values
_CONSOLE_DISPLAY_STATE = "6fe69556-704a-47a0-8f24-c28d936fda47"
_DISPLAY_STATES = {0: "off", 1: "on", 2: "dimmed"}
_KEPT = []  # Windows calls back on its own thread: what it was given must outlive the call


def display_state(wait=1.0):
    """"on", "off" or "dimmed" as Windows reports the console display; None when it cannot be asked or does
    not answer. Reads only: it never wakes the screen. Never raises."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        import threading
        import uuid
        from ctypes import wintypes

        class Setting(ctypes.Structure):  # POWERBROADCAST_SETTING with a DWORD as its data
            _fields_ = [("guid", ctypes.c_ubyte * 16), ("length", wintypes.DWORD), ("value", wintypes.DWORD)]

        class Subscription(ctypes.Structure):  # DEVICE_NOTIFY_SUBSCRIBE_PARAMETERS
            _fields_ = [("callback", ctypes.c_void_p), ("context", ctypes.c_void_p)]

        seen, answered = [], threading.Event()

        @ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, ctypes.POINTER(Setting))
        def told(_context, _kind, setting):
            if setting:
                seen.append(setting.contents.value)
            answered.set()
            return 0

        power = ctypes.WinDLL("powrprof")
        power.PowerSettingRegisterNotification.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                                           ctypes.POINTER(ctypes.c_void_p)]
        power.PowerSettingUnregisterNotification.argtypes = [ctypes.c_void_p]
        guid = (ctypes.c_ubyte * 16)(*uuid.UUID(_CONSOLE_DISPLAY_STATE).bytes_le)
        ask = Subscription(ctypes.cast(told, ctypes.c_void_p), None)
        _KEPT.append((told, ask, guid))
        handle = ctypes.c_void_p()
        # 2 = DEVICE_NOTIFY_CALLBACK. The callback gets the current value right after registration.
        if power.PowerSettingRegisterNotification(guid, 2, ctypes.byref(ask), ctypes.byref(handle)):
            return None
        try:
            answered.wait(wait)
        finally:
            power.PowerSettingUnregisterNotification(handle)
        return _DISPLAY_STATES.get(seen[-1]) if seen else None
    except Exception:  # noqa: BLE001 - only names a cause; the blank check has already judged the frame
        return None


def blank_cause():
    """(why a frame came back blank, what to do about it)."""
    if display_state() == "off":
        return ("the display is off, and Studio draws nothing while it sleeps",
                "wake the screen, keep it awake for the whole run")
    return "Studio was covered or minimized", "bring its window to the front"


# ------------------------------------------------------------------ window

def bring_studio_forward(title_hint=None):
    """Restore and front Studio's own top-level window. {"ok": bool, "detail": str}; never raises."""
    if not sys.platform.startswith("win"):
        return {"ok": None, "detail": "not Windows: bring Studio to the front yourself"}
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        candidates = []

        def exe_of(pid):
            h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(520)
                size = wintypes.DWORD(520)
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    return os.path.basename(buf.value).lower()
                return ""
            finally:
                kernel32.CloseHandle(h)

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def visit(hwnd, _):
            if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if exe_of(pid.value) == "robloxstudiobeta.exe":
                    buf = ctypes.create_unicode_buffer(512)
                    user32.GetWindowTextW(hwnd, buf, 512)
                    if "Roblox Studio" in buf.value:
                        candidates.append((hwnd, buf.value))
            return True

        user32.EnumWindows(visit, 0)
        if not candidates:
            return {"ok": False, "detail": "no Roblox Studio window found"}
        if title_hint:
            preferred = [c for c in candidates if title_hint in c[1]]
            candidates = preferred or candidates
        if len(candidates) > 1:
            return {"ok": False, "detail": "%d Studio windows; not choosing one" % len(candidates)}
        hwnd, title = candidates[0]
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.4)
        front = user32.GetForegroundWindow() == hwnd
        return {"ok": front, "detail": "%s: %s" % ("in front" if front else "Windows refused the foreground", title)}
    except Exception as exc:  # noqa: BLE001 - a convenience: the blank check still guards the result
        return {"ok": False, "detail": "could not front Studio: %s" % exc}


# ------------------------------------------------------------------ capture

def _lua_vec(v):
    return "Vector3.new(%r, %r, %r)" % tuple(v)


_SAVE_CAMERA = ("local c = workspace.CurrentCamera\n"
                "workspace:SetAttribute('ForgeSavedCamera', c.CFrame)\n"
                "return tostring(c.CameraType)")
_RESTORE_CAMERA = ("local c = workspace.CurrentCamera\n"
                   "local saved = workspace:GetAttribute('ForgeSavedCamera')\n"
                   "if saved then c.CFrame = saved end\n"
                   "workspace:SetAttribute('ForgeSavedCamera', nil)\n"
                   "return saved and 'camera restored' or 'nothing saved'")


def _decode(blocks):
    for b in blocks:
        if b.get("type") != "image" or not isinstance(b.get("data"), str):
            continue
        mime = str(b.get("mimeType") or "").lower()
        if mime not in SHOT_TYPES:
            continue
        try:
            return base64.b64decode(b["data"], validate=True), mime
        except (ValueError, binascii.Error):
            continue
    return None, None


def capture_views(views, out_dir, studio_id=None, settle=2.5, quality=21, front=True, session_factory=None,
                  forward=bring_studio_forward, sleep=time.sleep):
    """Capture every view to `<out_dir>/<name>.<ext>`. Returns the report; stops the batch at the first
    timeout (a timed-out capture can drop the connection for about 30 s)."""
    from . import live, probes, studio
    os.makedirs(out_dir, exist_ok=True)
    report = {"out": os.path.abspath(out_dir), "views": [], "warnings": [], "settle": settle}
    factory = session_factory or (lambda: live.Session(studio_id, timeout=45))
    with factory() as s:
        state = s.call("get_studio_state", {"studio_id": s.studio_id})
        have = live.available_datamodels(state)
        dm, playing = live.view_datamodel(have), live.is_playing(have)
        report["datamodel"] = dm
        if playing:
            report["warnings"].append(
                "Play is running: a game that sets the camera every frame overrides the camera arguments, "
                "and the placement step moves nothing. Capture in Edit (Stop first), or pin the camera "
                "with the camera-pin probe")
        if front:
            # The session lists a cloud place as "Name (placeId: N)"; the window title has the name alone.
            title = studio._PLACE_SUFFIX.sub("", getattr(s, "studio_name", None) or "")
            report["foreground"] = forward(title or None)
            if report["foreground"].get("ok") is False:
                report["warnings"].append("Studio may not be in front (%s): a covered or minimized viewport "
                                          "captures blank" % report["foreground"]["detail"])
        cam_type = s.luau(_SAVE_CAMERA, dm)
        # From here on the camera is saved on workspace: a failing quality call used to skip the restore,
        # leaving ForgeSavedCamera behind, and `rbforge save` then refused the place.
        try:
            if playing and "Scriptable" in str(cam_type):
                report["warnings"].append("the camera is Scriptable in Play: the game drives it, so camera "
                                          "arguments will be ignored")
            q = None
            if quality:
                q = s.luau(probes.render("capture-quality", {"level": str(int(quality))})["code"], dm)
                report["quality"] = q
            for i, v in enumerate(views):
                entry = {"name": v["name"], "position": v["position"], "look": v["look"]}
                report["views"].append(entry)
                try:
                    if not playing:
                        s.luau("workspace.CurrentCamera.CFrame = CFrame.lookAt(%s, %s)\nreturn 'ok'"
                               % (_lua_vec(v["position"]), _lua_vec(v["look"])), dm)
                    if settle:
                        sleep(settle)
                    blocks, is_error, text = s.call_content("screen_capture", {
                        "studio_id": s.studio_id, "capture_id": "ScreenCapture_%d" % (i + 1),
                        "datamodel_type": dm,
                        "camera_position": v["position"], "look_at_position": v["look"]})
                except ForgeError as exc:
                    entry["error"] = "%s: %s" % (exc.code, exc.message)
                    if exc.code == "RBF-MCP-003":
                        for rest in views[i + 1:]:
                            report["views"].append({"name": rest["name"], "error": "skipped: the previous "
                                                    "capture timed out and the connection may be down ~30 s"})
                        break
                    continue
                raw, mime = _decode(blocks)
                if is_error or raw is None:
                    entry["error"] = "no image: %s" % (text.strip()[:300] or "empty reply")
                    continue
                path = os.path.join(out_dir, "%s.%s" % (v["name"], SHOT_TYPES[mime]))
                with open(path, "wb") as fh:
                    fh.write(raw)
                size = image_size(raw)
                entry.update({"file": os.path.abspath(path), "bytes": len(raw), "mime": mime,
                              "sha256": hashlib.sha256(raw).hexdigest(),
                              "width": size[0] if size else None, "height": size[1] if size else None,
                              # Only JPEG frames are judged; None says "not judged", not "not blank".
                              "blank": looks_blank(raw) if mime == "image/jpeg" else None})
                if entry["blank"]:
                    entry["error"] = ("looks blank (%.3f bytes/pixel): %s; %s and capture again"
                                      % ((len(raw) / float(size[0] * size[1]),) + blank_cause()))
        finally:
            # Put back what was changed, even after a failure: the owner's quality and editor camera.
            for undo in ([probes.render("capture-quality", {"level": "0"})["code"]] if quality else []) + \
                    [_RESTORE_CAMERA]:
                try:
                    s.luau(undo, dm)
                except ForgeError as exc:
                    # `quality` holds the level that was replaced and the command that puts it back.
                    report["warnings"].append("could not restore: %s%s" % (
                        exc.message, "" if undo == _RESTORE_CAMERA else " (see `quality` for the command)"))
    report["captured"] = sum(1 for v in report["views"] if v.get("file") and not v.get("error"))
    report["failed"] = len(report["views"]) - report["captured"]
    report["inspect"] = "a capture is evidence only once someone looked at it: open each file"
    return report
