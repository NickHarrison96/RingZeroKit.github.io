# RingZeroKit

**Free Android security research toolkit — read-only, educational, and built for authorized testing.**

RingZeroKit is a small, dependency-free web toolkit for documenting Android device state during lawful security research, QA, repair, and learning. The public site is a static page; an optional local Python companion adds read-only ADB diagnostics for a device you own or have written permission to test.

Live site: <https://nickharrison96.github.io/RingZeroKit.github.io/> (a "Hardware Lab" module of the Nick Harrison site).

## Legal and authorized use

Use RingZeroKit **only** on devices you own or have explicit, documented permission to test. It is intended for education, defensive research, device inventory, and repair diagnostics.

It does **not** circumvent authentication, locks, or account protections, and it must not be used to access devices or data without authorization. You are responsible for complying with applicable laws, contracts, and terms of service.

## What is included

- **Read-only diagnostics panel** — queries device identity, build fingerprint, security patch level, verified-boot state, kernel/platform info, system properties, third-party packages, and a recent logcat snapshot through the local companion.
- **ADB command reference** — a practical read-only cheat sheet for identifying a device, capturing evidence, preparing an owned test device, and recording file hashes.
- **Standard settings shortcuts** - ordinary Android settings intents that open public settings screens (no authentication circumvention or security changes).
- **Offline SHA-256 evidence hasher** — computes a SHA-256 digest of a local file in the browser with the Web Crypto API. Files are never uploaded.
- **Authorization and responsible-disclosure checklist** — scope, minimization, documentation, reporting, and restoration reminders.
- **No analytics, no tracking, no external scripts, no bundled binaries.**

## Quick start

### Static site mode

The site works as plain static files:

```sh
python -m http.server 8080
# open http://127.0.0.1:8080/
```

On static hosting (such as GitHub Pages), the ADB reference, settings shortcuts, evidence hasher, and checklist work normally. The diagnostics panel explains that the local companion is required.

### Local companion (read-only diagnostics)

Requirements:

- Python 3.9 or newer (standard library only)
- [Android SDK Platform Tools](https://developer.android.com/tools/releases/platform-tools) with `adb` on your `PATH`, or set `ADB_PATH` to the `adb` executable
- An Android device you own or are authorized to test, with USB debugging enabled

Start the companion from this folder:

```sh
python serve.py
# open http://127.0.0.1:8080/
```

On Windows you can also run `start.bat`.

The companion:

- binds only to `127.0.0.1` (loopback) and is not reachable from your network;
- runs only fixed, read-only ADB argument vectors from an allowlist;
- never exposes an arbitrary shell command endpoint;
- applies conservative browser security headers and sends no permissive CORS headers.

## API endpoints

The local companion exposes these read-only endpoints for the page:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/status` | Companion status, whether `adb` is available, and connected-device count |
| `GET` | `/api/device/summary` | Fixed allowlist of build, boot-state, security, and hardware properties plus SELinux mode |
| `GET` | `/api/device/kernel` | `uname -a` and `/proc/version` |
| `GET` | `/api/device/properties` | Full `getprop` output (truncated at 64 KB) |
| `GET` | `/api/device/packages` | Third-party package names (`pm list packages -3`) |
| `GET` | `/api/device/logcat` | Recent logcat snapshot (`logcat -d -t 200`) |

Logcat, bug reports, and property dumps can contain personal or sensitive data. Treat captures as sensitive evidence and redact identifiers before sharing.

## Project structure

```text
index.html    Static single-page toolkit
styles.css    Site styling (no external fonts or assets)
app.js        Diagnostics client, copy buttons, and offline SHA-256 hasher
serve.py      Optional loopback-only local companion server
start.bat     Windows launcher for serve.py
LICENSE       MIT License
.nojekyll     Disables Jekyll processing on GitHub Pages
```

## Security notes

- Never publish real device serial numbers, account identifiers, location data, or unredacted logcat/bug reports.
- Hashing a file does not prove who created it; pair hashes with timestamps, device build info, and documented commands in your lab notes.
- Only enable USB debugging on devices you control or are authorized to test, and revoke the RSA authorization when finished.
- Read-only does not mean risk-free: some diagnostic commands can still reveal sensitive data. Handle outputs responsibly.

## Contributing

Contributions are welcome if they keep the project lawful, educational, and defensive. Do not submit tools or instructions for circumventing authentication, locks, or account protections, malware, credential collection, or redistribution of modified third-party apps.

## License

MIT License. See [LICENSE](LICENSE).
