"""Boot / attach Medium_Phone AVD, install app-debug.apk, launch, capture screenshot & logcat, and shut down."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ADB = Path(r"C:\Users\ASUS\AppData\Local\Android\Sdk\platform-tools\adb.exe")
EMULATOR = Path(r"C:\Users\ASUS\AppData\Local\Android\Sdk\emulator\emulator.exe")
APK = ROOT / "android_app" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
SHOT = ROOT / ".cache" / "ui_audit" / "android_emulator.png"
LOG_OUT = ROOT / ".cache" / "ui_audit" / "android_logcat.txt"


def run_adb(*args: str, timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run([str(ADB), *args], capture_output=True, text=True, timeout=timeout)


def main() -> int:
    if not APK.is_file():
        print(f"Missing APK: {APK}", file=sys.stderr)
        return 1
    if not ADB.is_file() or not EMULATOR.is_file():
        print("Missing adb.exe or emulator.exe", file=sys.stderr)
        return 1

    SHOT.parent.mkdir(parents=True, exist_ok=True)
    run_adb("start-server")
    devs = run_adb("devices").stdout
    emu_proc = None
    launched_by_us = False
    boot_log = ROOT / ".cache" / "ui_audit" / "emulator_boot.log"
    log_fh = None
    if "emulator-" not in devs:
        print("Starting Medium_Phone AVD...")
        log_fh = boot_log.open("w", encoding="utf-8")
        emu_proc = subprocess.Popen(
            [str(EMULATOR), "-avd", "Medium_Phone", "-no-snapshot-save", "-no-boot-anim", "-no-audio"],
            stdout=log_fh,
            stderr=subprocess.STDOUT,
        )
        launched_by_us = True

    try:
        # Poll adb devices + emu_proc health up to 160s
        seen_online = False
        for _ in range(80):
            if emu_proc and emu_proc.poll() is not None:
                print(f"Emulator exited early with code {emu_proc.returncode}", file=sys.stderr)
                if boot_log.is_file():
                    print(boot_log.read_text(encoding="utf-8", errors="replace")[-1200:], file=sys.stderr)
                return 2
            d_out = run_adb("devices").stdout
            if any(line.strip().endswith("\tdevice") for line in d_out.splitlines()):
                seen_online = True
                break
            time.sleep(2)
        if not seen_online:
            print("Emulator did not attach as online device within 160s", file=sys.stderr)
            if boot_log.is_file():
                print(boot_log.read_text(encoding="utf-8", errors="replace")[-1200:], file=sys.stderr)
            return 2

        booted = False
        for _ in range(45):
            r = run_adb("shell", "getprop", "sys.boot_completed")
            if r.stdout.strip() == "1":
                booted = True
                break
            time.sleep(2)
        if not booted:
            print("Emulator attached but sys.boot_completed != 1", file=sys.stderr)
            return 2

        time.sleep(3)
        inst = run_adb("install", "-r", str(APK), timeout=90)
        print("adb install:", inst.returncode, (inst.stdout + inst.stderr).strip())
        if inst.returncode != 0:
            return 3

        run_adb("logcat", "-c")
        launch = run_adb("shell", "monkey", "-p", "com.omnienglish.app", "-c", "android.intent.category.LAUNCHER", "1")
        print("adb launch:", launch.returncode, launch.stdout.strip())
        time.sleep(5)

        cap = subprocess.run([str(ADB), "exec-out", "screencap", "-p"], capture_output=True, timeout=30)
        if cap.returncode == 0 and cap.stdout:
            SHOT.write_bytes(cap.stdout)
            print(f"Captured Android screenshot: {SHOT} ({len(cap.stdout)} bytes)")

        logs = run_adb("logcat", "-d", "-s", "AndroidRuntime:E", "chromium:E")
        LOG_OUT.write_text(logs.stdout, encoding="utf-8", errors="replace")
        has_crash = "FATAL EXCEPTION" in logs.stdout and "com.omnienglish.app" in logs.stdout
        print("Fatal crash in com.omnienglish.app:", has_crash)
        return 4 if has_crash else 0
    finally:
        if launched_by_us:
            run_adb("emu", "kill")
            if emu_proc:
                try:
                    emu_proc.wait(timeout=15)
                except Exception:
                    emu_proc.terminate()
        if log_fh:
            log_fh.close()


if __name__ == "__main__":
    raise SystemExit(main())
