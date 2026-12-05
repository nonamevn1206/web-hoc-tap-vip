"""Verify freshly compiled app-debug.apk against isolated local staging (127.0.0.1:8089) on Medium_Phone AVD."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
APK_PATH = ROOT / "android_app" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
OUT_DIR = ROOT / ".cache" / "ui_audit"
LOCAL_SDK = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\ASUS\AppData\Local")) / "Android" / "Sdk"
ADB = LOCAL_SDK / "platform-tools" / "adb.exe"
EMULATOR = LOCAL_SDK / "emulator" / "emulator.exe"
PORT = 8089
BASE_URL = f"http://127.0.0.1:{PORT}"
local_http = build_opener(ProxyHandler({}))


def adb(*args: str, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(ADB), *args],
        check=check,
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def has_online_emulator() -> str | None:
    res = adb("devices", check=False)
    for line in res.stdout.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] == "device":
            return parts[0]
    return None


def main() -> int:
    if not APK_PATH.is_file():
        raise FileNotFoundError(f"Missing debug APK: {APK_PATH}")
    if not ADB.is_file() or not EMULATOR.is_file():
        raise FileNotFoundError(f"Android SDK adb/emulator not found under {LOCAL_SDK}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "ZOPALISH_V09_STAGE": "1",
        "ZOPALISH_STAGE_EPHEMERAL": "1",
        "MONETIZATION_ENABLED": "false",
        "OMNI_SKIP_PREWARM": "1",
        "TURSO_DATABASE_URL": "",
        "TURSO_AUTH_TOKEN": "",
        "DATABASE_URL": "",
        "GDRIVE_SERVICE_ACCOUNT_JSON": "",
        "GROQ_API_KEY": "",
    })

    server = subprocess.Popen(
        [sys.executable, "-B", "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    emu_proc = None
    booted_here = False
    try:
        # 1. Wait for staging backend
        deadline = time.monotonic() + 25.0
        while time.monotonic() < deadline:
            try:
                if local_http.open(f"{BASE_URL}/health", timeout=2).status == 200:
                    break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Local staging uvicorn on 127.0.0.1:8089 did not become ready")

        # 2. Ensure Medium_Phone AVD is booted
        serial = has_online_emulator()
        if not serial:
            booted_here = True
            emu_proc = subprocess.Popen(
                [str(EMULATOR), "-avd", "Medium_Phone", "-no-audio", "-no-boot-anim", "-gpu", "swiftshader_indirect"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            boot_deadline = time.monotonic() + 150.0
            while time.monotonic() < boot_deadline:
                serial = has_online_emulator()
                if serial:
                    bc = adb("-s", serial, "shell", "getprop", "sys.boot_completed", check=False).stdout.strip()
                    if bc == "1":
                        break
                time.sleep(2.0)
            else:
                raise RuntimeError("Medium_Phone AVD timed out waiting for sys.boot_completed == 1")
            time.sleep(3.0)

        # 3. Reverse local staging port, install APK with runtime permissions pre-granted
        adb("-s", serial, "reverse", f"tcp:{PORT}", f"tcp:{PORT}")
        adb("-s", serial, "install", "-r", "-g", str(APK_PATH))
        for perm in (
            "android.permission.CAMERA",
            "android.permission.RECORD_AUDIO",
            "android.permission.POST_NOTIFICATIONS",
        ):
            adb("-s", serial, "shell", "pm", "grant", "com.omnienglish.app", perm, check=False)

        # 4. Launch app pointing at local staging via debug_server_url intent extra
        adb("-s", serial, "logcat", "-c", check=False)
        adb("-s", serial, "shell", "am", "start", "-W", "-n", "com.omnienglish.app/.MainActivity", "--es", "debug_server_url", BASE_URL)
        time.sleep(11.0)
        home_png = OUT_DIR / "android_v42_home.png"
        home_png.write_bytes(subprocess.run([str(ADB), "-s", serial, "exec-out", "screencap", "-p"], check=True, capture_output=True).stdout)

        # 5. Navigate to #exams route via bottom nav tap + am start fallback & capture Exams screen
        adb("-s", serial, "shell", "am", "start", "-W", "-n", "com.omnienglish.app/.MainActivity", "--es", "debug_server_url", f"{BASE_URL}/#exams")
        time.sleep(7.0)
        exams_png = OUT_DIR / "android_v42_exams.png"
        exams_png.write_bytes(subprocess.run([str(ADB), "-s", serial, "exec-out", "screencap", "-p"], check=True, capture_output=True).stdout)

        # 6. Inspect logcat errors
        logs = adb("-s", serial, "logcat", "-d", "AndroidRuntime:E", "chromium:E", "*:S", check=False).stdout
        fatal = [ln for ln in logs.splitlines() if "FATAL EXCEPTION" in ln or "Uncaught" in ln]
        report = {
            "ok": len(fatal) == 0 and home_png.stat().st_size > 10000 and exams_png.stat().st_size > 10000,
            "serial": serial,
            "apk_path": str(APK_PATH),
            "apk_size_bytes": APK_PATH.stat().st_size,
            "staging_url": BASE_URL,
            "home_screenshot": str(home_png),
            "home_bytes": home_png.stat().st_size,
            "exams_screenshot": str(exams_png),
            "exams_bytes": exams_png.stat().st_size,
            "fatal_log_lines": fatal,
            "physical_mic_hardware": "UNVERIFIED (emulator only)",
        }
        (OUT_DIR / "android_emulator_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ok"] else 1
    finally:
        if booted_here and has_online_emulator():
            adb("emu", "kill", check=False)
        if emu_proc and emu_proc.poll() is None:
            try:
                emu_proc.terminate()
                emu_proc.wait(timeout=10)
            except Exception:
                pass
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
