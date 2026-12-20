# lemoGamePad ultimate™

**Turn an Android phone into a gamepad for Windows or Linux PCs, or Android phone games.**

Wi-Fi-to-PC · Bluetooth HID gamepad (PC + Android) · USB · PC screen preview · **browser pad**

by **Alam Showkat** ([@Alamshowkatdar](https://github.com/Alamshowkatdar) · [portfolio](https://alam-showkat.vercel.app/))

[![Latest release](https://img.shields.io/github/v/release/Alamshowkatdar/lemoGamePad-ultimate?label=release)](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Android build](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/actions/workflows/android-build.yml/badge.svg)](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/actions/workflows/android-build.yml)
[![PC tests](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/actions/workflows/pc-tests.yml/badge.svg)](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/actions/workflows/pc-tests.yml)

[**Website & downloads →**](https://alamshowkatdar.github.io/lemoGamePad-ultimate/) · [Download the latest release →](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/releases/latest) · [Report an issue](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/issues)

**App source version:** 2.2.14. Download the signed APK and the Windows/Linux desktop app from the [latest release](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/releases/latest) — use the **2.2.14** APK and desktop app together for matching version labels. The release workflow also publishes a `SHA256SUMS.txt` so you can verify your download.

---

## What it is

`lemoGamePad ultimate` is two downloads:

| Piece | Runs on | What it does |
| --- | --- | --- |
| **lemoGamePad ultimate** (APK) | Android 7.0+ | Draws the pad, sends your inputs, shows the PC screen in a small window, and notifies you when a newer release is published. |
| **lemoGamePad-app.exe** / **`lemoGamePad-app`** | Windows 10 / 11, Linux | Desktop control panel with the receiver built in. It creates a **real virtual gamepad** — Xbox 360 (or DualShock 4 with `--pad ds4`) through ViGEmBus on Windows, or evdev/uinput on Linux — and shows live players, pairing QR codes, settings and the log. |

Windows sees genuine controllers with analog sticks and pressure-sensitive
triggers. No root, no dongle, no proprietary receiver, and **no Python install on
the PC** — the desktop app and its receiver are one native Rust program. On
Linux the receiver needs no root either, only access to `/dev/uinput`.

```
┌─────────────────┐        Wi-Fi / USB          ┌────────────────────────┐   ┌──────────────┐
│  Android phone  │ ──────────────────────────▶ │  lemoGamePad-app       │──▶│ virtual pads │
│  gamepad + PiP  │ ◀────────────────────────── │  (receiver inside)     │   │  1-8 pads    │
└─────────────────┘      PC screen JPEG stream   └────────────────────────┘   └──────────────┘
         ▲                                                            ▲
         └──────────────── up to 8 phones ────────────────────────────┘

Bluetooth is a separate, server-less path: pair once, then pick the bonded host
with **SELECT HOST** in the app. The phone advertises a standard HID gamepad and
the host reads it directly; the app never connects automatically on launch.
```

> **lemoGamePad ultimate™** — trademark of **Alam showkat**.
> App package: `com.alamshowkat.lemogamepad`.

## Get started

1. Download the signed APK and the desktop app from the [latest release](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/releases/latest).
2. Start `lemoGamePad-app` on Windows/Linux. The panel contains the receiver, so it shows the pairing QR automatically; there is no separate server download.
3. Open the phone app in landscape, tap **Connect**, and it becomes controller **P1**. Add more phones for up to eight pads.

Prefer no install? In the app's **Pairing / QR** tab choose **Browser**, or open the **Web pad** URL the app prints on a phone, iPhone or laptop on the same Wi-Fi. This is a plain HTTP/WebSocket local page on port `9878`; the Service Worker/offline Home Screen launch requires HTTPS and is therefore not available in this build. iPhone can still add the pad to the Home Screen and use that link while the PC is on.

Full guides: [Android phone as a gamepad](https://alamshowkatdar.github.io/lemoGamePad-ultimate/ANDROID.html) · [Windows app](https://alamshowkatdar.github.io/lemoGamePad-ultimate/INSTALL-WINDOWS.html) · [Linux app](https://alamshowkatdar.github.io/lemoGamePad-ultimate/INSTALL-LINUX.html) · [Browser pad](https://alamshowkatdar.github.io/lemoGamePad-ultimate/WEB.html) · [Troubleshooting](https://alamshowkatdar.github.io/lemoGamePad-ultimate/TROUBLESHOOTING.html) · [Command-line options](https://alamshowkatdar.github.io/lemoGamePad-ultimate/COMMAND-LINE.html)

### Desktop control panel

`lemoGamePad-app` is a thin control panel around the native Rust receiver.
It starts the receiver on launch, has a dark/light theme toggle and left-side navigation, and
has four panels. The panel checks GitHub for a newer release on launch and shows
a dismissible banner with a **View release** link when one is available; nothing
is downloaded automatically. Use **Check update** in the title bar to recheck.

- **Status** — server state, connected players, seat/device, packet rate, loss,
  battery, host, party lock, active ports and setup problems.
- **Pairing / QR** — app and browser pairing codes for every LAN address, plus
  **Copy link**, **Save QR** and **Open browser pad**.
- **Settings** — ports, pad type, player count, rumble, screen stream and
  browser key. **Apply & Restart** is needed for changes. **Install dependencies**
  opens a confirmation, then a system admin prompt (`pkexec` on Linux, UAC on
  Windows); it never runs by itself. On Windows it elevates one helper that adds
  the firewall rules and installs the bundled, signed ViGEmBus driver offline.
  The ViGEm client is compiled into the binaries, so no separate
  `ViGEmClient.dll` is needed.
- **Log** — the same messages the console receiver prints.

It still uses the existing protocol — no packet layout or pairing format
changed. From a source checkout, run `pc/gui.sh` after
`pc/linux/install-linux.sh`; add `--manual-start` to open the panel without
starting the receiver. `pc/desktop_gui.py` is the earlier Python/Tk reference and
is not part of the shipped binaries.

### New in 2.2.14

- **Zero-tap Wi‑Fi/USB joining.** Optional **Auto-connect to any receiver**
  keeps searching while the app is open and joins the first PC that answers,
  including a new PC or changed IP. **DISCONNECT** pauses it until you connect,
  scan or switch it again.
- **Visible feedback.** The pad shows `SEARCHING FOR RECEIVER` and a toast names
  the receiver found. Only use this on a trusted LAN: discovery replies are not
  authenticated.
- **Honest Windows setup message.** Dependency setup now reports the bundled,
  offline ViGEmBus/firewall install instead of pointing to a web page.
- **No protocol change.** The plain HTTP/WS pad, Wi‑Fi setup QR, 29-byte packet
  and manual slot selection are unchanged.

### New in 2.2.13

- **One download per platform.** Releases publish the desktop app and the
  Android APK only. The console receiver is no longer attached or bundled, so
  there is no second PC file to choose.
- **Dependency setup is offline.** `lemoGamePad-app` embeds the receiver, the
  firewall helper and the signed ViGEmBus 1.22.0 installer. **Install
  dependencies** needs one UAC/admin approval and no internet.
- **Clearer docs.** Windows lists one EXE, Linux one app plus the installer, and
  Android one APK. The headless receiver is documented as a source build.
- **No runtime change.** The plain HTTP/WS pad, Wi‑Fi setup QR, 29-byte packet
  and manual slot selection are unchanged from 2.2.12.

### New in 2.2.12

- **Fixed the Windows release job.** PowerShell now expands the pinned Rust
  toolchain and release tag correctly, so the Windows package builds and uploads
  with the Linux and Android assets.
- **Complete release checksums.** The aggregate `SHA256SUMS.txt` is published
  after all three platform jobs succeed.
- **No app behaviour change.** The plain HTTP/WS pad, Wi‑Fi setup QR, 29-byte
  packet and manual slot selection are unchanged from 2.2.11.

### New in 2.2.11

- **Secondary join QR codes are gone.** Each LAN address now has one app QR and
  one browser QR; additional players pick AUTO or P1–P8. Party lock, the Wi‑Fi
  setup QR and the 29-byte input packet are unchanged.
- **Plain build stays plain.** Stable `~/lemoGamePad-web.key`, the DHCP-change
  **COPY NEW LINK** notice, one HTTP/WebSocket pad on `9878`, and no mDNS,
  TLS, `.local` or second port.
- **Build and release hardening.** One shared build entrypoint, predictable
  `dist/<version>/` output, pinned Rust and Android SDK 34 / Build Tools
  36.0.0, tag validation separated from publishing, and `--version` plus
  **Settings → About** build identity.
- **Regression guards.** Local and CI checks reject secondary join QR codes
  and forced slot joining, smoke tests the embedded pad for the `net` card,
  and a Rust unit test pins the IP-change notice JSON.

### New in 2.2.10

- **Android update notes come from GitHub.** The updater and the post-update
  **What's New** card now show a short summary of the published release body, so
  a new release automatically updates the notes without another app code change.
  If GitHub is unreachable, both cards stay quiet and the app keeps working.
- **Nothing installs automatically.** The update card still only offers
  **Download** / **Later** and opens the release page for the signed APK.
- **Browser links are LAN-IP only again.** The mDNS `.local` responder and its
  `--web-mdns-name` / `--no-mdns` flags are removed; console, GUI and QR pad URLs
  all use the selected LAN IP.

### New in 2.2.9

- **Plain browser pad restored.** 2.2.9 returns to the 2.2.7 browser-pad model:
  one plain HTTP/WebSocket pad on port `9878`, with no HTTPS/TLS flags, no
  second Android pad port and no certificate trust steps.
- **Browser Control Centre parity kept.** The browser pad still matches the
  Android Control Centre: compact six-tab header, per-card help, Battery saver,
  Connection Doctor and the same ten themes with preview before applying.
  Browser-only layout sharing and screen preview stay.
- **Wi-Fi setup QR kept.** The Pairing tab and console can show a QR for the
  PC's current Wi-Fi, so the phone joins the right network before the pad QR.
  The two-scan flow is intentional, and the code contains the Wi-Fi password;
  treat saved copies as sensitive.
- **No offline Service Worker in this plain build.** Because the pad is served
  over plain HTTP, the Service Worker/offline Home Screen launch is not
  available. iPhone can still add the pad to the Home Screen and use that link
  while the PC is on.

### New in 2.2.7

- **Pairing QR codes refresh correctly.** Stopping or restarting the receiver
  now redraws every QR from the live server state instead of reusing the last
  cached image. A restart generates a new browser key, so the old code could no
  longer open a working link.
- **Browser pad explains an expired link.** An open tab whose key belongs to a
  previous server now shows **LINK EXPIRED — RESCAN QR** instead of staying on
  **CONNECTING…** forever. Scan the current browser QR from the Pairing tab.

### New in 2.2.6

- **Windows ViGEm failure fixed.** The receiver no longer looks for
  `ViGEmClient.dll` at runtime; the ViGEm client is compiled into both Windows
  binaries. The old `ViGEmClient.dll not available (loadlibraryExw failed)` error
  cannot occur in a rebuilt binary. Only the ViGEmBus driver is still needed.
- **Windows ViGEm success codes corrected.** ViGEm returns `0x20000000` for
  success, not `0`; previous builds reported successful calls as driver errors.
  Failures now show readable ViGEm error text.

### New in 2.2.5

- **Android checks for updates on app start.** The GitHub release check now
  runs once every time the app process starts, even when onboarding cards are
  queued. A newer release shows **UPDATE AVAILABLE** with **DOWNLOAD** /
  **LATER** as soon as the screen is clear; nothing downloads or installs by
  itself.
- **Rotation-safe editor regression check.** The Android UI test now uses the
  rotated window size and navigates by UI text, so it works on phones held in
  landscape.

### New in 2.2.4

- **Button shapes in the Android layout editor.** Select a button and choose
  **ROUND**, **RECT**, **CIRCLE**, **SQUARE**, **HEX** or **DIAMOND** from the new
  **SHAPE** row. Shapes apply to the shoulder buttons, SELECT/START and stick
  clicks; they survive saved layouts, game profiles and Android-to-Android QR
  sharing (the browser pad ignores the shape field).
- **Duplicable, assignable buttons on Android.** **ADD** creates a plain button,
  **DUP** copies an existing button's look and size, and **FUNC** assigns one or
  two functions to any added button. Up to eight extra buttons persist in
  layouts, profiles and QR codes.

### New in 2.2.1

- **Windows builds are fixed.** Two Windows-only Rust compile errors in the
  ViGEm backend are corrected, and CI now compiles both binaries on Windows on
  every push so the same mistake cannot reach a release again.

### New in 2.2

- **The desktop panel is easier to use.** Reliable drawn tab icons, a medium
  default window and scrolling keep every control reachable after resizing.
- **Linux sticks, triggers and D-pad work again.** A missing `EV_ABS` event type
  is now enabled; rumble setup was fixed at the same time.
- **One-click, confirmed dependency setup.** The panel can ask for `pkexec` on
  Linux or UAC on Windows. Windows opens the ViGEmBus page and elevates the
  firewall helper; nothing downloads or installs automatically.

### New in 2.1.5

- **The browser pad now shows the current version.** Its footer and in-app
  version label match the app/server release instead of stopping at 1.7.0.

### New in 2.1.4

- **P1 is the party host.** The first controller takes P1, P1 can swap with
  anyone, and `LOCK PARTY` follows whichever player ends up on P1.

### New in 2.1.3

- **PS4/DS4 pads move the sticks the right way.** On Windows, pads presented as
  a DualShock 4 (P5-P8, or `--pad ds4`) now invert the stick's vertical axis in
  the DS4 report, so games with automatic PS4 controller mapping read up as up.

### New in 2.1.2

- **No more intermittent stretching in the iPhone Home Screen web app.** iOS
  sometimes applies the final viewport and safe-area size after the pad has
  drawn itself once. The pad now watches its canvas size and re-measures on
  launch, wake and rotation, so the drawing always matches the screen.

### New in 2.1.1

- **Browser pad fits phone screens again.** A safe-area sizing bug made the
  canvas feed its own bitmap size back into the resize loop, zooming the pad up
  on Android and iOS until the controls were off-screen. The canvas now scales
  to the viewport minus the notch/home-indicator insets.

### New in 2.1.0

- **Control Centre and setup polish.** Android uses a compact tabs-only sheet
  with a dense mode; the browser keeps a pinned command dock and a jump rail.
  First-run setup, a live Connection Doctor and an offline Help centre make the
  common paths easier to find.
- **Game-accurate rumble.** The phone sustains one smooth vibration whose level
  follows both game motors, stops the moment the game stops, and survives a lost
  packet. The browser pad behaves the same way. A separate **Vibration from
  games** switch silences game force feedback without losing button clicks.
- **Party lock.** P1 is the host seat and can freeze seat changes from the
  LINK / CONNECTION card. P1 can swap with any other player and the host role
  follows it. Other players keep playing, a player in AUTO can still take a free
  pad, and the lock releases if the host leaves.
- **Layout QR sharing.** **SHARE QR** / **SCAN QR** in Android's LAYOUTS card
  exchange a named pad arrangement with another phone. The browser offers
  **SHARE CODE** / **IMPORT CODE** using the same text payload, and can also open
  a `#layout=` link. Nothing is uploaded; the code is just the layout data.

### New in 2.0.3

- **Real blue icon on the launcher.** Some launchers tint adaptive icons to a
  monochrome silhouette; the app now uses its density PNG icons directly so the
  cobalt glass logo is what you see.

### New in 2.0.2

- **Fixed launcher icon.** Density PNG mipmaps and round icons ensure the app
  icon shows on launchers that cannot render vector icons.
- **Blue-glass logo.** The app icon and downloads site now use the cobalt glass
  emblem.

### New in 2.0.1

- **Gold gamepad logo.** The app launcher and the downloads site share a new
  emblem that mirrors the in-app landscape gamepad layout.
- **Plain first launch.** Tilt steering and gyro aim start `OFF`; enable only
  the motion input you need.

### New in 2.0.0

- **One Gamepad layout.** The separate **Racing** and **FPS** modes and their
  layouts are removed. The standard pad keeps sticks, d-pad, shoulders,
  triggers, face buttons and Start/Select/Home.
- **Aim touchpad.** When enabled it replaces the right stick and its click. The
  default **BGMI-style swipe** turns the camera with each sweep; the switchable
  **Mouse aim** mode turns finger speed into relative game-mouse aim that stops
  when your finger stops. Neither mode sends desktop mouse events — both drive
  the same right-stick axes, and gyro aim can add at the same time.
- **Per-axis gyro revert.** Revert left/right aim and revert up/down aim can be
  switched independently, so only the direction that feels wrong needs flipping.
- **One motion card, independent switches.** Tilt steering feeds left X and gyro
  rotation feeds right-stick aim; both live in the same **MOTION & AIM** card and
  can run together. You choose which to enable for the game you are playing —
  there is no foreground-game detection. Tilt only overrides left X while it is
  off centre, so the left stick still works when the phone is level.
- **One set of named layouts.** Layout presets are no longer split per mode;
  swapping the swipe pad on or off preserves the previous control placement.
- **Manual game profiles.** Save a full control setup under a name and tap to
  switch. There is still no foreground-game detection — you choose when to swap.
- **Aim calibration.** A ten-target reticle drill exercises touch and gyro aim
  with a persistent free reticle and tap-to-fire, then suggests sensitivity or
  revert changes.
- **Adaptive stream quality.** Optionally lower or raise video sharpness from
  measured FPS and link health. All profiles still target 60 fps; manual taps
  pause the automatic controller.

### What was new in 1.7.0

> **Historical release notes.** Mode switching, per-mode layouts and automatic
> Bluetooth pairing described below were superseded by the 2.0.0 changes above.
> See [`CHANGELOG.md`](CHANGELOG.md) for the current behaviour.

- **Three controller experiences in one app.** Switch between **Gamepad**,
  **Racing** and **FPS** from the CONTROL CENTRE. Each mode has its own layout,
  hints and motion settings.
- **Racing** adds gyro/tilt steering with calibration, sensitivity, dead zone and
  smoothing, plus analog gas/brake pedals, nitro, handbrake, gears, camera and
  reset. Steering drives the left stick, pedals drive analog L2/R2.
- **FPS** adds a customisable right-hand camera touchpad with swipe aim, optional
  gyro aim, and dedicated fire, aim, reload, jump, crouch, sprint and swap
  controls. Camera/gyro aim drives the right stick.
- **Gamepad** gets Xbox ABXY or PlayStation symbols, sticks, d-pad, shoulders,
  triggers and Start/Select/Home, with a one-tap Xbox/PlayStation face switch.
- **Face buttons keep their iconic colours in every theme** — Xbox A green,
  B red, X blue, Y yellow; PlayStation Cross blue, Circle red, Square pink,
  Triangle green.
- **Ten themes with preview-before-apply** — Midnight Black, Cyberpunk, Arctic,
  AMOLED, Racing Red, Xbox, PlayStation, Minimal, Retro Arcade and Stealth.
  Each has its own border weight, glow/shadow, letter spacing and backdrop.
- **Customization Studio** — drag, pinch-resize or hide any control, save named
  layouts per mode, duplicate/reset, and import or export layouts as text.
- **60 fps screen preview, smoothness first** — all quality levels share a
  60 fps cadence; LOW/BALANCED/HIGH only change sharpness (300/480/600 px).
  Capture uses BOX downscaling and fixed-cadence pacing, and the phone reuses
  decoded bitmaps. The FPS badge shows the received rate. On Wayland, where
  capture shells out to `grim`, the realized rate is limited by the screenshot
  tool.
- **All output protocols are unchanged** — UDP on 9876, video TCP on 9877 and
  the 9-byte Bluetooth HID report all keep the same wire format.

### What's new in 1.6.13

> **Superseded by the current explicit-host behaviour:** the app no longer
> registers or reconnects to a Bluetooth host on launch. Pair once, then use
> **SELECT HOST** in **BLUETOOTH GAMEPAD**.

- **Bluetooth is now a real, automatic HID gamepad.** The old Bluetooth PAN
  transport — tethering, `bnep`, "Join a Personal Area Network" — is gone. The
  phone advertises **Lemo GamePad** as a standard HID controller for a PC or
  Android host, registers itself on launch, and reconnects to a bonded host by
  itself. Pairing is the only manual step.
- **New HID report layout** built from scratch: 16 buttons, an 8-way hat switch
  so DirectInput games get a real d-pad, four signed stick axes and analog
  L2/R2. Reports are released (neutral) when the app is backgrounded.
- **Wi-Fi and USB are untouched** — same server, same protocol, same eight
  players. Only the Bluetooth transport chip, PAN discovery and the tethering
  card were removed.

<details>
<summary>1.6.12</summary>

- **The browser pad recovers from a network change** — the printed Web pad URL,
  the console QR and the saved `lemoGamePad-web-qr-<ip>.png` files used to be
  produced once, at startup. When the PC joined another Wi-Fi network, the old
  address kept being advertised and the link failed on every device, PC
  included, while the server itself was still fine. The server now notices the
  new addresses within about ten seconds, prints the current `Web pad` URL and
  rewrites the QR images.
- Wire-compatible with 1.3 and later apps and servers.

</details>

<details>
<summary>1.6.11</summary>

- **AMOLED theme** — a ninth palette with a true `#000000` background and
  near-black surfaces. On an OLED/AMOLED phone those pixels switch fully off,
  so the same pad uses less power. LCDs see no battery saving, but the look is
  still available. The decorative background glow is removed for AMOLED so the
  background is genuinely black rather than near-black.
- **A new `void` press** — AMOLED gets its own one-shot press: a single hairline
  ring that snaps outward and disappears into the black, echoed by the
  `ui-void` animation on the browser's chips, toggles, actions and theme tiles.
- **D-pad animations fixed** — each d-pad direction now owns a real press
  spring in both clients, so an arrow eases in and out instead of freezing at a
  fixed glow or snapping off. Browser keyboard arrows animate too.
- Wire-compatible with 1.3 and later apps and servers.

</details>

### Highlights from 1.6.10

- **Animated buttons, one motion per theme** — every palette now has its own
  one-shot press response on the phone and the browser pad. **Neon** pulses,
  **Midnight** sends a wave, **Violet** blooms a halo, **Crimson** shocks,
  **Solar** bursts, **Retro** steps in quantised chunks, **Arctic** ripples in
  three rings and **Mono** draws a precise underline. The same motif plays on
  the chips, toggles and theme tiles in the settings sheet.
- **You control the motion** — **APPEARANCE → Animated buttons** turns the
  effects on or off in both the Android settings sheet and the browser CONTROL
  CENTRE. It defaults to on unless the device asks for reduced motion. Ripples
  are one-shot and only advance while a press is settling, so an idle pad still
  renders nothing and battery behaviour is unchanged.
- **Everything from 1.6.9** — consent-based player swaps that never pause
  input.
- Wire-compatible with 1.3 and later apps and servers.

### Highlights from 1.6.9

- **Player swaps now ask first** — selecting a pad another player is using no
  longer steals it. That player gets a small **Accept / Decline** card on their
  phone or browser tab, and the game keeps running while they decide. The swap
  happens only on **Accept**; **Decline**, no answer after 10 seconds, or a
  player leaving leaves both players exactly where they were. A free pad still
  moves immediately, and if two players ask for each other at the same time the
  swap is already mutual and applies at once.
- **The popup never pauses the game** — there is no backdrop and input keeps
  flowing from both pads. The requester sees a pending chip and line, and the
  result arrives as a short toast. Requests are retried over UDP, duplicate
  asks/results are ignored by id, and a briefly stale input frame can no longer
  bounce a player back to the old pad after a move.
- **Browser and Android stay in step** — the same consent flow works in the
  browser pad, including result toasts and the pending chip. Wire-compatible:
  older apps simply ignore the new packets and an unanswered request times out.
- **Everything from 1.6.8** — requested slots match the game's controller
  number, moves to never-used pads create them, and eight controllers work on
  Linux.

### Highlights from 1.6.4

- **Browser pad rebuilt to match the Android app** — the page then had the same
  nine themes (ten today), PS/Xbox face labels, settings sheet, player-slot chips, status
  and latency graph, layout editing with named saved arrangements, and the PC
  screen preview. The pad is drawn on one canvas with the same geometry,
  spring-press animation and theme cross-fade as `GamepadView`.
- **Live PC screen in the browser** — the preview reuses the phone JPEG stream
  through an authenticated `/screen` relay, with LOW/BALANCED/HIGH quality,
  small/large size, drag-to-move and the same newest-frame coalescing as the
  phone path. It stays off until enabled and disappears in edit mode.
- **Layouts that survive a reload** — `localStorage` keeps the current
  arrangement, named layouts, theme, deadzone/curve, vibration, input-rate,
  slot, preview and its position on that browser.
- **Browser input modes** — ECO / STANDARD / TURBO now map to change-only with
  a heartbeat, change-only with a faster heartbeat, and continuous ~60 Hz.
  Rumble, keyboard play and the peer-slot handshake are unchanged.
- **Everything from 1.6.0–1.6.3** — saved layouts, eight phones by default,
  player-slot selection, PC hardening, the Android lifecycle fixes and the
  1.6.3 asset-loading fix.
- Wire-compatible with 1.3 and later apps and servers.

See the [changelog](CHANGELOG.md) for older releases and
[`docs/REVIEW.md`](docs/REVIEW.md) for the reasoning behind them.

---

## Quick start

Everything is on the [latest release](https://github.com/Alamshowkatdar/lemoGamePad-ultimate/releases/latest):

| File | Platform |
| --- | --- |
| `lemoGamePad-<version>.apk` (older releases: `app-release.apk`) | Android 7.0 / API 24 and newer |
| `lemoGamePad-app.exe` | Windows 10 / 11 |
| `lemoGamePad-app` + `install-linux.sh` (or the Linux tar) | Linux (x86-64) |
| `SHA256SUMS.txt` | Checksums for the files above |

1. Install the PC app — [Windows](docs/INSTALL-WINDOWS.md) or [Linux](docs/INSTALL-LINUX.md). It contains the receiver.
2. Install the [Android app](docs/ANDROID.md#install-the-android-app) and pair it with the QR code shown by the panel.
3. Pick a link — Wi-Fi (recommended) or USB — and play.

**Prefer Bluetooth?** The app is also a standard Bluetooth HID gamepad. Pair
**Lemo GamePad** once from a PC or Android host and it appears as a real
controller — no driver, tethering or PC program. See
[Bluetooth gamepad](#bluetooth-gamepad-no-pc-server).

**No Android app?** Open the **Web pad** URL printed by the app on any
phone, tablet or laptop that is on the same Wi-Fi. It is a full touch/keyboard
gamepad served by the PC itself — no internet, no account, no extra install.
See [Browser pad](docs/WEB.md).

> **LAN only.** The control protocol is unauthenticated and unencrypted by
> design. The browser pad adds a per-run pairing key, but nothing here is meant
> to cross the internet. Never expose UDP 9876 / TCP 9877 / TCP 9878 to the
> internet or use the app on an untrusted network. See
> [SECURITY.md](SECURITY.md) and [Limitations](docs/LIMITATIONS.md).

## Bluetooth gamepad (no PC server)

The phone can also act as a normal Bluetooth HID gamepad. This path does not use
the PC app, the network protocol or USB/Wi-Fi tethering.

1. Open the app (Android 9+). It registers **Lemo GamePad** automatically.
2. On the host — Windows, Linux or another Android phone — open Bluetooth
   settings and pair **Lemo GamePad** once.
3. Play. The app reconnects to the bonded host on later launches, and keeps the
   profile registered while it is running.

On Windows the pad appears as a standard DirectInput HID controller, not an
XInput one, so games that only read XInput should use the Wi-Fi/USB server link
instead. This mode has no rumble, screen preview or multi-phone slots.

## Browser pad

The app also hosts a small gamepad page on **TCP 9878** (control port + 2).
Open the URL printed in the panel, or scan the browser QR that the app
draws in the console (a `lemoGamePad-web-qr-*.png` copy is also saved next to
the server):

```
http://192.168.1.20:9878/?k=<pairing-key>
```

- Works on phones, tablets and laptops — anything with a modern browser,
  including Safari on iPhone (iOS 13+ recommended). On iPhone, add the page to
  the Home Screen to launch it full-screen without Safari's bars. The pairing
  key is now saved in `~/lemoGamePad-web.key` by default, so the shortcut
  survives server restarts; `--web-key-file` or `--web-key` still override it.
  An in-app card explains the gesture. Because this plain build serves HTTP, the Service
  Worker/offline Home Screen launch is not available; iPhone can still use the
  Home Screen link while the PC is on. See [Browser pad](docs/WEB.md#iphone-and-safari).
- Touch sticks, D-pad, face buttons, shoulders and triggers; multi-touch.
- The same ten Android palettes, PS/Xbox face labels, stick deadzone/curve,
  vibration strength and ECO/STANDARD/TURBO input-rate modes, all in a compact
  six-tab Control Centre with per-card help and theme preview. Wide browser
  windows get two columns, phones one roomy column, and **DENSE** hides the
  longer notes when you want a denser view.
- Player-slot chips (AUTO or P1–P8), a live status pill and latency graph, and
  CONNECT / RECONNECT / DISCONNECT. The player on P1 gets **LOCK PARTY**; if P1
  swaps, the new P1 player becomes host. Every other tab sees its seat frozen
  without its input being paused.
- Drag/pinch layout editing with named saved arrangements, stored only in that
  browser's `localStorage`.
- A draggable PC screen preview with LOW/BALANCED/HIGH quality and small/large
  sizes, fed by the same JPEG stream as the Android app.
- **Full screen** from the settings sheet, so the browser bars get out of the
  way on a phone, tablet or laptop.
- On a laptop, the keyboard works too (`WASD` left stick, `IJKL` right stick,
  arrows D-pad, `Q`/`E` L1/R1, `1`/`2` L2/R2, numpad face buttons).
- Rumble is forwarded to the browser with the Vibration API where supported,
  with a quiet sound-cue fallback on iPhone Safari.
- The page is generated by the PC and makes **no internet requests** — no CDN,
  fonts, analytics or accounts.
- The page and WebSockets reject requests without the pairing key. A stable
  key is created in `~/lemoGamePad-web.key` on first run and reused after
  restarts; use `--web-key` to pin another one, `--web-key-file` to choose a
  different file, `--web-port` to move the port, `--wifi-qr` to print a Wi-Fi
  setup QR, or `--no-web` to turn the feature off. If DHCP changes the PC IP,
  the pad shows a copyable new-link notice when a connection is still open;
  otherwise copy the URL printed in the panel or console.

See [Browser pad](docs/WEB.md) for controls and troubleshooting.

## Documentation

| Guide | Contents |
| --- | --- |
| [Windows install](docs/INSTALL-WINDOWS.md) | One double-click install, UAC, firewall, manual setup, moving the EXE. |
| [Linux install](docs/INSTALL-LINUX.md) | Release binary, from source, uinput, Wayland capture, firewall notes. |
| [Android app guide](docs/ANDROID.md) | Install, transports, pairing, up to eight phones, player-slot selection (P1–P8), on-screen pad, themes, settings, screen preview, custom layouts with saved arrangements, reconnecting. |
| [Browser pad](docs/WEB.md) | Use any phone or laptop browser as a gamepad over Wi-Fi — touch and keyboard, themes, layouts, player slots, latency, PC screen preview, pairing key and troubleshooting. |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Symptom → fix table for the most common problems. |
| [Command-line options](docs/COMMAND-LINE.md) | Every app flag, with defaults. |
| [How it works](docs/PROTOCOL.md) | Architecture and the 29-byte wire protocol. |
| [Building](docs/BUILDING.md) | Repository layout, source builds, signing the APK, tests, publishing. |
| [Releasing](docs/RELEASING.md) | Version bump, tag, release checklist, asset verification. |
| [Limitations](docs/LIMITATIONS.md) | What the project deliberately does not do. |
| [Changelog](CHANGELOG.md) | What changed in each release. |

## Contributing

Bug reports and pull requests are welcome. Read
[`CONTRIBUTING.md`](CONTRIBUTING.md) for the build/test workflow and code style,
and [`SECURITY.md`](SECURITY.md) before reporting a security problem.

## License

Released under the [MIT License](LICENSE). Third-party components and their
licenses are listed in [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).

---

**lemoGamePad ultimate™ © Alam showkat** · v2.2.14
