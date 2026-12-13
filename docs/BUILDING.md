# Building and repository layout

> Part of [lemoGamePad ultimate](../README.md).

## Repository layout

```
pc/
  vpad_server.py            legacy Python reference (not shipped; protocol source of truth)
  linux_pad.py              legacy Python Linux backend reference
  desktop_gui.py            earlier Python/Tk panel (protocol/UI reference only)
  simulate_client.py        fake controller for testing without a phone
  test_protocol.py          golden INPUT bytes and layout snapshots
  test_android_edit_ui.py   adb toggle/persistence test (skips without a device)
  test_multi.py             multi-phone suite: discovery, slots, rumble, reconnect
  test_latency.py           receive path, coalescing, ordering, PONG stats
  test_linux_pad.py         Linux pad + force-feedback test (no phone/game needed)
  test_video.py             screen stream (incl. multi-viewer) + QR smoke test
  test_capture.py           screen-capture backend selection (fake Wayland tools)
  test_web.py               browser pad: HTTP, WebSocket, pairing, slots, rumble
  test_rumble.py            end-to-end rumble check through Windows XInput
  test_frozen.py            same checks against a running .exe
  web_ui.py                 local HTTP + WebSocket server for the browser pad
  web/
    index.html              browser pad markup
    style.css               responsive pad styling
    app.js                  touch/keyboard input, WebSocket client, rumble
    sw.js                   legacy browser asset (no offline shell in plain 2.2.13 build)
    manifest.webmanifest    standalone Home Screen metadata and icon
    favicon.svg             page icon
    icon.png                standalone Home Screen touch icon
rust/
  src/main.rs               CLI entrypoint and shutdown handling
  src/gui/main.rs           native eframe/egui desktop panel entrypoint
  src/server.rs             UDP receiver, slots, swaps, party lock, status
  src/pad/                  native ViGEmBus and uinput backends
  src/video.rs              PC screen stream
  src/tls_stream.rs         legacy TLS adapter source (not used by plain 2.2.13 browser pad)
  src/web.rs                browser pad HTTP + WebSocket server
pc/
  build_rust.sh             copies both Cargo binaries into pc/dist
  build_exe.ps1             builds Rust receiver + Rust panel on Windows
  build_linux.sh            builds Rust receiver + Rust panel on Linux
  linux/
    install-linux.sh        one-shot setup: packages, uinput, venv, firewall, launcher
                            (also attached to the release for the standalone binary)
    install-uinput.sh       compatibility alias for install-linux.sh
    run.sh                  start the native receiver from a source checkout
    70-lemogamepad.rules    udev rule for /dev/uinput permissions
  lemogamepad.desktop     application-menu entry shipped in Linux packages
  allow_firewall.ps1        manual inbound UDP + TCP rules (all profiles)
  clean_pads.ps1            removes ghost virtual controllers (Administrator)
  requirements.txt          PC Python packages for source runs
android/
  build_apk.ps1             builds the APK and copies it to release/
  app/libs/zxing-core-3.5.3.jar   pure-Java QR decoder
  app/src/main/java/com/alamshowkat/lemogamepad/
    MainActivity.kt         lifecycle, transports, QR, PiP, edit mode
    SettingsPanel.kt        themed settings sheet + shared preference keys
    BluetoothHidSupport.kt  adapter state, permissions, discoverable mode
    BluetoothHidGamepad.kt  standard HID gamepad for explicitly picked PC/Android hosts
    GamepadView.kt          themed canvas controller, edit mode, multitouch
    Theme.kt                ten palettes, cross-fade, branding
    Link.kt                 UDP sender, ping/rumble, discovery, transports
    ScreenView.kt           draggable PC-screen PiP client
    ScanActivity.kt         Camera1 + ZXing QR scanner
    LayoutStore.kt          single-layout persistence and saved presets
    LayoutDialogs.kt        themed rename/delete layout dialogs
    LatencyGraph.kt         settings-sheet RTT sparkline
    MotionInput.kt          tilt steering + gyro aim sensor input
    ThemePreview.kt         animated theme picker tile
    Protocol.kt             wire format constants + shared state
  keystore/                 your local signing key (git-ignored, never pushed)
docs/
  REVIEW.md                 what changed in 1.3.6-2.2.13 and why (bug list + notes)
  INSTALL-WINDOWS.md        Windows install and manual setup
  INSTALL-LINUX.md          Linux release binary, source setup, capture notes
  ANDROID.md                app install, transports, pairing, usage, settings
  TROUBLESHOOTING.md        symptom -> fix table
  COMMAND-LINE.md           every server flag
  PROTOCOL.md               architecture and wire protocol
  BUILDING.md               source builds, signing, tests
  RELEASING.md              version bump, tag, release checklist
  LIMITATIONS.md            deliberate non-goals
CHANGELOG.md                what changed in each release
LICENSE                     MIT license
SECURITY.md                 threat model and private vulnerability reporting
CONTRIBUTING.md             build/test workflow, code style, PR rules
THIRD_PARTY_LICENSES.md     licenses of bundled dependencies
.github/                    CI, release workflow, issue/PR templates, dependabot
tools/
  build_release.py          one entrypoint: guard, tests, builds, packages, checksums
  build_release.sh          shell wrapper for build_release.py
  check_versions.py         verifies every user-facing version label
  check_release_tag.py      rejects reused/backwards semver tags
  smoke_test.py             launches the built receiver on random ports
  make_web_cert.sh          legacy certificate helper (not used by plain 2.2.13 browser pad)
  preflight.sh              offline check-only build plus Android debug check
rust-toolchain.toml         stable Rust channel used by local and CI builds
publish.ps1                 commit + push every change to this repository
dist/                       predictable local release tree (git-ignored; use GitHub Releases)
release/                    older local build output (git-ignored)
```

---

## Build from source

### One release command

```bash
./tools/build_release.sh                 # host target + Android (auto)
python3 tools/build_release.py --check-only --offline
python3 tools/build_release.py --target linux --android skip
python3 tools/build_release.py --target windows --android skip   # run on Windows
```

The first form runs the version guard, core tests, both Cargo binaries, the
Android build (signed when a keystore is present, otherwise debug), a binary
smoke test and then assembles:

```
dist/2.2.13/<target>/      the app, scripts, licenses, manifest.json, SHA256SUMS.txt
dist/2.2.13/*.tar.gz|zip   installable Linux/Windows package
dist/2.2.13/SHA256SUMS.txt every file in the release tree
```

Only `lemoGamePad-app` is packaged. `lemoGamePad-server` is still compiled and
smoke-tested, but it is a source-only console tool and is not a release asset.

Local and CI builds use the stable Rust channel from `rust-toolchain.toml`; CI
installs the exact compiler recorded below and runs `cargo fmt --all --check`.
Android pins SDK platform 34 and Build Tools 36.0.0 (the AGP 9.5.1 minimum)
both in `app/build.gradle.kts` and in CI. `--version` on
either binary and the panel's **Settings → About** line print the same semver
and git commit. Nothing is committed, tagged, uploaded or installed by the
build script.

### PC desktop app (Rust; the receiver is inside it)

```powershell
cd pc
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

The script builds both Cargo binaries and copies `dist/lemoGamePad-server.exe`
and `dist/lemoGamePad-app.exe` into `release\`. Only `lemoGamePad-app.exe` is
published; `lemoGamePad-server.exe` is a console-only tool for scripts and
headless machines. The panel does not need a separate receiver file.

On Linux:

```bash
./pc/build_linux.sh
```

It produces `dist/lemoGamePad-server` and `dist/lemoGamePad-app`; releases ship
the app only. The receiver needs the one-time `pc/linux/install-linux.sh` setup at
runtime. The panel needs
X11 client libraries at runtime; `install-linux.sh` installs them and builds both
binaries from a source checkout. Cargo embeds the browser pad assets, so no
`--add-data` step is needed. The old Python files remain in the repository only
as a protocol reference and are not part of the released receiver or panel.

### Android app (needs JDK 17–21 + Android SDK platform 34 / build-tools 34)

```powershell
cd android
powershell -ExecutionPolicy Bypass -File .\build_apk.ps1
```

The script finds a suitable JDK, builds `assembleRelease` and copies the APK into
`release\`. Without a keystore it produces an **unsigned** APK and tells you how
to sign it.

Toolchain used for the published build: Rust 1.100.0, JDK 17, Gradle 9.8.2,
Android Gradle plugin 9.5.1 with built-in Kotlin, Android SDK platform 34 and
Build Tools 36.0.0. Nothing else is required — the app uses the plain Android
framework plus one pure-Java ZXing jar; there is no AndroidX or Play Services
dependency.

### Signing the APK yourself

The official GitHub release key is kept out of git and available only to the
release workflow. For local builds, create your own separate key:

```powershell
cd android
keytool -genkeypair -v -keystore keystore\vpad.jks -alias lemogamepad `
        -keyalg RSA -keysize 2048 -validity 10000
```

Create `android\keystore\keystore.properties` (also git-ignored):

```properties
storePassword=your-store-password
keyAlias=lemogamepad
keyPassword=your-key-password
```

`build_apk.ps1` picks the key up automatically. **Keep both files private and
back them up** — Android refuses to install an update signed with a different key.
For a public release, sign with your own key and keep it on a machine you control.

### Run the tests

```powershell
python pc\test_protocol.py  # golden INPUT bytes and layout snapshots
python pc\test_multi.py     # multi-phone: discovery, slots, rumble routing, reconnect
python pc\test_latency.py   # burst coalescing, ordering, PONG loss stats
python pc\test_video.py     # streamed frames (two viewers), QR PNG
python pc\test_web.py       # browser pad HTTP/WebSocket, pairing, slots, rumble
python pc\test_rumble.py    # virtual pad + rumble through Windows XInput
python pc\test_frozen.py    # same slot/viewer checks against a running .exe
python tools\smoke_test.py --binary rust\target\release\lemoGamePad-server.exe
```

On Linux:

```bash
cd pc
python3 test_protocol.py    # golden INPUT bytes and layout snapshots
python3 test_multi.py       # works with or without /dev/uinput
python3 test_latency.py     # receive path, no driver or display needed
python3 test_linux_pad.py   # real uinput pad, buttons/axes, force feedback
python3 test_video.py       # needs a desktop session for screen capture
python3 test_capture.py     # Wayland/X11 capture backend selection, no desktop needed
python3 test_web.py         # browser pad HTTP/WebSocket, no browser needed
cd ..
python3 tools/smoke_test.py --binary rust/target/release/lemoGamePad-server
```

### Publish a change

```powershell
powershell -ExecutionPolicy Bypass -File .\publish.ps1 -Message "describe the change"
```

The script stages everything, refuses to commit signing material, commits and
pushes to `origin`. Tags and binaries belong on the GitHub Releases page.

---
