#!/usr/bin/env python3
"""RingZeroKit local companion server.

Serves the static RingZeroKit site and a small, fixed allowlist of read-only
ADB diagnostic endpoints for an authorized Android device connected over USB.

The server binds only to 127.0.0.1 and never exposes an arbitrary shell endpoint.
"""

from __future__ import annotations

import http.server
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_PORT = 8080
MAX_OUTPUT_CHARS = 64_000
ADB_TIMEOUT_SECONDS = 10

# Fixed, read-only property allowlist for the device summary endpoint.
SUMMARY_PROPERTIES = (
    "ro.product.manufacturer",
    "ro.product.model",
    "ro.product.device",
    "ro.build.version.release",
    "ro.build.version.sdk",
    "ro.build.version.security_patch",
    "ro.build.fingerprint",
    "ro.boot.verifiedbootstate",
    "ro.boot.flash.locked",
    "ro.secure",
    "ro.debuggable",
    "ro.hardware",
)

# Fixed allowlist of read-only ADB argument vectors. No request data is ever
# interpolated into these commands.
ENDPOINTS = {
    "/api/device/kernel": {
        "description": "Kernel and platform identity",
        "commands": {
            "uname": ["shell", "uname", "-a"],
            "kernel_version": ["shell", "cat", "/proc/version"],
        },
    },
    "/api/device/properties": {
        "description": "Full read-only Android system properties",
        "commands": {
            "properties": ["shell", "getprop"],
        },
    },
    "/api/device/packages": {
        "description": "Installed third-party package names",
        "commands": {
            "third_party_packages": ["shell", "pm", "list", "packages", "-3"],
        },
    },
    "/api/device/logcat": {
        "description": "Recent logcat buffer snapshot",
        "commands": {
            "logcat": ["logcat", "-d", "-t", "200"],
        },
    },
}


def find_adb() -> str | None:
    """Locate adb without bundling or downloading binaries."""
    explicit = os.environ.get("ADB_PATH", "").strip()
    if explicit:
        candidate = Path(explicit).expanduser()
        if candidate.is_file():
            return str(candidate)

    on_path = shutil.which("adb")
    if on_path:
        return on_path

    exe = "adb.exe" if os.name == "nt" else "adb"
    for env_name in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        root = os.environ.get(env_name, "").strip()
        if root:
            candidate = Path(root) / "platform-tools" / exe
            if candidate.is_file():
                return str(candidate)

    local = BASE_DIR / "tools" / "platform-tools" / exe
    if local.is_file():
        return str(local)

    return None


def run_adb(adb_path: str | None, args: list[str]) -> tuple[bool, str]:
    """Run one fixed read-only adb command. Returns (ok, text)."""
    if not adb_path:
        return False, (
            "adb was not found. Install Android SDK Platform Tools and add adb to PATH, "
            "or set the ADB_PATH environment variable to the adb executable."
        )

    try:
        result = subprocess.run(
            [adb_path, *args],
            capture_output=True,
            text=True,
            timeout=ADB_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, "ADB command timed out. The device may be busy or unreachable."
    except (FileNotFoundError, PermissionError, OSError) as exc:
        return False, f"Could not run adb: {exc}"

    stdout = (result.stdout or "").strip()
    stderr = (result.stderr or "").strip()
    if result.returncode != 0:
        message = stderr or stdout or f"adb exited with status {result.returncode}"
        return False, message

    output = stdout or "(empty response)"
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:MAX_OUTPUT_CHARS] + "\n[output truncated by RingZeroKit]"
    return True, output


def connected_devices(adb_path: str | None) -> tuple[bool, list[str], str | None]:
    ok, output = run_adb(adb_path, ["devices", "-l"])
    if not ok:
        return False, [], output

    devices = []
    authorized = False
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices attached"):
            continue
        if line.startswith("* daemon"):
            continue
        devices.append(line)
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            authorized = True

    return authorized, devices, None


class RingZeroHandler(http.server.SimpleHTTPRequestHandler):
    server_version = "RingZeroKit/1.0"
    sys_version = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        path = urlparse(self.path).path

        if path.startswith("/api/"):
            self.handle_api(path)
            return

        super().do_GET()

    def handle_api(self, path: str) -> None:
        adb_path = find_adb()

        if path == "/api/status":
            if not adb_path:
                self.send_json({
                    "status": "ok",
                    "adb_available": False,
                    "device_connected": False,
                    "device_count": 0,
                    "hint": "Install Android SDK Platform Tools and add adb to PATH, or set ADB_PATH.",
                })
                return

            ok, devices, error = connected_devices(adb_path)
            self.send_json({
                "status": "ok",
                "adb_available": True,
                "device_connected": ok,
                "device_count": len(devices),
                "devices": devices[:8],
                **({"error": error} if error else {}),
            })
            return

        if path == "/api/device/summary":
            if not adb_path:
                self.send_json({"error": "adb was not found on PATH. Set ADB_PATH or install Android SDK Platform Tools."}, 503)
                return

            ok, devices, error = connected_devices(adb_path)
            if error:
                self.send_json({"error": error}, 503)
                return
            if not ok:
                self.send_json({"error": "No authorized device connected. Connect an authorized device and accept the USB debugging prompt."}, 503)
                return

            values = {}
            for prop in SUMMARY_PROPERTIES:
                prop_ok, value = run_adb(adb_path, ["shell", "getprop", prop])
                values[prop] = value if prop_ok else f"[error] {value}"

            selinux_ok, selinux = run_adb(adb_path, ["shell", "getenforce"])
            self.send_json({
                "device": values,
                "selinux": selinux if selinux_ok else f"[error] {selinux}",
                "devices": devices[:8],
                "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            })
            return

        spec = ENDPOINTS.get(path)
        if spec is not None:
            if not adb_path:
                self.send_json({"error": "adb was not found on PATH. Set ADB_PATH or install Android SDK Platform Tools."}, 503)
                return

            ok, devices, error = connected_devices(adb_path)
            if error:
                self.send_json({"error": error}, 503)
                return
            if not ok:
                self.send_json({"error": "No authorized device connected. Connect an authorized device and accept the USB debugging prompt."}, 503)
                return

            results = {}
            for key, args in spec["commands"].items():
                cmd_ok, output = run_adb(adb_path, args)
                results[key] = output if cmd_ok else f"[error] {output}"

            self.send_json({
                "description": spec["description"],
                "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                **results,
            })
            return

        self.send_json({"error": "Unknown API endpoint."}, 404)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[RingZeroKit] %s - %s\n" % (self.address_string(), fmt % args))


def parse_port(argv: list[str]) -> int:
    if len(argv) > 2:
        raise SystemExit("Usage: python serve.py [port]")
    if len(argv) == 2:
        try:
            port = int(argv[1])
        except ValueError:
            raise SystemExit("Port must be an integer between 1 and 65535.")
        if not 1 <= port <= 65535:
            raise SystemExit("Port must be an integer between 1 and 65535.")
        return port
    return DEFAULT_PORT


def main() -> None:
    port = parse_port(sys.argv)
    adb_path = find_adb()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), RingZeroHandler)

    print()
    print("RingZeroKit local companion")
    print(f"  URL:   http://127.0.0.1:{port}/")
    print("  Bind:  127.0.0.1 only (loopback, not reachable from your network)")
    print(f"  ADB:   {adb_path if adb_path else 'not found (static reference still works)'}")
    print("  Scope: read-only diagnostic endpoints for devices you own or are authorized to test")
    print("  Stop:  Ctrl+C")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping RingZeroKit.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
