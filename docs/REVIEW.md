# Review notes — 1.3.6 / 1.3.7 / 1.4.0 / 1.5.0 / 1.6.0 / 1.6.1 / 1.6.2 / 1.6.3 / 1.6.4 / 1.6.5 / 1.6.6 / 1.6.7 / 1.6.8 / 1.6.9 / 1.6.10 / 1.6.11 / 1.6.12 / 1.6.13 / 1.7.0 / 2.0.0 / 2.0.1 / 2.0.2 / 2.0.3 / 2.1.0 / 2.1.1 / 2.1.2 / 2.1.3 / 2.1.4 / 2.1.5 / 2.2 / 2.2.1 / 2.2.2 / 2.2.3 / 2.2.4 / 2.2.5 / 2.2.6 / 2.2.7 / 2.2.8 / 2.2.9 / 2.2.10 / 2.2.11 / 2.2.12 / 2.2.13 / 2.2.14

A pass over the whole app (Kotlin sources, manifest, Gradle files, CI) focused on
bugs, UI smoothness, and making the phone-to-phone Bluetooth gamepad honest.
1.3.6 covers that review; 1.3.7 adds the Linux receiver, whose notes start at
[Linux receiver (1.3.7)](#linux-receiver-137); 1.3.7.2 fixes its face-button
mapping (see [Linux face buttons (1.3.7.2)](#linux-face-buttons-1372)); 1.4.0
takes a latency pass over both halves (see
[Latency pass (1.4.0)](#latency-pass-140)); 1.5.0 adds eight-player support and
per-phone slot selection (see [Player slots (1.5.0)](#player-slots-150)); 1.6.0
adds saved layouts and makes the eight slots the default (see
[Layout presets (1.6.0)](#layout-presets-160) and
[Eight phones by default (1.6.0)](#eight-phones-by-default-160)); 1.6.1 adds a
browser gamepad served by the PC (see
[Browser pad (1.6.1)](#browser-pad-161)); 1.6.2 adds a scannable browser QR in
the console; 1.6.3 fixes asset loading so the page is styled and connects;
1.6.4 rebuilds the page to match the Android pad and adds the screen preview
(see [Browser pad parity (1.6.4)](#browser-pad-parity-164)); 1.6.5 adds a
full-screen toggle to the browser CONTROL CENTRE (see
[Browser full screen (1.6.5)](#browser-full-screen-165)); 1.6.6 removes the
250 ms wait before browser input reaches the virtual pad (see
[Browser input wake-up (1.6.6)](#browser-input-wake-up-166)); 1.6.7 fixes the
CONTROL CENTRE closing on the tap that opened it (see
[Control Centre tap-through (1.6.7)](#control-centre-tap-through-167)); 1.6.8
makes a requested slot match the game's controller number and fixes moves to
never-used pads (see [Player slot order (1.6.8)](#player-slot-order-168));
1.6.9 makes changing to an occupied pad a consent-based swap that never pauses
input (see [Player swap consent (1.6.9)](#player-swap-consent-169)); 1.6.10 gives
each theme its own animated button press (see
[Animated buttons (1.6.10)](#animated-buttons-1610)); 1.6.11 adds a true-black
AMOLED palette and repairs the d-pad press springs (see
[AMOLED and d-pad motion (1.6.11)](#amoled-and-d-pad-motion-1611)).
This file records what was found and what changed, so the reasoning does not get
lost between releases.

---

## Zero-tap auto-connect (2.2.14)

The saved HOST address was the only way back after a disconnect. If the PC
changed IP or a different machine started, the phone kept trying the old IP and
the user had to open settings, scan and tap CONNECT again.

Discovery already returned the IP, name and link of any receiver that answered,
so the phone now repeats that probe while the link is idle and adopts the first
answer. The setting is opt-in and off by default because OFFER replies carry no
stable receiver identity or authentication: on a shared network, any responder
could win the race. The connection card and Android guide say so, the pad shows
`SEARCHING FOR RECEIVER`, and a toast names the receiver that was found.

The loop pauses while connected, while the app is paused, during a manual scan
and after an explicit DISCONNECT. A generation counter discards a late probe if
the user connects, scans, disconnects or leaves the app first, and quiet networks
back off instead of sweeping the `/24` every few seconds. The input packet,
plain browser pad, QR flows and release asset layout are unchanged.

The Windows dependency result also now describes what actually happened: setup
installs the bundled ViGEmBus driver and firewall rules offline after approval.
It no longer says a setup page was opened.

## One download per platform (2.2.13)

The release page carried two PC binaries — the desktop panel and a console
receiver — plus both binaries inside the Linux tar and Windows zip. Users had
to guess which one to run, and the console copy still sent Windows users to the
ViGEmBus download page because only the panel embedded the driver installer.

Releases now attach the desktop app and the Android APK only. The panel already
embeds the receiver (2.2.2), the firewall helper and the signed ViGEmBus 1.22.0
installer (2.2.3), so **Install dependencies** works offline with one UAC/admin
approval. The Linux tar and Windows zip contain one executable each, and the
installer, manifest and checksum files are unchanged.

The console receiver is still built and smoke-tested in CI, and is available to
anyone who builds from source, but it is no longer a release asset. That removes
the "which file do I need" question without changing the protocol, transport,
QR flows or slot handling.

## Windows release workflow fix (2.2.12)

The 2.2.11 release published Android and Linux assets, but the Windows job used
Bash-style `$RUST_TOOLCHAIN` and `${EXPECTED#v}` syntax in a PowerShell step, so
it failed before building. The workflow now uses `$env:RUST_TOOLCHAIN` and a
PowerShell `TrimStart('v')` assignment. The published 2.2.11 tag is left in
place; 2.2.12 carries the complete asset set. No runtime code changed.

## Build, CI and plain-build guards (2.2.11)

The release path had several independent scripts, so local and CI builds could
drift. `tools/build_release.py` is now the one entrypoint for the version
guard, core tests, Cargo and Android builds, binary smoke tests, packaging and
checksums. Release runners use the same script and emit a manifest with the
version, commit, target and toolchain; tag pushes validate without publishing,
and published releases attach a tidy Linux tar, Windows zip and signed APK.
CI pins Rust 1.100.0 and Android SDK platform 34 / Build Tools 36.0.0 (the AGP
9.5.1 minimum). A tag that reuses a semver label on another commit, or moves
backwards, fails before a build starts. Both binaries report the same semver and
git SHA as the panel's About line.

Guest QR join was removed because a second code silently overrode a saved slot.
The scanner, browser pad, console, panel and docs now expose one app QR and one
browser QR per LAN address; `a=1` / `auto=1` are ignored, while party lock, the
Wi-Fi setup QR and the 29-byte input packet stay intact. `tools/check_no_guest_qr.py`
runs in CI, the smoke test checks the embedded pad still handles the `net` card,
and a Rust unit test pins that notice's JSON so the plain build cannot drift.

## Automatic Android update notes (2.2.10)

The APK used to carry a fixed "What's New" paragraph in `MainActivity.kt`, so the
notes went stale after the next release unless the app code was edited again.
The updater also only said that a newer version existed. Both now read the
published GitHub release body.

`ReleaseChecker` fetches `/releases/latest` for the update card and
`/releases/tags/<version>` for the installed version's What's New card, then
reduces the Markdown body to a short plain-text summary. Results are cached per
process, so the check stays cheap. Every network or parsing failure is treated
as "no notes"; the app never blocks, downloads or installs anything by itself.

`MainActivity` fetches the What's New notes on a background thread and waits
before showing the card, so the UI stays responsive. The update dialog shows the
same summary above **Download** / **Later**. Release authors only need to write
good notes in the GitHub release; no APK string change is required.

## Plain browser pad revert (2.2.9)

2.2.8 added browser HTTPS/WSS, a second Android browser port, Service Worker
caching and certificate generation to make the pad installable offline. That
path proved fragile in practice and added trust/setup steps that do not belong in
the default LAN workflow. 2.2.9 reverts the browser pad to the 2.2.7 transport
shape: one plain HTTP/WebSocket page on port `9878`, no TLS flags, no second
browser port, no certificate tooling and no Service Worker/offline shell.

The 2.2.8 browser UI work is not discarded. The Control Centre parity remains:
compact header, one six-tab row, per-card help, Battery saver, Connection Doctor
and the ten-theme catalogue with preview before applying. Browser-only layout
sharing and screen preview also remain. The mDNS `.local` layer was later
removed again: browser pad links use the selected LAN IP. The key is now saved
in `~/lemoGamePad-web.key` by default so Home Screen URLs survive restarts, and
open pads get a copyable new-link hint if the server sees a DHCP move; no flag
is needed for either. The Wi-Fi setup QR is kept because it
improves plain-LAN pairing without adding TLS or a second listener. It still
uses the two-scan flow and still contains the plaintext password, so docs and
UI must warn about saved copies.

The 2.2.8 sections below are preserved as release history. They describe what
shipped in 2.2.8, even though the TLS/dual-port/offline implementation was later
reverted by 2.2.9.

## Browser Control Centre parity (2.2.8)

The browser pad was still the 2.1.0 Control Centre: a large title, six-tile dock,
five-button rail and nine legacy palettes, while Android had moved to a compact
header, one six-chip row and a ten-palette catalogue. The assets were current —
`rust/src/web.rs` serves `pc/web/*` directly — so this was source divergence,
not a stale build or browser cache.

The browser sheet now uses the Android header actions (SETUP, ?, close) and a
single LINK/PAD/STYLE/LAYOUTS/SCREEN/DENSE row. The browser-only LAYOUTS and
SCREEN groups stay because this pad has no Bluetooth HID, game profiles or
sensors; Android-only groups were not stubbed out. Each card gained the same
`?` guidance as Android, the status card gained Battery saver and Connection
Doctor, and theme swatches now preview with CANCEL/APPLY instead of applying on
tap.

The palette catalogue, names and legacy id mapping now match `Themes` in
`Theme.kt`, including border, shadow, tracking, mood and the static grid/scan/
speed/frost backdrops drawn by `GamepadView`. No input wire format, pairing URL,
port or TLS behaviour changed. `pc/test_web.py` asserts the new navigation,
help, status utilities, preview and ten-palette markers, and that the old dock
markers are gone.

## Offline pad, iOS Home Screen and HTTPS (2.2.8)

Two follow-ups to the parity change were still missing: a first-run explanation
for the new sheet, and a pad that survives a lost link. The page now stores a
one-time `lmgb.uiNote` flag and shows a short **NEW CONTROL CENTRE** note inside
the sheet, with a toast pointing to the pad pill. The pad canvas stays mounted
in every connection state; a small top pill reports `WAITING FOR PC`,
`PC OFFLINE`, `LINK EXPIRED` or an explicit disconnect and has its own
**RECONNECT** button. No input packet or WebSocket message layout changed.

iOS cannot fire a native `beforeinstallprompt`, so the page detects iPhone/iPad
and shows a dismissible **ADD TO HOME SCREEN** card with Safari's Share gesture.
`apple-mobile-web-app-capable`, the manifest and the touch icon are now declared
so the saved icon opens standalone. The last valid `?k=` value is cached in
`localStorage`; a Home Screen `start_url` without a query string can therefore
reconnect without asking the user to rescan a QR.

A Service Worker caches the page, CSS, JavaScript, favicon, icon and manifest.
It uses a network-first navigation so a running PC can refresh the shell, but
falls back to the cached page when the PC is off or the keyless start URL gets a
`401`. Safari only allows Service Workers on a trusted HTTPS origin, so optional
`--web-tls-cert` / `--web-tls-key` were added to both receivers. The QR and
console links switch to `https://`, and the browser switches its WebSocket to
`wss://`. Only the browser pad is wrapped in TLS; the Android UDP protocol and
screen TCP stream keep their existing layouts and ports. Plain HTTP remains the
default, so no certificate setup is forced on existing LAN users.

Android and iOS browser pads are now separate listeners sharing the same key,
peers and relays. The main port keeps the iOS certificate and `.local` URL;
`web port + 1` gets its own Android certificate through
`--web-android-tls-cert` / `--web-android-tls-key`, so both pads are HTTPS with
certificates valid for their own addresses. The script emits an Android-ready
`ca.der`, both phones trust the same CA, and the GUI prints two labelled QR
codes. Omitting the Android certificate leaves that port as plain HTTP;
`--web-plain-port 0` disables it. The Android app still uses UDP QR pairing and
is unchanged.

Manual iPhone validation is still required for the Home Screen install flow and
for CA trust. The automated suite covers the asset table, Service Worker
registration, note/card markers, HTTPS page assets, TLS flag forwarding in both
panels, the companion port defaults and the scheme change in all QR builders.

## Stable Home Screen address across IP changes (2.2.8)

A saved Home Screen icon is just a URL. When DHCP gave the PC a new LAN address,
the icon kept dialling the old IP even though the pairing key was stable. The
Rust receiver now runs a small mDNS responder for `<PC host name>.local` and uses
that name in the console, diagnostics, GUI QR and browser link. The same name is
reported in the local status JSON, so if binding port 5353 fails the GUI stops
advertising `.local` and falls back to the visible LAN IP instead of handing out
an unresolvable shortcut. A network-change announcement refreshes caches when
the address moves.

The name is derived from the PC host name, editable in Settings and configurable
with `--web-mdns-name`; `--no-mdns` restores the old behaviour. The responder is
deliberately limited to A/ANY answers for that one name and uses `SO_REUSEADDR`
on Unix so it can coexist with a local mDNS service. The browser key, WebSocket
messages, 29-byte INPUT packet, ports and Android UDP protocol are untouched.
TLS users must include the `.local` name in the certificate SAN; plain HTTP is
unchanged. Rust unit tests cover name normalisation, DNS encoding, A answers,
unicast-response queries and the QR/status host selection. iOS Safari was
observed sending a legacy-style query (random transaction ID, class `0x0001`)
from an ephemeral port; the responder now echoes that ID and question and
answers unicast, while standard mDNS keeps ID `0`, no question section and a
multicast answer.

## Wi-Fi setup QR and dual-listener fixes (2.2.8)

A browser pad is useless if the phone is on a different network, but a single QR
cannot reliably join Wi-Fi and open a URL on stock phone cameras. This release
adds a clearly labelled second QR: `WIFI:T:WPA;S=...;P=...;;` (or `T:nopass`),
escaped per the ZXing format and generated from the PC's active connection. The
Rust/Python console prints it with `--wifi-qr`; both desktop panels offer it in
the Pairing tab. Linux reads `nmcli` and Windows reads `netsh wlan`; neither
prompts or changes connections. Enterprise networks and PSKs that need extra
admin approval are reported as unavailable rather than guessed.

The password is sensitive, so the console never echoes the payload, the GUI
hides it from the link field and clipboard, and saved PNGs are owner-only on
POSIX. The two-scan instruction is documented in `docs/WEB.md`.

While validating dual HTTPS, four related faults were fixed: the Python second
listener now wraps sockets with its own TLS context instead of the iOS one; the
Rust receiver binds both ports before starting either thread; accepted sockets
are switched back to blocking I/O so Windows connections are not dropped; and
the Service Worker now forwards the pad's stale-key probe to the network. A
BFCache restore clears the manual offline flag, Connection Doctor reports the
real `ws://`/`wss://` URL, and both firewalls/installers open the second port.

## Pairing refresh and stale browser links (2.2.7)

The desktop panel cached each QR texture under a fixed name such as
`web-<ip>`. The browser key is regenerated whenever the receiver starts, so
after Stop/Start the payload changed but the cache hit returned the old image.
Scanning that image sent the previous `k` value, the WebSocket upgrade was
answered with `401`, and the browser pad had no way to tell the difference from
a slow connection — it stayed on `CONNECTING…` and kept retrying.

The QR cache is now keyed by `name + payload`, the previous texture for that
code is dropped, and all four pairing payloads are built by one helper so they
refresh together. A stopped receiver is called out on the Pairing tab. On the
browser side, a failed WebSocket triggers a no-store fetch of the same URL; a
`401` marks the link stale and the UI says `LINK EXPIRED — RESCAN QR`. A
successful connection or an explicit CONNECT/RECONNECT clears the flag. No
protocol, port or TLS behaviour changed.

## Windows ViGEm client fix (2.2.6)

The reported error was `ViGEmClient.dll not available (loadlibraryExw failed)`.
`Api::load` used `libloading` to call `LoadLibraryExW` for a separately installed
client DLL, which the release never shipped. The ViGEmBus driver setup does not
provide that DLL either, so a clean Windows PC could pair but never create a
virtual pad.

The upstream MIT ViGEm Client C++ source is now vendored in
`vendor/vigembus/client/` and compiled into both Windows binaries by
`rust/build.rs`. The Rust backend calls the C API directly, so there is no
runtime DLL lookup at all. A second bug treated `0` as `VIGEM_ERROR_NONE` while
ViGEm actually returns `0x20000000`; every success was therefore reported as a
driver failure. Success checks now use the correct constant, failures are mapped
to readable messages, and the rumble callbacks use `CALLBACK` (`__stdcall` on
x86) with the real three-byte `DS4_LIGHTBAR_COLOR` struct.

## Startup release check (2.2.5)

The Android updater used to run only from `continueStartupOverlays()`, after the
onboarding, Connection Doctor and What's New cards had all been skipped. A
12-hour preference gate could also suppress the check on a fresh launch, so a
user who opened the app expecting to hear about a new release often saw nothing.

The check now starts once per app process from `onResume()`, before any startup
cards are shown. When GitHub reports a newer tag, the notice is queued until no
guide, dialog, settings sheet or editor owns the screen; a short ticker flushes
it as soon as the UI is clear. `LayoutDialogs.isShowing()` prevents two themed
cards from stacking. The non-blocking contract is unchanged: **DOWNLOAD** opens
the release page and **LATER** dismisses the card, with no automatic download or
install. The 12-hour gate and its preference key were removed so every cold
start really checks.

The EDIT LAYOUT regression script had been written around a 1920×1080 landscape
window and multiplied uiautomator bounds again before sampling screenshots. On
a 2340×1080 phone it tapped the wrong header pill and sampled unrelated pixels.
It now reads the rotated window bounds from the uiautomator hierarchy, taps the
centred status pill, selects **STYLE**, scrolls to **EDIT LAYOUT**, and compares
screenshots 1:1 with the dump coordinates. This turned a false device failure
into a passing regression run.

## Windows build repair (2.2.1)

- `Api::load` leaked the ViGEm library for `'static` symbols but then tried to
  load a second `Library` into `_library`, which failed to compile on Windows
  because `libloading::Error` cannot convert into `String`. The field now holds
  the same leaked library reference the symbols were already borrowed from.
- The rumble `Sender` was moved into the boxed callback state and then cloned
  for the `WindowsVirtualPad` struct, which is a borrow after move. It is now
  cloned into the callback state first.
- The release workflow ignored a failed `cargo build` because PowerShell does
  not stop on native command errors by default; it now checks `$LASTEXITCODE`.
  `pc-tests.yml` also compiles both Rust binaries on `windows-latest`, so
  `cfg(windows)` code is exercised on every push.

## Native panel and Linux input (2.2)

- The desktop panel is now a native eframe/egui binary that supervises the
  existing Rust receiver. The old Python/Tk panel remains as a reference only.
  Unicode glyphs were replaced with drawn tab icons because several systems
  rendered them as missing boxes; the default window was reduced to 920×620 and
  the content area scrolls on both axes when resized.
- Linux virtual pads were advertising `EV_KEY` but not `EV_ABS`, so analog
  sticks, triggers and hat switches were invisible to games even though the
  individual axis bits were set. The `UI_SET_EVBIT(EV_ABS)` call is now part of
  the declared event-type list and covered by a regression test.
- The `UI_SET_*BIT` ioctls were passing the bit by pointer instead of by value,
  which made every capability request fail with `EINVAL`. `FF_GAIN` also used
  the wrong ioctl number, and the force-feedback thread could miss the new
  `/dev/input/event*` node; all three are fixed.
- Dependency setup is opt-in. Linux uses `pkexec`; Windows opens the pinned
  ViGEmBus download page and elevates `allow_firewall.ps1` with UAC, forwarding
  the configured control/video/web ports. No installer runs automatically.
- Both panels and the browser pad now check GitHub for a newer release in the
  background and offer a link. They never download or install anything.

## Fixed

### 1. Three different version numbers

`Brand.VERSION` said **1.3.4**, `build.gradle.kts` said **1.3.5**, and the
README footer said **1.3.3**. The About line in settings is rendered from
`Brand.VERSION`, so users were shown a version that had never been released.

- Both places now say **1.3.6** (`versionCode` 10) and the constant carries a
  comment pointing at `versionName`. The README footer is generated by hand, so
  it now matches too.

### 2. `BluetoothHidGamepad.start()` always claimed success

`start()` returned `true` on API < 28, with Bluetooth switched off, and when
`getProfileProxy` failed. `MainActivity` took that as a green light, flipped
`phoneGamepadActive` on, and started a 60 Hz ticker that sent reports nowhere.
The settings card showed nothing at all, so the only symptom was "it does not
work".

- `start()` now checks the API level, the adapter, and the proxy request and
  returns `false` with a specific status message. `MainActivity` only enables
  the ticker after a real `true`.
- The card gained a live status line: *not running*, *broadcasting, waiting for
  the host*, or *connected*.

### 3. The HID button map did not match the descriptor

The descriptor advertises 16 buttons in the standard gamepad order, but the
report writer copied the wire protocol's PS3 bit order straight into the HID
buttons. Button 1 (A) therefore arrived from **Square**, the D-pad landed in the
shoulder-trigger slots, and the host phone saw scrambled input.

- Added `hidButtons()`, which translates PS3 bits → standard HID bits
  (Cross→1/A, Circle→2/B, Square→3/X, Triangle→4/Y, L1/R1→5/6, L2/R2→7/8,
  Select/Start→9/10, L3/R3→11/12, D-pad→13–16). The wire protocol is unchanged.
- `onGetReport` now answers with a neutral report instead of an empty buffer, so
  a host that polls after connecting cannot latch a stale press.
- The report ID was being passed as `0` but the descriptor has no report IDs;
  the code path is the same, and the descriptor is now documented with the
  report layout in the class comment.
- Removed the `onSetReport` override: acknowledging a report the app does not
  parse told hosts a rumble/LED write had worked.

### 4. The status dot pulsed forever

`GamepadView.setStatus()` set `statusPulse = 1f` on every update. The status
text includes live RTT and battery percentage, so it changes several times a
second — the ripple never finished and the pad invalidated continuously, even
when idle. That is a permanent animation and a steady battery drain.

- The pulse now only starts when the *kind* (idle / linking / connected /
  error) changes.

### 5. Settings sheet re-enumerated every network interface twice a second

`Link.readiness()` and `localSummary()` called `probes(Transport.AUTO)` directly.
Each call walks `NetworkInterface.getNetworkInterfaces()`, and the sheet's ticker
runs every 500 ms on the main thread.

- Added a cached UI probe snapshot with a 1.2 s lifetime (`probesUi()`), refreshed
  on a background thread, invalidated on transport change, `rebind()`, and
  `discover()`. The first call still computes synchronously so the chips are
  correct the instant the sheet opens.

### 6. A second thumb stole a face button

`nearestFace()` picked the closest button even if another pointer already held
it. Landing a second finger on the cluster moved the press away from the first
finger instead of pressing a free button.

- It now skips buttons held by another pointer (`except` keeps the finger's own
  current button eligible while it slides).

### 7. Dead branches in the input path

`releaseNode()` and `publish()` both had `K_FACE -> …` branches identical to the
`else` branch. Removed; behaviour is unchanged, but the intent is no longer
ambiguous (`K_FACE` has no special case).

---

## Smoother

- **Press animation is a spring.** The old linear interpolation (`pressT +=
  delta * k`) looked mechanical, and its speed depended on the touch-event rate.
  Now a small under-damped spring (`PRESS_STIFFNESS`/`PRESS_DAMPING`) drives
  `pressT`, normalised to 60 Hz frames so 90/120 Hz screens feel the same.
- **Theme cross-fade uses smootherstep** instead of an ease-out cubic, which
  removed the visible kick at the start and end of the fade.
- **Theme picker is a grid of live previews.** Two columns, each tile showing
  the palette's background gradient plus both accent bars. It uses
  `Themes.all.chunked(2)`, so adding a palette needs no picker changes.
- **Touch feedback on buttons and chips** (`pressable()`): a 90 ms 0.955× scale
  down, 180 ms ease back. The listener returns `false`, so clicks still work.
- **HID ticker only sends on change.** It used to push a report every 16 ms
  forever. Now it sends when `PadState.version` changes and polls at 250 ms
  otherwise, and it stops in `onPause()` after sending one neutral report.
- **Settings refresh is one interface scan per tick** instead of one per
  question (readiness, local summary, transport chips).

---

## Added

- **Solar** and **Mono** themes (`Themes.all` is now 8).
- **`docs/REVIEW.md`** (this file).

---

## Reviewed, left alone

- **`Link.scan(autoConnect)` and `Link.disconnect()` are unused** by the UI
  (the sheet calls `connect()`/`stop()`), but both are coherent API and small.
  Left in place rather than deleting behaviour that a future caller may want.
- **`pc/vpad_server.py`** was not modified: it is the stability-critical half of
  the project and the phone changes do not alter the wire format.
- **The 12-byte header, `PadState`, and the PS3 bit order** are shared with the
  PC server and stay exactly as they were. Only the HID translation is new.
- **No new dependencies.** The app still uses the plain Android framework plus
  the existing pure-Java ZXing jar, which keeps the APK under 1 MB and the build
  reproducible from a stock SDK.

---

## Known limits

- Bluetooth HID needs **Android 9+** on the controller phone, and the host must
  accept standard HID gamepads (PCs and Android phones almost all do).
- The **PS** button is not forwarded over HID; hosts use it for *Home*.
- USB-to-PC still depends on Android USB tethering. Bluetooth is no longer a
  network transport: 1.6.13 removed Bluetooth PAN entirely.
- `BluetoothHidDevice` registration depends on the phone's Bluetooth stack; some
  vendor ROMs do not ship HID device mode. `BluetoothHidGamepad` reports that
  instead of pretending to work, and the settings card shows the live
  *ready / connected* state so the failure is visible.
- On Windows the Bluetooth pad is a DirectInput HID controller, not XInput, so
  this path has no rumble, screen preview or multi-phone slots. XInput games
  still need the Wi-Fi/USB server link.

---

## Linux receiver (1.3.7)

The PC server was Windows-only because ViGEmBus is a Windows kernel driver.
Linux has the same facility in the kernel itself: `uinput` lets an ordinary
program create an input device. The receiver now uses that when it runs on
Linux, and the wire protocol, Android app, and Windows path are untouched.

### Added

- **`pc/linux_pad.py`** — a `LinuxVirtualPad` with the same surface as the
  Windows pad (`ok`, `error`, `rumble_error`, `apply()`, `close()`).
  - Creates a real evdev device through `/dev/uinput`, borrowing the USB ids of
    an **Xbox 360 pad** (`045e:028e`) or a **DualShock 4** (`054c:09cc`, with
    `--pad ds4`) so SDL's controller database, Steam, Proton and RetroArch map
    it automatically.
  - Exposes the xpad layout: face/shoulder/select/start/mode/stick buttons,
    `ABS_X/Y/RX/RY` (−32768…32767), `ABS_Z/RZ` (0…255) and a hat.
  - Writes only changed controls plus one `SYN_REPORT`, so a 140 Hz stream does
    not flood the kernel with redundant events.
  - **Rumble** through `EV_FF`/`FF_RUMBLE`/`FF_GAIN`: effect uploads, play/stop,
    gain scaling, per-effect duration expiry and erase are all handled, then
    converted from Linux's 0…65535 magnitudes to the phone's 0…255.
- **`pc/linux/install-linux.sh`** (and the `install-uinput.sh` alias) +
  **`70-lemogamepad.rules`** — one-shot setup: install the distribution
  packages, load `uinput`, install a udev rule for `/dev/uinput`, add the
  desktop user to the `input` group, create `pc/.venv`, open the firewall and
  add a launcher.
- **`pc/build_linux.sh`** — single-file PyInstaller build (`dist/lemoGamePad-server`).
- **`pc/test_linux_pad.py`** — verifies the created device, capabilities, button
  and axis events, and the full rumble path (uploaded and played from a child
  process, like a real game).
- `requirements.txt` now selects `evdev` on Linux and `vgamepad` on Windows.

### Fixed while adding it

- **Force-feedback requests are not where they look.** Recent kernels queue
  `EV_UINPUT` upload/erase requests on the **uinput fd**, while `EV_FF`
  play/stop and `FF_GAIN` arrive on the created event node. The backend watches
  both and parses raw `input_event` records from the uinput fd.
- **python-evdev 2.0.0's `begin_upload()`/`begin_erase()` are broken**: they
  assign a stray `effect_id` attribute instead of `request_id`, so every ioctl
  targets request 0 and only the first effect works. The backend performs the
  ioctl itself with the correct request id.
- **Token 0 is no longer accepted for input** (it means "assign me", so several
  phones could otherwise collide on one peer), and discovery never hands out 0
  or an already-connected token.
- **Ports are validated** (`1…65535`), including the derived `port + 1` video
  port, so the banner and QR can no longer advertise port 0 or 65536.
- **Capture failures are reported instead of dying silently** — headless,
  Wayland-without-XWayland and RDP sessions now print why the screen preview is
  unavailable, and repeated failures are logged once.
- **Slow video viewers survive a hiccup**: a send timeout drops one frame
  instead of disconnecting the phone (the timeout also rose from 0.75 s to 5 s).
- **Quality acknowledgement echoes the profile actually used**, not an unknown
  request byte.
- **Server defaults matched the CLI at 1.4.0** (20 fps / 800 px / quality 50).
  The current 60 fps smoothness-first defaults are 60 / 480 / 42; direct
  construction and `--video-*` still agree.

### Linux notes

- No root at runtime; `/dev/uinput` write access is the only requirement.
- The server never runs `sudo`, pip-installs, or edits firewall rules on Linux;
  it prints the exact commands instead (PEP 668 makes silent installs unsafe).
- `test_rumble.py` is Windows/XInput-only and now exits cleanly elsewhere; use
  `test_linux_pad.py` on Linux.


## Linux face buttons (1.3.7.2)

The 1.3.7 Linux receiver swapped square/triangle (SDL X/Y) for every pad
identity. The face-button map now depends on the identity being emulated:

- **Xbox 360 (`x360`, default)** — square is `BTN_X`, triangle is `BTN_Y`.
- **DualShock 4 (`--pad ds4`)** — square is `BTN_WEST`, triangle is `BTN_NORTH`.

The reason is that `BTN_X`/`BTN_Y` are aliases of `BTN_NORTH`/`BTN_WEST`, and
SDL/Steam pick their mapping from the virtual pad's USB vendor and product IDs.
Matching the codes to the identity keeps X on the left and Y on top in both
cases. `pc/test_linux_pad.py` exercises both identities.


## Latency pass (1.4.0)

The complaint was not "latency is high" but "latency is fine and then it spikes".
That shape has a specific set of causes, and most of them were on the receiving
side rather than the network itself. This pass removes the avoidable queues and
makes the remaining variation visible.

### What was actually causing the spikes

1. **The PC applied every queued datagram, one at a time.** `recvfrom` was
   followed by a full pad update for each packet. When the phone sent a burst
   (a stick flick, or a wake-up after the radio dozed), the kernel queue was
   drained oldest-first, so the virtual pad replayed several *old* positions
   before reaching the current one. Games sampled those intermediate frames and
   showed the stick dragging behind the thumb.
2. **A late datagram could rewind the pad.** UDP does not preserve order. One
   packet overtaking another snapped the sticks back for a frame — visually a
   twitch, and exactly the "it stutters sometimes" report.
3. **The receive thread also rendered the console status line.** On Windows,
   selecting text in the console (QuickEdit) blocks `WriteConsole` until the
   user presses a key. The whole input path froze for as long as the selection
   was held. This one produced multi-second stalls that looked like network
   failure.
4. **The phone polled its own state every 7 ms.** Input latency depended on the
   poll timer plus whatever the scheduler did with the sender thread, not on the
   network. A busy UI thread could delay a sample by a frame or more.
5. **Wi-Fi power save.** Between packets Android parks the radio. On an idle
   link that is invisible; during play the first packet after a quiet moment
   pays 50-300 ms. This is the single most common cause of "sometimes it lags"
   on an otherwise healthy Wi-Fi link.
6. **Small socket buffers.** A short scheduling stall on either side dropped
   datagrams that a larger buffer would have absorbed.

### Fixed

- **Bursts collapse to the newest state.** The receiver now drains the socket
  with `select` + non-blocking `recvfrom` (up to `MAX_DRAIN` packets per pass),
  keeps only the newest state per phone, and applies it once. Ten queued stick
  samples become one update at the current position. `pc/test_latency.py` sends
  30 packets and asserts exactly one pad update.
- **Out-of-order packets are discarded.** Each peer tracks the last applied
  16-bit sequence number; `_seq_newer()` handles wrap-around. A packet older
  than the last applied one is dropped instead of rewinding the sticks. The
  counter is reset when the phone changes address (a new socket starts its
  sequence at 1) or after a 2 s gap, so a reconnect is never mistaken for a
  stale packet.
- **The console can no longer stall input.** Status printing moved to its own
  thread which reads a snapshot; the receive loop never calls `print`. The
  status line gained a `N lost` counter.
- **Larger UDP buffers.** `SO_RCVBUF`/`SO_SNDBUF` are raised to 512 KB on the
  PC (best effort — the OS may clamp it).
- **Higher thread priority on both ends.** The PC receive thread asks for
  elevated priority (and a 1 ms timer resolution on Windows); the phone's sender
  and receiver run at `THREAD_PRIORITY_DISPLAY`.
- **Event-driven phone sender.** `PadState.bump()` now invokes an `onChange`
  callback, which `LockSupport.unpark()`s the sender. Standard mode sends the
  frame immediately on change instead of waiting for the next 7 ms tick;
  keepalives still run twice a second so the PC never releases a held button.
- **Wi-Fi low-latency lock.** While connected over Wi-Fi the app holds a
  `WIFI_MODE_FULL_LOW_LATENCY` lock (falling back to the high-performance lock
  below API 29) and releases it on stop/disconnect. Requires the new
  `WAKE_LOCK` permission; it is not held on USB/Bluetooth tethering.
- **Low-delay marking.** Sockets set `IPTOS_LOWDELAY` and 64 KB buffers. Every
  hint is wrapped so a ROM that rejects one cannot kill the link.

### Added

- **RTT history with average, min, max and jitter.** Each PONG updates the
  numbers now shown next to the connection status, and the last 60 samples
  (~30 s) are stored for the settings sparkline.
- **Latency sparkline in settings.** A small graph under the status card plots
  the history and labels the peak. A flat line at 12 ms and a sawtooth to 250 ms
  look completely different, which is the point.
- **Uplink loss figure.** The PC counts sequence gaps per phone and appends the
  loss (permille) to the PONG trailer. Old apps ignore the extra bytes; the new
  app shows `% loss` in the status pill and settings stats. `-1` means "no data".
- **Input rate modes.** `ECO` (only on change, 900 ms keepalive), `STANDARD`
  (event-driven, recommended) and `TURBO` (250 Hz continuous) in settings.
- **Stick precision curve.** A 0-100% shaping slider: 0 is linear, higher values
  keep small corrections near the centre while preserving full deflection.
  Applied in `GamepadView.axes()`.
- **Vibration strength.** A 0-100% multiplier on incoming rumble, so a phone
  with an aggressive motor can be tamed without disabling haptics.

### Protocol compatibility

The wire format is unchanged. PONG still carries the 4-byte clock echo; 1.4
servers add an optional 2-byte loss field in the trailer, and 1.4 apps treat
its absence as "unknown". Input packets, headers, PS3 bit order and discovery
are byte-for-byte identical, so a 1.4 phone works with a 1.3 server and vice
versa.

### Tests

- `pc/test_latency.py` — burst coalescing, out-of-order discard, 16-bit
  wrap-around, new-socket sequence restart, PONG loss trailer, clean shutdown.
- `pc/test_multi.py` — unchanged, still passes (slot limit, routing, idle
  release, reconnect).
- Compile check: `python3 -m py_compile pc/*.py`.

---

## Player slots (1.5.0)

### Why

With more than four phones, connection order decided the player number. A phone
that joined late could not become player 2 without reconnecting everyone, and
phones that moved between Wi-Fi/USB could shuffle the order. The settings sheet
now lets each phone ask for a pad directly.

### Design

- **One extra byte on INPUT.** `want_pad` follows the existing pad-type byte:
  `0` keeps the old automatic behaviour, `1`…`8` requests P1…P8. It is optional,
  so 1.5 phones work with 1.4 servers and 1.5 servers still accept 1.4 phones.
- **Prefer, do not steal.** At registration a free requested pad is used.
  A busy pad falls back to the next free one; the request is retried on later
  packets, so the phone moves as soon as that pad frees up. Another phone's live
  pad is never taken.
- **Live moves.** An already-connected phone can change its request from the
  settings sheet. The server neutralises and releases the old pad, assigns the
  new one, and logs the move. The sequence/position state is preserved, so the
  first packet on the new pad is not treated as a duplicate.
- **Assignment feedback.** PONG appends the assigned pad after the loss field.
  The app shows it in the status pill and next to the P1–P8 selector, including
  the “P3 is busy — using P5” case.
- **Cap.** `MAX_PHONES` is 8 and the CLI/storage clamp uses it. XInput still
  exposes four pads on Windows; slots 5–8 are for `--pad ds4`, DirectInput/Raw
  Input and Linux.

### Tests

- `pc/test_multi.py` — requested P3 lands on slot 3, PONG reports it, a second
  request falls back, a connected phone moves live, and an occupied pad is not
  stolen.
- Android `:app:assembleDebug` still builds; the selector is persisted in
  `PrefsKeys.PLAYER_SLOT` and sent immediately when changed.

---

## Layout presets (1.6.0)

### Why

The pad has always had one custom arrangement. Players who use the phone in
different positions (on a desk, in a grip, on a tablet stand) had to redraw all
controls by hand each time, and there was no way to keep a known-good layout
before experimenting.

### Design

- **Live layout stays where it was.** `PrefsKeys.LAYOUT` is still the active
  snapshot, so updating from an older version keeps the arrangement the user
  already had. The preset list lives beside it in `PrefsKeys.LAYOUTS`, with the
  active name in `PrefsKeys.LAYOUT_ACTIVE`.
- **Named copies, not modes.** A preset stores the same `layoutSnapshot()` string
  (positions, scale and hidden flags) that the editor already writes. Switching
  simply applies that string, so no second layout format can drift from the
  editor.
- **Editing follows the active preset.** `persistLayout()` writes the live
  snapshot and, when a preset name is active, updates that preset in place.
  "Save as" is the explicit way to fork a copy; "Default" clears the name and
  resets the pad.
- **Safe storage.** The list is a JSON array in one preference, so names may
  contain punctuation and order is stable. A corrupt list is ignored rather
  than crashing the sheet, and a stale active name is cleared on startup.
- **Themed dialogs.** Saving and deleting use lightweight views added to the
  activity's decor view instead of platform dialogs, so they match the selected
  palette and sit above the immersive pad. They close on Back, on the scrim, or
  when the activity pauses/destroys.

### Tests

- Android `:app:assembleDebug` builds after adding the store, dialogs and card.
- Manual checks expected: save two layouts, switch between them, edit the active
  one and switch away/back, delete the active one, and restart the app.

---

## Eight phones by default (1.6.0)

### Why

1.5.0 could hold eight phones, but `--max-phones` still defaulted to four. A
fifth phone was therefore rejected unless the user knew to pass the flag, which
looks exactly like "eight-player support does not work".

There is also a separate Windows limit that cannot be coded away: XInput, the
API most PC games use, exposes only four controllers. Creating eight XInput
devices is possible in ViGEm, but the game can never open more than four.

### Design

- **Default 8.** The constructor and the command line now default to eight
  slots. Pads exist only for occupied slots and are unplugged when a player
  leaves, so unused slots cost nothing and never appear as extra gamepads.
- **Mixed backends on Windows.** With the default `--pad x360`, slots 1–4 stay
  Xbox 360/XInput and slots 5–8 automatically use the DualShock 4/HID backend.
  The extra pads are visible to DirectInput, Raw Input, emulators and tools
  such as Steam, even though XInput-only titles still stop at four. `--pad ds4`
  still makes all eight DirectInput devices; Linux keeps eight Xbox 360 evdev
  pads.
- **Honest banner.** When the mix is active the header names both backends and
  prints `Pads 5-8 : DS4/DirectInput (XInput only allows four pads)`, so the
  four-pad result in an XInput game is explained rather than silent.

### Tests

- `pc/test_multi.py` asserts the default is eight, the cap is still eight, the
  Windows mix is exactly four `x360` + four `ds4`, and Linux keeps eight `x360`
  slots.
- The existing multi-phone, slot-selection, rumble, idle and reconnect tests
  still pass.

## Browser pad (1.6.1)

The remaining gap was the device itself: an iPhone, a laptop or a phone without
the APK could not join. WebRTC and a hosted page would add dependencies and an
internet requirement, so the page is served by the same Python process.

### Design

- **Stdlib only.** `pc/web_ui.py` implements the HTTP server and WebSocket
  framing directly. The page is plain HTML/CSS/JS in `pc/web/`; there is no
  framework, bundler, CDN or new Python package.
- **One input path.** Browser messages are converted to `InputState` and sent
  through `_submit_input`, the same function UDP packets use. Slots,
  coalescing, sequence handling, idle release and the eight-pad limit therefore
  cannot drift between transports.
- **Pairing key.** Every run generates `secrets.token_urlsafe(6)` unless
  `--web-key` pins one. The page and all assets require `?k=`, and WebSocket
  upgrades additionally require a same-host `Origin`. CSP blocks remote loads.
- **Rumble routing.** A `Peer.web_send` callback sends motor speeds down the
  tab's WebSocket instead of to a UDP address. Phones keep the existing path.
- **Packaging.** Both PyInstaller builds pass `--add-data` for `pc/web`, so the
  single-file EXE and Linux binary still serve the page.

### Tests

- `pc/test_web.py` drives a real server over loopback: page and asset auth,
  wrong key (`401`), cross-site origin (`403`), input and clamping, requested
  P2, ping/RTT response, rumble delivery and disconnect release. CI runs it.
- All existing PC suites still pass.
- 1.6.2 prints the browser URL as a console QR through the same helper the
  phone pairing QR uses; the saved web PNGs still cover every LAN address.
- 1.6.3 fixes a real-browser-only bug: requiring the key on every asset made
  `style.css` and `app.js` return `401`, because a browser requests them
  without the page's query string. Assets are public code and now load without
  the key; the page and WebSocket still require it. `test_web.py` fetches the
  assets exactly as a browser does.

## Browser pad parity (1.6.4)

The browser page worked, but it was a simpler layout with one theme, a flat
player selector and no screen preview. The Android pad had moved on, and the
two halves should not feel like different products.

### Design

- **One renderer per platform, same model.** The page draws the pad on a single
  canvas using the fractional node layout, geometry, spring press animation and
  theme colours copied from `GamepadView`. The DOM is now only the settings
  sheet, dialogs and the screen PiP.
- **All nine themes, PS/Xbox labels.** The palette table mirrors `Theme.kt`,
  including the light Arctic theme, the true-black AMOLED palette and the
  cross-fade used when switching.
- **Settings parity.** The sheet mirrors `SettingsPanel`: status pill and
  latency graph, CONNECT/RECONNECT/DISCONNECT, player-slot chips, deadzone,
  curve, vibration on/off and strength, and input-rate modes.
- **Layouts in the browser.** Drag to move, pinch to resize, hold to hide.
  Named layouts are stored under `lmgb.layouts` as the same
  `key:fx,fy,scale,hidden` snapshots, with DEFAULT/RESET/SHOW ALL and in-place
  updates when a named layout is active. This is per-browser state, not a
  replacement for the Android `LayoutStore`.
- **Screen preview.** Browsers cannot open the phone's raw TCP video socket, so
  `pc/web_ui.py` gained an authenticated `/screen` WebSocket. The relay connects
  to `127.0.0.1:<video port>`, performs the `LGVQ` handshake, forwards binary
  JPEG frames with a one-frame queue, and reconnects when the client changes
  quality. The page draws them into a draggable canvas PiP with LOW/BALANCED/HIGH
  and small/large sizes.
- **Rate modes are honest.** The phone can send at 250 Hz; a background browser
  tab cannot. ECO and STANDARD are change-only with a heartbeat and TURBO is
  one update per animation frame (about 60 Hz), all documented in the sheet.

### Tests

- `pc/test_web.py` now checks the hello message, the new sheet markup and asset
  content, the screen relay's unavailable/auth paths, and a fake TCP video
  server that verifies quality negotiation, JPEG forwarding and a live quality
  switch.
- A headless DOM/canvas smoke run covers boot, theme and slot cycling, HUD
  settings, a layout drag and save, and the screen toggle without a real browser.
- All existing PC suites still pass.

## Browser full screen (1.6.5)

The rebuilt browser pad still ran inside the browser's chrome. On a phone the
address bar and navigation buttons eat vertical space — exactly the space the
bottom pills and sticks need.

### Design

- **One button in the CONTROL CENTRE.** APPEARANCE gained a **FULL SCREEN**
  row. It calls `document.documentElement.requestFullscreen()` (with the
  WebKit-prefixed fallbacks) and exits with the matching `exitFullscreen()`.
- **State comes from the browser.** `fullscreenchange` and
  `webkitfullscreenchange` drive the label, so the button is correct after
  `Esc`, a system gesture or any browser-initiated exit.
- **No dead controls.** If the API is missing the button is disabled and reads
  **N/A** with a short hint; iPhone Safari is the notable case. A denied
  request restores the label instead of leaving it on ON.
- **Relayout on change.** The canvas pad and the screen preview are re-measured
  after the viewport changes, so controls do not keep their pre-fullscreen
  positions.

### Tests

- `pc/test_web.py` checks that the control is present in the served page and
  that the full-screen handlers are in `app.js`.
- The headless DOM/canvas smoke run boots the page with the new binding and
  exercises the settings sheet without a real browser.

## Browser input wake-up (1.6.6)

### Symptom

The browser pad felt noticeably laggier than the Android app even on the same
Wi-Fi, although both feed the same `Server._submit_input` path and the same
virtual pad. The browser's ~60 Hz send cadence explained part of the gap but
not a delay that could be felt while moving a stick.

### Measurement

`measure_flush.py` timed each browser frame from `WebSocket.send()` to the
moment `Server._flush_inputs()` applied it. Every sample landed at about
**245 ms** (min 224.6, avg 243.6, max 245.6) — suspiciously close to
`SOCKET_TIMEOUT = 0.25`.

### Cause

`Server.run()` blocked in `select([self.sock], ..., 0.25)`, watching only the
phone's UDP socket. Browser frames arrive on the HTTP/WebSocket threads, which
queue the state in `self._pending` and return. Nothing woke the select loop, so
the queued state waited for the next 250 ms timeout or an unrelated phone
packet. The browser UI was effectively flushing at **~4 Hz**, not 60 Hz.

### Fix

- `Server.__init__` creates a non-blocking `socket.socketpair()`.
- `run()` selects on both the UDP socket and the wake socket and drains the
  wake side when it fires.
- `_web_input()` calls `_wake_loop()` after `_submit_input()`.
- `shutdown()` sends a final wake and closes both ends.

Coalescing is preserved: `_submit_input` still overwrites `_pending[token]`,
and one wake-up applies only the newest state. A burst of browser frames still
becomes a single pad update, so this does not add work under load.

### Result

The same measurement now reports **0.3–9.5 ms** (avg about 1.6 ms). The
remaining latency is the browser's own ~60 Hz sampling and main-thread timer
scheduling; the server is no longer the bottleneck.

### Tests

- `pc/test_web.py::test_browser_input_wakes_loop` sends one browser frame after
  the loop has parked in `select()` and asserts the flush arrives in under
  180 ms. Before the fix it waited the full timeout.

## Control Centre tap-through (1.6.7)

### Symptom

Tapping the status pill to open the browser CONTROL CENTRE often did nothing.
Holding the pill for a moment worked, which made it look as if opening the
sheet required a long press.

### Cause

The pill is drawn on the pad canvas, so the sheet opens from the canvas
`pointerup` handler:

```js
if (hudPointer === id) { ...; openSettings(); }
```

`openSettings()` unhides the full-screen backdrop synchronously. The browser
then dispatches the compatibility `click` for the same tap. The sheet is still
translated off-screen at that moment (it slides in over 260 ms), so the click
lands on the backdrop. The backdrop's `click` listener then called
`closeSettings()` — the sheet opened and closed within one gesture.

A long press suppresses the compatibility click, which is why holding appeared
to fix it.

### Fix

Bind the backdrop to `pointerdown` instead of `click`:

```js
scrim.addEventListener("pointerdown", (event) => {
  if (event.target === scrim) closeSettings();
});
```

The `pointerdown` that opened the sheet happened on the canvas while the
backdrop was hidden, so it cannot reach this listener. Only a new gesture can
close the sheet. The close button still works as before.

### Tests

- `pc/test_web.py` asserts the served `app.js` binds the backdrop with
  `pointerdown`, so a later edit cannot quietly restore the click-through.

## Player slot order (1.6.8)

### Symptom

Two reports arrived together: selecting a different **PLAYER SLOT** in the app
or the browser did not change the position in the game, and eight devices did
not work. Choosing **P5** could put the phone on the game's second controller,
and a move to a pad that had never been used produced no input at all.

### Cause

`PadSlot` created its device lazily on first input, and only the slot that won
the request was created:

```python
if ensure is not None:
    ensure.ensure_pad()
```

Games number controllers by the order the OS enumerates them, not by the
server's labels. If P1–P4 had never connected, creating only slot 5 made that
device the *first* controller the game saw. The same shortcut made P2 the
first controller when it was the only phone connected. With several phones the
order depended on whichever packet arrived first, so labels and game positions
drifted apart.

A live move had a second bug: `_register_peer` updated the slot maps and then
returned early from the existing-peer branch, before any pad creation. The
target slot therefore kept `pad is None`. `_flush_inputs` skips a slot without
a device, so every packet after the move was dropped until the page or phone
reconnected.

### Fix

- `_sync_pads()` runs once per main-loop wakeup after slot ownership changes.
  It unplugs pads for empty slots first, then creates pads for occupied slots
  in slot order. The constructor still probes P1 up front so a missing driver
  appears in the banner; while no player is connected, that idle P1 is the only
  pad.
- Slot assignment only sets `_pads_dirty` under the main lock. Device creation
  and removal stay on the main loop, so UDP and WebSocket threads cannot race
  and no driver call blocks discovery, status or ping.
- A dedicated `_pad_lock` serialises the device work and keeps slot order
  deterministic when two players connect at once.
- The existing-peer branch still falls through to the guarded move path, and
  the `is_new` flag replaces the old `ensure is not None and moved_from < 0`
  expression.

Keeping lower pads alive used to stabilise enumeration, but it also meant one
phone moving from P1 to P2 left two gamepads in the OS device list. Active-only
pads remove that ghost controller; a reconnect recreates the pad for the slot
the player actually chose.

### Result

- On Linux, eight connected peers create eight distinct real devices
  (`/dev/input/event18`–`event25` in the test environment), and a live move
  from P1 to P8 unplugs P1 instead of leaving two pads connected.
- Eight simultaneous browser WebSocket clients receive P1–P8 in order.
- Windows still exposes at most four pads to XInput-only games (a Windows API
  limit). Pads 5–8 use the DS4/HID backend for DirectInput/Raw Input games and
  emulators; `--pad ds4` makes all eight DirectInput devices.

### Tests

- `pc/test_multi.py::test_pad_creation_order` replaces the pad factory with a
  fake and asserts that a P5 request replaces the idle P1 probe, leaves P1–P4
  unplugged, and never creates P6–P8.
- `test_requested_slot` now waits for the moved-to pad, sends a button press,
  and checks that the live pad count matches the peer count, so a stale pad or
  a move that leaves `pad is None` fails instead of silently dropping input.

## Player swap consent (1.6.9)

### Symptom

Selecting a pad that another player was already using looked like it worked,
but the display could disagree with the game. The old path treated a busy pad
as a request to move "as soon as it frees up" and retried it on every input
packet. Two players could therefore fight over the same seat, and a player who
had deliberately settled on P2 could be displaced the moment they stopped
pressing buttons.

### Design

Changing pads is a social action, so the other player now has to agree. The
request lives on the PC rather than in either client, for three reasons:

- phones and browser tabs use different transports (UDP and WebSocket) but must
  behave identically;
- the receive and housekeeping loops already run without blocking input, so a
  request can wait for an answer without pausing either pad;
- the PC knows both players' real slots, so a request cannot be applied to a
  seat that changed while the popup was open.

New UDP types keep `VERSION` at 1:

```
type 8  SLOT_REQUEST : header + target pad u8 (1..8)
type 9  SLOT_ASK     : header + request_id u32 + requester pad u8
type 10 SLOT_VOTE    : header + request_id u32 + accept u8
type 11 SLOT_RESULT  : header + request_id u32 + code u8 + pad u8
```

Result codes are `ACCEPTED=1`, `DECLINED=2`, `TIMEOUT=3`, `UNAVAILABLE=4` and
`CANCELLED=5`. An older app ignores the unknown types, and an older app that is
asked cannot answer, so the request expires. That is why protocol compatibility
does not need a version bump.

### Server

- `_begin_swap` runs on the receive thread (UDP) or the WebSocket thread and
  validates that the requester still owns its recorded slot. A free target is
  an immediate `_move_peer_locked`, not a swap. The requester's preferred slot
  is not changed until the answer is `ACCEPTED`.
- Occupied targets get one `SwapRequest` and an ask. The ask is resent every
  **1.5 s** because UDP may drop it; a duplicate request for the same pair
  refreshes the existing ask instead of opening a second popup.
- `_service_swaps` runs from housekeeping, resends asks, expires a request after
  **10 s**, and cancels it when either player disconnects or changes pads. A
  declined pair is put on a **2 s** cooldown so late retries cannot reopen the
  card. Results are sent three times over UDP.
- On accept, `_apply_swap_locked` re-checks both slot indexes and peer
  identities before trading them, then resets both pads so stale game state
  cannot leak across. Mutual simultaneous requests count as consent and swap
  at once.
- Duplicate asks and results are ignored by request id on both clients, and ids
  only grow within a connection, so a delayed older ask or result cannot reopen
  a card or drag a player back to an old pad. Both counters restart with the
  socket, so a restarted PC (whose ids start over) is not mistaken for stale
  traffic.

### Stale-slot protection

After the PC moves a player, the next input datagrams were already written with
the *old* pad number. The old pad is now free, so the normal "move to a free
requested slot" path would immediately move the player back. `Peer.stale_slot`
remembers the pad the server moved the player away from and ignores that exact
request until the client asks for a different slot. A short `move_guard` also
suppresses immediate moves while the result is in flight; this matters most for
browser frames, which can be queued before the result reaches the page. The
old-slot guard expires after `STALE_SLOT_GUARD` (5 s), so an older client that
only speaks input packets can still deliberately move back, while a result on a
LAN has long since arrived.

### Clients

- Android: `Link` sends requests and retries them, surfaces `SlotAsk` and
  `SlotResult`, filters duplicates and has a local timeout. `MainActivity`
  shows a small card at the top of the pad. It has no scrim and dismisses on
  pause; `SettingsPanel` shows the pending slot and line.
- Browser: `{"t":"swap","w":n}`, `{"t":"ask","id":…,"f":from}`,
  `{"t":"vote","id":…,"ok":1|0}` and `{"t":"sr","id":…,"c":code,"n":slot}`.
  The card and actions share the same `pointer-events` rules as the rest of the
  overlay: the card itself ignores touches except its two buttons, so the pad
  underneath still receives play. The tab adopts the accepted slot as both
  `assignedSlot` and its saved preference so its next frame cannot claim the old
  pad.
- Both clients keep the other player's input path untouched: no modal, no input
  lock, no pause.

### Tests

- `pc/test_multi.py::test_swap_accept` asserts the ask arrives, both pads keep
  receiving input while it is open, the swap happens only after `ACCEPT`, and a
  stale input packet naming the old pad does not move the player back.
- `test_swap_decline` checks the decline result and that a retry during the
  cooldown does not reopen the request. `test_swap_cancel` withdraws an ask and
  asserts the target gets `CANCELLED`, nobody moves, and the pair can ask again
  immediately. `test_swap_timeout` shortens the timeout and asserts nobody
  moves. `test_free_slot_request` covers the immediate-move path and stale
  input.
- `pc/test_web.py::test_swap` drives two WebSocket tabs through ask, input while
  pending, accept with both results, a cancellation via `w:0`, and a subsequent
  decline.

## Animated buttons (1.6.10)

The nine palettes already changed every colour; they now change how a press
feels too. A palette carries a `motion` name, and a small table maps it to a
style, duration and spread. The pad keeps one `ripple` progress per node and
draws the effect from the existing animation loop, so the work fits the
render-only-when-something-changes design instead of adding a second idle
timeline.

| Theme | Motion | What is drawn |
|---|---|---|
| Neon | `pulse` | a clean expanding ring |
| Midnight | `wave` | an expanding arc with a trailing inner arc |
| Violet | `halo` | a soft radial bloom with an edge ring |
| Crimson | `shock` | a sharp double ring with four short spokes |
| Solar | `burst` | eight rays shooting outward |
| Retro | `step` | a square that grows in four quantised steps |
| Arctic | `ripple` | three staggered concentric rings |
| Mono | `line` | a precise underline with end caps |
| AMOLED | `void` | one hairline ring that snaps outward into the black |

### Where the ripple starts

- Browser: `hold()` starts a ripple only on the rising edge of a press, so a
  finger that stays down does not retrigger it; `moveDpad()` does the same when
  a direction becomes active. The ripple advances in `stepAnimations()` and is
  drawn behind the face/pill body and outside the d-pad arms.
- Android: the same rising-edge points live in `grab`, `dragNode`, `rollFace`
  and `moveDpad`. Ripples advance in `GamepadView.stepAnimations()` before the
  early `continue` that parks a settled press spring.

Sticks deliberately have no ripple: they are drag controls, and the existing
active-ring already shows that a thumb owns them. Pills spring back through
`pressT`. 1.6.11 fixed the d-pad: it previously read the node's `pressT`, which
is never set for a d-pad direction, so every arm sat at a fixed glow and
snapped off on release. Each of the four arms now owns a `pressT`-style spring
(`armT`/`armVel` in the browser, `armT`/`armVel` arrays on Android), so arrows
ease in and out independently and touch plus keyboard state can share the same
visual.

## AMOLED and d-pad motion (1.6.11)

**AMOLED** is the ninth palette: `#000000` for `bgTop`/`bgMid`/`bgBottom`,
near-black surfaces, and amber/coral controls. OLED/AMOLED panels switch a
black pixel off completely, so this palette reduces panel power compared with
the near-black themes; LCDs still light the backlight and see no saving.

Two details keep the black real:

- **No decorative glow.** The renderer adds a radial accent glow at the top of
  the pad in every other theme. AMOLED carries `pitchBlack = true` and
  `glow = 0`; the browser skips the gradient and `rebuildShaders()` leaves the
  Android `glowShader` null. `glow` blends numerically during the 300 ms theme
  cross-fade, so the glow fades out instead of popping at the halfway point.
- **A motion of its own.** `void` uses a 300 ms hairline ring (spread 1.30),
  drawn on the pad and mirrored by the `ui-void` keyframe on browser buttons.
  That keeps the one-motion-per-theme rule for the ninth palette.


### Toggle and reduced motion

`motion` defaults to on, but the browser reads
`prefers-reduced-motion: reduce` and the stored `lmgb.motion` value defaults to
off when it matches. The Android sheet stores `PrefsKeys.MOTION`; the browser
CONTROL CENTRE stores `lmgb.motion` and toggles `html.no-motion`. Turned off,
both clients stop advancing and drawing ripples immediately; the browser also
drops the `.press-anim` CSS class and disables its button transitions. An
explicit toggle always wins, so a user who asks for motion still gets it.

### Compatibility

No protocol, packet or transport changes. The browser still uses local files
only; the CSS adds no remote font or CDN. Existing layouts, themes and saved
settings keep working because `motion` has a default (`pulse`) and unknown
values fall back to it.

## Advertised address (1.6.12)

The browser pad listens on every interface, so a network change never stopped
the server from accepting connections. What broke was the *advertised* address:
`_print_banner()` drew the Web pad URL and the QR images once, at startup, and
nothing refreshed them afterwards.

The symptom read as a browser bug: the page timed out in every browser, on the
phone and on the PC, while `http://127.0.0.1:9878/?k=...` answered 200, served
every asset and accepted WebSocket input. The PC had simply moved from
`192.168.0.x` to `192.168.31.x`; the console and the Desktop QR still named the
old address, and neither device could route to it.

`_refresh_offer_addresses()` now reports whether the address set changed instead
of discarding the comparison. The status thread, which already re-reads
`local_ips()` every ten seconds, calls `_announce_network_change()` when it did.
That prints the new `PC IP` / `Web pad` lines and re-draws the pairing codes
through `_print_qr_codes()`, extracted from `_print_banner()` so both paths share
one implementation. Sockets and discovery are untouched: only the advertised
address is refreshed.

### Tests

`pc/test_web.py` still passes. A local harness stubs `local_ips()` to return
`192.168.0.102` and then `192.168.31.23`: the first refresh reports no change,
the second reports a change, the announcement prints the new URL and drops the
old one, and the startup banner keeps its previous output.

---

## Bluetooth HID rewrite (1.6.13)

> The automatic registration/reconnect behaviour described in this section was
> replaced in 1.7.0 with the explicit host selection described below. It is kept
> here as the history of the HID rewrite.

The old Bluetooth support was two unrelated systems that shared a permission
prompt. One was a **Personal Area Network**: the PC joined the phone's `bnep*`
network and the normal UDP client ran over it. It worked, but it needed a buried
tethering toggle on the phone, a "Join a Personal Area Network" command on the
PC, and it saturated at ~3 Mbps, so screen preview had to be turned off. The
other was a **phone-to-phone HID gamepad** that had to be started by hand from
the settings sheet every time.

1.6.13 removes the PAN path completely: `Transport.BLUETOOTH`, the `bnep*`
classification, the BT readiness dot, the PAN address probe, the tethering card
and `BluetoothPairing.kt` are gone. Wi-Fi and USB keep the same server and the
same UDP protocol. The Bluetooth permission and discoverability helpers moved
into `BluetoothHidSupport.kt`, which now only covers HID: adapter state, the
Android 12+ *Nearby devices* runtime permissions, a bonded-host check and the
system discoverable prompt.

`BluetoothHidGamepad.kt` was rewritten around "pair once, then it just works".

- **Automatic registration.** `MainActivity.ensureBluetoothGamepad()` runs on
  every `onResume()`. It checks for an adapter, the runtime permission and
  Bluetooth being on, then registers the HID profile. There is no START/STOP
  button. Leaving the app sends one neutral report and parks the report ticker,
  but keeps the profile registered so a bonded host can reconnect.
- **Automatic reconnect.** After registration, and after any disconnect, the
  gamepad pages bonded `COMPUTER` and `PHONE` devices, newest-known first. A
  short backoff (1.2 s, 2.4 s, … capped at 10 s) stops after six attempts; a
  paired host that is switched on later still connects because the host pages
  the phone.
- **New report layout.** The report is nine bytes, no report ID:
  `buttons lo, buttons hi, hat, X, Y, Rx, Ry, Z, Rz`. The descriptor exposes 16
  buttons and an 8-way hat switch instead of four extra button bits, so
  DirectInput games see a real d-pad. Sticks are signed 8-bit; L2/R2 are analog
  `Z`/`Rz` (0–255) as well as buttons 7/8. `Y` and `Ry` are negated from the
  app's wire convention so pushing up moves up on the host.
- **Neutral on connect.** A new host can otherwise inherit the last pressed
  button from a previous gamepad, so both `onGetReport` and the first tick after
  `STATE_CONNECTED` send the centred report.

The PS button is still deliberately absent from `hidButtons()`: Windows and
Android treat HID button 13 as *Home* / *Guide* and would leave the game. The
settings card is now "BLUETOOTH GAMEPAD": a live status line, **BLUETOOTH
SETTINGS**, **MAKE DISCOVERABLE** and, only while the Android 12+ permission is
missing, **ALLOW NEARBY DEVICES**. The old manual START/STOP card and the PAN
pairing card were removed.

### Verification

`:app:compileDebugKotlin` passes (only the pre-existing Camera1 deprecation
warnings). A full `:app:assembleDebug` was run after the version bump. The
remaining `grep -ri "bluetooth|PAN|bnep|tether"` hits are either Wi-Fi/USB
tethering (still real) or the new HID documentation.

## Premium controller modes (1.7.0, superseded)

> Kept for release history only. These modes and their layouts were removed in
> the current build; the single-layout design is described in **Single-layout
> gyro and swipe aim** at the end of this document. Everything below is written
> in past tense even where a sentence describes code that no longer exists.

1.7.0 turned the single gamepad canvas into three purpose-built experiences
while leaving every wire format alone. The design constraint throughout was
that the PC never had to learn a new protocol: all three modes published
the same `PadState` through `Link`, so UDP on 9876, the TCP video stream on
9877 and the 9-byte HID report are byte-for-byte compatible with 1.6.13.

### Mode-specific mappings

Each old `ControllerMode` mapped its controls onto the **same** `Proto` bits and
axes rather than inventing new ones:

| Mode | Control | Wire |
| --- | --- | --- |
| Racing | steering (touch or gyro) | left X |
| Racing | gas / brake | analog R2 / L2 |
| Racing | nitro / handbrake | R1 / L1 |
| Racing | gear + / gear − / camera / reset | TRI / CROSS / SQR / CIR |
| Racing | pause / view | START / SELECT |
| FPS | camera pad / gyro aim | right X/Y |
| FPS | fire / aim | analog R2 / L2 |
| FPS | reload / jump / crouch / swap | SQR / CROSS / CIR / TRI |
| FPS | sprint / pause | L3 / START |

`MotionInput` re-registered only when the *set* of required sensors changed, so
switching between tilt steering and gyro aim did not churn the sensor
listeners. It centred on the first sample and also exposed an explicit
`calibrate()` for the Racing calibration action. Both handlers cleared their
registration flags on `stop()`.

### Theme system

The ten palettes now carry more than colours: `border` scales stroke weight,
`shadow` scales every glow alpha (AMOLED sets it to 0 for a flat look),
`tracking` scales letter spacing on all tracked labels, and `backdrop` selects
one of `grid`, `scan`, `speed`, `frost`, `glow` or `none`. Face-button colours
are **fixed** per family (`Iconic`) and are never derived from the palette, so
A/B/X/Y and Cross/Circle/Square/Triangle stay recognisable in every theme.

`previewTheme()` deliberately does **not** write `PrefsKeys.THEME`; it opens a
dedicated canvas dialog and commits only when APPLY is tapped. The preview
overlay is lifted above the settings sheet with an elevation greater than the
sheet's 18 dp — without that, the right half of APPLY sits under the sheet in
landscape and taps there are swallowed.

### Layouts

`LayoutStore` scoped named layouts per mode in 1.7.0. A node is only marked
customized when it is actually moved, resized or hidden, so loading a
default-position layout does not break face-button spacing. Live prefs
(`pad_alpha`, `face_spacing`) stayed global; geometry was per mode. The current
build uses one Gamepad layout instead (see the final section).

### Bluetooth HID descriptor fix

The 1.6.13 report descriptor declared `Usage Minimum (1) / Usage Maximum (16)`
for the button collection. That is fine for Windows DirectInput and Android,
but Linux maps generic HID button *N* to `BTN_GAMEPAD + N - 1`, i.e.
`3 → BTN_C`, `4 → BTN_X`, `5 → BTN_Y`, `7 → BTN_TL`. Because the report packs
bits as `A, B, X, Y, LB, RB, LT, RT, Back, Start, LS, RS`, this put Square on
`BTN_C`, Triangle on `BTN_X`, L1 on `BTN_Y`, R1 on `BTN_Z`, L2/R2 on
`BTN_TL`/`BTN_TR`, Back/Start on `BTN_TL2`/`BTN_TR2` and L3/R3 on
`BTN_SELECT`/`BTN_START`. Games reading the standard gamepad codes therefore
saw the wrong controls. The descriptor now lists all 16 usages explicitly in
report-bit order (`1, 2, 4, 5, 7, 8, 9, 10, 11, 12, 14, 15, 3, 6, 13, 16`), so
every host agrees on which bit is which button. The report layout itself is
untouched. Note that BlueZ caches the descriptor for a bond; an existing host
must forget/re-pair the phone to pick up the new one.

### Explicit Bluetooth host selection (1.7.0)

The old "connect on every resume" flow was too eager: simply opening the app
could attach the phone to whichever paired host happened to be nearby. It is
gone. `MainActivity.onResume()` no longer calls `ensureBluetoothGamepad()`;
the HID profile is not registered and no host is paged until the user taps
**SELECT HOST** in the Bluetooth card. That callback was replaced by
`connectBluetoothHost(address)`, which checks adapter state and the Nearby
devices permission, remembers the picked address across the permission prompt,
and calls `BluetoothHidGamepad.connect(address)`.

`BluetoothHidGamepad.connect()` starts the profile only if it is not running,
then hands the address to `Api28.connect()`. The old `connectBonded()` loop and
its backoff timer were removed: every host call is now a single `hid.connect()`
to the address the user chose. `disconnect()` drops only that host and leaves
the profile ready for another pick, while `stop()` still unregisters on app
destruction. There is no blanket reconnect on disconnect, on app resume, or on
discoverability.

The settings card now has **SELECT HOST** and **DISCONNECT** above the existing
**BLUETOOTH SETTINGS** and **MAKE DISCOVERABLE** actions. SELECT HOST opens a
themed, above-sheet picker listing only bonded `COMPUTER`/`PHONE` devices by
name and address suffix; with no bonded host it offers to open Bluetooth
settings instead. The picker is read-only until a row is tapped, so it cannot
cause a connection by itself. `BluetoothHidSupport.hasBondedHost()` and the
`bt_pair_prompted` preference were removed because the first-launch prompt is
no longer automatic.

### Verification

`:app:assembleDebug` passes. On a physical SM_S928B the explicit flow was
checked after a fresh install: launching the app left `archlinux` disconnected;
SELECT HOST listed the bonded computer and tapped once to connect it; the HID
input node appeared on the host; DISCONNECT removed that node while leaving the
phone's unrelated calls/audio profiles connected (per the earlier decision to
leave those alone). The 9-byte report and button descriptor are unchanged from
the mapping verified in the previous section.

On a physical SM_S928B, UDP output was decoded
for every mapped control in the three released modes: manual steering ~32719 on left X,
gas/brake analog L2/R2 at 242, all Racing buttons, FPS camera swipe on right
X with decay to zero, fire/aim analog triggers, face actions, sprint and pause.
Theme preview CANCEL/APPLY, all settings cards, mode chips and the studio card
were verified through UI dumps; APPLY was re-tested at the previously occluded
coordinate after the elevation fix.

## 60 fps screen preview (1.7.0)

The old stream capped at 30 fps and gave each quality profile a different rate,
so HIGH forced a 25 fps capture on every viewer and BALANCED sat at 20. The
phone's PiP is small, and the user asked for smoothness over sharpness, so all
three profiles now share one 60 fps cadence and differ only in width and JPEG
quality (LOW 300 px / q30, BALANCED 480 px / q42, HIGH 600 px / q52). `--video-fps`
is capped at 60; a higher request would only make the server encode frames the
phone cannot display.

Three changes were needed to actually hit the cadence:

- **Fixed deadlines instead of elapsed-time sleeps.** Sleeping `interval - elapsed`
  accumulated scheduler slack and turned 60 fps into ~55 on Linux. The capture
  loop now sleeps until 2 ms before the next slot, spins the last 2 ms, and
  skips forward to a future slot after a stall so it never bursts stale frames.
- **BOX downscaling.** Measured on a 1920x1080 source, BOX cost ~9 ms versus
  ~15 ms for BILINEAR at BALANCED width — the difference between a steady 60 and
  a jittery 55. The capture thread also calls the same priority raise as the UDP
  loop so screen capture cannot starve input.
- **Bitmap reuse on Android.** A bounds pass selects a same-sized bitmap the
  main thread has already drawn, so a 60 fps stream no longer allocates roughly
  40 MB/s of short-lived bitmaps and invites GC jank. The FPS badge is exposed
  through `contentDescription` and resets when the link drops, so a frozen last
  frame cannot keep reporting a stale rate.

`VideoServer.error` is now cleared on the next successful capture; previously a
single transient failure permanently disabled the browser `/screen` endpoint.

### Verification

`python test_video.py`, `python test_capture.py` and `python test_web.py` pass.
With a synthetic 1920x1080 capture the steady-state server measured
**59.86 fps** over 3 s at BALANCED (480 px / q42). On this development PC the
real backend is Wayland `grim`, which launches a subprocess per frame and costs
~180 ms/frame; a phone connected here correctly reported ~5 fps. That is a
capture-backend limit, not a pacing limit — Windows/X11 use in-process `mss`
and follow the measured path. See LIMITATIONS.md.

## Single-layout gyro, swipe and mouse aim (2.0.0)

The three-mode experiment made the common case harder: a user who wanted gyro
steering in a racing game and gyro aim in a shooter had to swap experiences and
maintain separate layouts. The runtime cannot identify the foreground game, so
the modes were removed rather than pretending to auto-detect one.

The remaining Gamepad layout publishes both motion streams at once from one
setting:

| Input | Wire | Behaviour |
| --- | --- | --- |
| Tilt | left X | Overrides the left stick only while the calibrated tilt is outside the dead zone; level returns control to the stick. |
| Gyro rotation | right X/Y | Adds to right-stick aim and decays to centre; works with or without the aim pad. Each axis can be reversed independently with the revert options. |
| Aim pad (BGMI) | right X/Y | Replaces the right stick and R3 when enabled. Relative swipes add a decaying camera impulse. |
| Aim pad (mouse) | right X/Y | Same replacement, but finger speed becomes a right-axis velocity that stops with the finger. |

The pad's own feedback is a 16-point normalised streak. New points are added
only after ~4 % of the pad width of travel, so a slow drag does not flood the
history. In BGMI mode the contact dot follows those points through a 70 ms
exponential ease; after release the target returns over 150 ms while the streak
thins and fades over 320/420 ms. Mouse mode uses 26/70/220 ms timings and a
cursor marker so the pad feels immediate. Points are stored in pad-normalised
coordinates, so rotation and layout edits do not distort them. The streak is
now drawn as joined quadratic pieces whose width and alpha come from each
point's actual age, not just its position in the ring buffer, so old tail
sections fade smoothly while the head stays bright. The old crosshair and
alignment grid were removed in favour of one quiet centre dot; the pad's fill,
border and glow all resolve through the active theme, including its border
weight and shadow strength.

Touch and gyro aim are kept in separate source values so they retain their own
decay time constants before being summed into the published right axes. BGMI
swipes keep the original ~100 ms glide; gyro aim keeps the same decay in both
modes. Mouse aim samples finger velocity (`dx/dt`, normalised by pad width),
smoothes it over 26 ms, and decays quickly once motion stops. The velocity gain
is deliberately high so a few-hundred-pixel-per-second sweep reaches a useful
right-stick deflection, and the active decay is held for 120 ms after the last
motion sample so a game does not miss a short aim stroke. No synthetic mouse
report or absolute pointer position is involved: a game still sees a right
stick whose deflection is proportional to how fast the finger is moving, which
is how relative game-mouse aim maps onto a controller input.

The two revert options are applied at the source in `handleGyro()`: the X option
negates yaw and the Y option negates pitch before the gain is applied. They are
independent and persisted separately, so reversing only an unwanted axis does
not disturb the other one.

`publish()` picks the right-stick source explicitly. With the aim pad enabled
there is no physical right stick, so the combined aim impulse is the whole
right-axis output. Otherwise gyro aim is added to the stick and clamped, then
fades away, so a normal gamepad still behaves like one when the phone is still.
The `Proto` record, UDP port 9876, video TCP port 9877 and the 9-byte HID report
are untouched.

`ControllerMode.kt` was deleted. `LayoutStore` now uses the original
`layout`/`layout_active`/`layouts` keys directly; stale per-mode keys are simply
ignored. `applyLayout()` maps a saved `rs` entry onto the new `touchpad` key when
the swipe pad is switched on, and back again when it is switched off, without
carrying over a hidden flag. This keeps a customised right-side placement across
the toggle.

`MotionInput` now registers the accelerometer only for tilt steering and the
gyroscope only for gyro aim. The accelerometer is the drift-free steering
source; the gyroscope supplies angular deltas. Both can be registered together
on the one layout.

### Verification

`:app:lintDebug` and `:app:assembleDebug` pass offline. The PC protocol tests
(`test_capture.py`, `test_web.py`, `test_multi.py`, `test_latency.py` and
`test_linux_pad.py`) still pass. The PC server also received reliability fixes
in this pass; the wire protocol did not change.

On the connected SM_S928B, the new `touchpad_mouse` preference persisted and the
settings toggle was reachable. With the pad enabled and a 200 px swipe over
500 ms, UDP input packets showed BGMI mode peaking at `rx=17932` and settling by
~1.17 s, while mouse mode peaked at `rx=4991` and returned to zero by ~0.73 s.
That matches the design: BGMI accumulates swipe distance, mouse mode publishes
finger speed and stops promptly. BGMI swipe and gyro tuning were left unchanged
when mouse mode is off.

## Downloads site and one connection card (2.0.0)

The project needed one public place to send people who ask where the APK and PC
server are. `docs/index.html` is a dependency-free static page: download cards
point at the existing release assets, the setup guides are reproduced in short
form on the page, and each section links to the longer Markdown guide in the
repository. It deliberately does **not** host the browser pad. That pad has to be
served by the player's own PC so the WebSocket stays on the local network; a
public HTTPS page cannot open `ws://PC-IP:9878`, and relaying input through a
website would add latency and a new trust boundary.

Inside the app, `STATUS` and `LIVE LINK DASHBOARD` were two cards showing the
same `link.rttHistory()`. They are now one `CONNECTION STATUS` card with one
graph and one compact PATH/RTT/LOSS/VIDEO block. The connection settings card is
still separate because it contains fields and chips, not live readouts.

The battery-saver switch is deliberately not a "hide the connection" switch. It
pauses the RTT graph and detailed stat refresh and slows the settings poll from
500 ms to 1.2 s, but the status dot, transport state, scan, connect, reconnect and
disconnect controls stay visible and live. The preference is persisted under
`battery_saver_live_stats`.

Connection Doctor's first step no longer duplicates download instructions or a
direct release button. It keeps the three-step connect flow and offers one
**OPEN WEBSITE** button, where the APK, PC server and full guides live. The
button uses `ACTION_VIEW` with a `Uri`, wrapped so a device without a browser
shows a toast instead of crashing.

## Plain gamepad on first launch (2.0.1)

`GYRO_STEER` and `GYRO_AIM` used to default to `true`, which meant a fresh
install immediately registered motion sensors and could move the stick or aim
from phone movement. The first launch should behave like the ordinary gamepad
shown on the pad: sticks, d-pad, shoulders, triggers and face buttons, with the
aim touchpad still off.

Both preference defaults are now `false`, and `GameProfileCodec` uses the same
fallbacks when decoding an older profile that lacks those fields. Users who
already enabled either switch keep their saved values; only first-run state and
legacy missing fields change. Haptics, animated button feedback, editor guides
and the small screen-preview size keep their existing defaults because they do
not inject motion input.

## Launcher icon and blue-glass logo (2.0.2)

The manifest referenced `@mipmap/ic_launcher`, but the resource existed only as
a vector XML in `mipmap-anydpi`; AAPT2 moved it to `mipmap-anydpi-v21` at build
time. Launchers that ask the package manager for a bitmap launcher icon then
found no density-specific PNG and showed a default or blank icon.

The legacy vector is removed and replaced with real PNG density mipmaps
(mdpi 48px through xxxhdpi 192px) plus matching round icons; the manifest now
sets `android:roundIcon`. The API 26+ adaptive icon keeps its background color,
foreground and monochrome layers, all redrawn in the cobalt glass palette. The
website favicon, header mark, theme color and glow use the same palette. No
gamepad behavior, ports or HID report format changed.

## Real blue icon instead of a themed silhouette (2.0.3)

The 2.0.2 adaptive icon had background, foreground and monochrome layers, but
Samsung's launcher tinted it to a monochrome blue-gray glyph, hiding the cobalt
glass artwork. Removing the `<monochrome>` layer did not change the result, so
the adaptive icon entry itself was removed. The launcher now picks the density
PNG mipmaps (`ic_launcher.png`, `ic_launcher_round.png`), which render the full
logo, exactly as on launchers without adaptive-icon support. The unused
monochrome drawable and launcher background color were removed.

Verified on `RZCX10EAECJ`: Settings → App info and the app drawer show the blue
icon instead of the tinted silhouette. No gamepad behavior changed.

## iPhone browser pad (2.1.0)

The browser pad was originally added so an iPhone without the APK could join,
but the supported surface was mostly implicit. iOS-specific handling stopped at
a full-screen `N/A` hint and skipping vibration, while the docs recommended
Home Screen without declaring it.

The pad page now declares `apple-mobile-web-app-capable` so **Add to Home
Screen** really launches a standalone app. The canvas is inset by the CSS safe
-area variables, which keeps both the drawn controls and the status pill out of
the notch and home indicator; the screen preview uses the same insets when it
is clamped. A coarse-pointer media query raises tap targets to 44 px and the
dialog input to 16 px, which avoids iOS focus zoom. `-webkit-touch-callout`
stops the long-press edit gesture from becoming a native callout, and a
`pointercancel` (common when iOS interrupts a touch) no longer opens CONTROL
CENTRE. Safari releases without Pointer Events still get a touch-event fallback
for the pad, and the preview's `blob:` image fallback is now allowed by CSP.

Gyro aim and tilt steering stay Android-only. iOS gates motion sensors behind a
tap-to-grant permission and a secure context, but this page is deliberately
served over plain LAN HTTP so it can open the server's local `ws://` socket;
adding a TLS mode would break that design. The documentation now states the
iOS version floor, the unsupported features and the Home Screen workflow.
Optional HTTPS/WSS was added later; see the 2.2.8 offline note above.

Verified with `pc/test_web.py` and the full PC suite; no actual iPhone was
available in this environment, so on-device Safari behavior remains untested.

## General app polish (2.1.0)

Setup was the biggest source of support guesses: a fresh install showed a Wi-Fi
card, then Connection Doctor, then nothing explained USB, Bluetooth HID or the
browser pad. The new first-run guide asks which path the user wants once and
shows only those steps. Finishing it marks onboarding complete, so it does not
stack three overlays on a new install; **SETUP** in the settings header replays
it. Nothing is auto-selected or auto-connected — forcing a transport or opening
the QR scanner remains an explicit tap.

Connection Doctor previously displayed cached readiness and link state. It now
also has **RUN CHECK**, a short background probe of the paired host's TCP video
and web ports using the same bound local interface as the UDP link. The result
is information rather than a gate: the web port is optional and UDP input can
work while a TCP probe fails under a strict firewall. The one **OPEN WEBSITE**
button and its safe `ACTION_VIEW` intent are unchanged.

Profiles already had a manual save/apply/delete flow. **COPY** duplicates a
named snapshot under a free name, **EXPORT** copies a JSON array to the
clipboard and **IMPORT** merges entries whose names do not already exist. That
makes backups possible without introducing game detection, auto-switching or
host/port settings in a profile. Import validates every entry through the same
codec used for saved profiles and skips malformed, out-of-range or duplicate
items.

There was no settings schema version. A wrong-typed value in the `vpad`
preferences file could throw inside `getBoolean`/`getInt` during `onCreate` and
leave a blank app. `SettingsGuard` now normalises every preference on launch:
booleans, clamped numeric ranges, canonical theme/face/transport/rate ids and
profile JSON are repaired in place, while the identity token, layouts, valid
preferences and profiles are preserved. It is deliberately conservative — no
wipe, no reset of motion defaults for existing installs.

The per-card `?` help already explained each settings card. A bundled Help
centre adds local, offline topic cards reachable from the settings header and
Connection Doctor, covering the paths that are not a settings card (first-run
setup, Web pad on iPhone, Bluetooth HID safety and the live check). New buttons
also carry `contentDescription` for screen readers. No help content fetches
from the website.

A five-tab Control Centre was tried first and rejected during on-device review
because the tiny tab row looked cramped on a landscape phone. It was replaced
with five collapsible category headers in the same single scroll. All cards are
still created once when the panel opens — only their bodies are hidden — so
live sliders, the RTT graph and callbacks keep working. One category is open at
a time, tapping the open header collapses everything, and the choice is stored
as a clamped `settings_section` preference. This keeps the search cost low
without changing any settings behavior.

The same review preferred a calmer look over more controls. Category rows now
share a fixed height and carry only two extra signals: a live `LINK UP` badge on
LINK and `HID` / `READY` on BLUETOOTH, plus a thin accent rail on the open
group. Card copy and action buttons gained a little line spacing and size; no
cards moved between sections and no tab row returned. Section restyling is
signature-guarded so the 500 ms link ticker does not rebuild drawables on every
frame.

The Bluetooth picker had a real gap: the help promised PCs *or TVs*, but the
bonded-device filter only accepted the COMPUTER and PHONE major classes. AUDIO_VIDEO
devices are now accepted unless their specific class is a headset, headphones,
speaker, microphone or car audio, so a TV or monitor can be a host without
headsets cluttering the list. The address of a host that actually reaches
`STATE_CONNECTED` is stored only to sort the manual picker and print `LAST USED`;
nothing reads it on launch and there is no reconnect attempt. Adapter and
permission state are surfaced in the card before a pick is attempted, and
`onVirtualCableUnplug` plus HID unregistration now clear pending state and say
what happened. The 9-byte report, report descriptor, explicit host choice and
server-less HID-only design are unchanged.

A bonded classic Bluetooth link is shared by all the profiles that device
supports, so an audio-capable PC/TV can bring A2DP/HFP up when the HID link
comes up. That is Android's connection policy, not this app requesting audio:
`BluetoothA2dp`/`BluetoothHeadset` expose no public connect, disconnect or
policy setter to a normal app, and the hidden `setConnectionPolicy` APIs are
privileged and blocked by modern non-SDK restrictions. Reflection would be a
fragile, high-risk way to touch an unrelated profile. The honest fix is a user
action in Android's own device settings, so the connected state now swaps
**MAKE DISCOVERABLE** for **HOST AUDIO SETTINGS** and prints a short reminder.
`BluetoothHidSupport.openHostSettings()` tries the standard AOSP device-details
deep link with the connected address and falls back to the normal Bluetooth
page for skins that do not publish that screen. No profile is toggled by the
app, no new preference is written, and the HID-only design stays intact.

All Kotlin sources compile for debug and release, lint and unit-test gates
pass, and both APKs pass archive integrity checks. The rebuilt debug APK was
installed on a connected phone; the collapsible headers, live badges and
Bluetooth card render without a crash.

## iPhone follow-ups (2.1.0)

The Home Screen pass declared standalone mode and fixed the layout, but left two
practical problems. A shortcut keeps its original URL, including the per-run
browser key, so it became a `401` the next time the PC server started. And the
page treated the missing Vibration API as "no feedback at all" on iOS.

`--web-key-file PATH` now creates a key on first use and reuses it on later
runs. It is opt-in: the default stays a fresh random key for each run, and an
explicit `--web-key` still takes precedence. The file is created with 0600
permissions where POSIX allows it, because the key is the whole access control
for the local page. A missing, unreadable or malformed file warns and falls back
to a random key rather than taking the server down; a corrupt file is replaced.
`--list-ip` exits before touching the file, so a diagnostic call has no side
effect. `pc/test_web.py` covers creation, reuse, repair and that early exit.

Rumble now has a **SOUND CUE FALLBACK** toggle next to the existing haptics
settings. It only runs where `navigator.vibrate` is absent, so Android browsers
still use the real motor and nobody gets both. The Web Audio context is created
on the first tap or key press (Safari's autoplay rule), and the tone's length,
pitch and gain follow the scaled rumble strength with the same 80 ms throttle
as vibration. It is a quiet cue, not a ringtone, and defaults on.

iOS also freezes WebSockets when a phone sleeps without always delivering a
`close` event. The page already reset held inputs on `visibilitychange`; it now
also watches `pageshow` and `online`, and forces a fresh socket if the last
ping reply is more than 12 seconds old. A still-open but dead socket no longer
leaves the pad stuck at CONNECTING.

No wire format, pad backend or server transport changed. All settings remain
per-browser `localStorage` entries with sensible defaults, so older saved
prefs and older servers still work. `pc/test_web.py` passes in full; no
physical iPhone was available here, so on-device Safari behaviour remains a
manual check.

## Control Centre redesign (2.1.0)

The previous pass solved *finding* a setting with collapsible categories. It did
not solve *distance*: changing slot, then stick feel, then theme still meant
collapse, reopen, and scroll back up. The category hint ate vertical space and
every card carried the same explanatory paragraph.

The browser pad keeps a pinned six-tile command dock and a five-button category
rail. The tiles are shortcuts, not clones: `CONNECT` performs the existing
connect button's click, and the others select the owning group then scroll to
its card. Every real control still exists once, so the live callbacks, RTT
graph and profile logic are untouched. Scroll offsets are kept per group in
memory (and in `localStorage` on the web), so switching away and back returns
to the same row instead of the top.

Android went further after on-device feedback. A separate dock, a section
header stack and a two-column card grid still used more than half the landscape
screen before any setting appeared. The final Android sheet has only a compact
header (title plus SETUP, help and close), then one six-chip tab row:
LINK, PAD, BT, STYLE, GAMES and DENSE. There are no per-section headers and no
dock; the tab row already names the category, so the body starts with one quiet
caption and then the cards. Cards use a single roomy column. Wide browser
windows still get two columns because they have the space.

**DENSE** hides views tagged `hint` on Android and `.note` paragraphs on the
web, and tightens card padding. On Android it is the last chip in the tab row,
highlighted when active; CONNECT is left in the status card where the real
connection buttons live. Labels, sliders, chips and buttons stay visible.

`PrefsKeys.SETTINGS_DENSE` and `SettingsGuard` are additive: an absent key is
false, and a wrong-typed value is repaired like every other boolean. Older
saved section selections still work. `pc/test_web.py` now asserts the dock,
rail, grouping and dense markers in all three web assets.

The same pass also refreshed the theme layer. `Motions` durations and spread
were tuned on both platforms, then each press motif got a second gesture:
a soft inner ring on pulse, counter-rotating arcs on wave and halo, rotating
spokes on shock and burst, angular ticks on void and a mirrored underline on
line. On Android the sheet and cards use subtle vertical theme gradients, the
active section rail is rounded, tab chips compress on touch and a newly
selected section fades in. On the web the sheet picks up the theme gradient and
accent sheen, active tabs glow, theme swatches breathe with a moving highlight,
and a group entrance animation restarts only on the visible wrapper so mounted
controls and scroll memory survive. Web keyframes now read their duration from
the same `MOTIONS` table as the canvas, so the two stay in step. OFF still
removes every flourish on both platforms.

During the device pass, the first `GridLayout` dock spec threw
`IllegalArgumentException: row indices (start + span) mustn't exceed the row
count` on Android 17 when the sheet opened. The dock and the landscape card
grid were removed completely in favour of weighted `LinearLayout` rows, which
also fixed the cramped phone layout.

Verification: `pc/test_web.py`, `test_multi.py`, `test_latency.py` and
`test_capture.py` pass, all PC Python files compile, and `node --check` accepts
`app.js`. A writable SDK was installed at `/home/meigo/android-sdk`, and
`:app:assembleDebug` now succeeds; the debug APK was installed and launched on
a connected SM-S928B, with the Control Centre open and no crash in logcat.

## Party slots (2.1.0)

The slot system already had the right primitive for guests: a new peer that
arrives with `want_slot=0` takes the first free `PadSlot`. Guest QR join therefore
adds no new input wire format. `qr_payload(..., auto=True)` appends `a=1`, the
scanner returns that flag, and `MainActivity` forces AUTO before retargeting the
link. The browser variant uses `&auto=1` and only overrides the in-memory pref,
so a shared Home Screen tab does not silently lose its usual slot. An accepted
swap updates only the live seat in that tab; it deliberately skips the preference
write so the guest code stays temporary.

Party lock is the complement: it stops *moving* players, not *joining* or
*playing*. At 2.1.0 the first registered peer was designated host without a new
handshake (later changed so the P1 slot owns the role — see below);
type 12 carries the host's lock bit over UDP, and the browser uses
`{"t":"lock","on":...}`. Enforcement sits at the three existing seat-change
choke points — the live `want_slot` move branch, `_begin_swap` and `_resolve_swap`
— so no pad-update path was touched. A locked guest gets `SLOT_UNAVAILABLE`
immediately, which also clears any pending swap card instead of waiting for a
timeout. The two extra PONG bytes report lock/role to older apps harmlessly
because they stop reading after the slot byte. `_begin_swap` re-checks the lock
inside the section that actually inserts the swap, so a host lock landing
between the first check and insertion cannot slip a seat change through. Locking
also cancels the target's Accept prompt, not just the requester's pending card.

Host loss cannot be allowed to strand the party behind a lock, so `_drop_peer`
clears the lock and promotes the lowest remaining token (now the next P1 player).
Browser tabs learn that
through `ps`; phones learn it through PONG. `pc/test_multi.py` covers blocked
guest moves and swaps, continued input, locked host moves, free-slot joins while
locked, PONG party bits, QR flags and host-loss recovery. `pc/test_web.py` also
drives the browser lock message and checks the `ps` role broadcast.

Rumble was the one place where the app still substituted its own rhythm for the
game's. A phone has one actuator while XInput exposes a light and a heavy motor,
so the old `max(small, large)` plus a 130 ms pulse every 160 ms threw away both
the second motor and the game's timing. The phone now combines the two levels
(`max + min/2`, capped at 255) and plays one repeating waveform at that amplitude.
A zero level cancels immediately; the old 250 ms "stale stop" guard could swallow
a genuine quick release.

That creates one new risk: a sustained effect would run forever if its stop
packet were lost, so the status thread re-sends every non-zero slot level every
500 ms. Game-driven duplicates are still deduplicated; only these refreshes
repeat. A per-slot lock covers the state change and the outgoing packet, so a
stop that lands during a refresh cannot be overwritten by the older level. The
phone treats refreshes as watchdog resets without restarting the waveform, so
the buzz stays smooth. The 1.6 s fallback timeout
remains for older servers that do not refresh. Browser rumble uses the same
combined level and a longer one-shot duration that the refresh extends, with a
changed-level check so the iOS audio cue does not beep twice a second.

Because a game can now buzz continuously, game force feedback also has its own
`game_rumble` / `lmgb.gameRumble` switch. The existing haptics toggle still
covers button clicks, which are useful feedback when the screen is busy; the new
switch stops incoming rumble without taking those clicks away. Both platforms
check it before starting a vibration, cancel an active one when it is switched
off, and include it in Android game profiles so a quiet profile stays quiet.
This is a local setting only — no protocol change, and the server still sends
the game's levels to the phone for the app to accept or ignore.

The same review trimmed a few hot-path allocations without changing behaviour:
the Android sender reuses one `DatagramPacket`, the screen stream reuses a
growable frame buffer, the layout QR fills one pixel array instead of calling
`setPixel()` half a million times, and the browser unmask path XORs each small
WebSocket frame with one big integer. None of these touch the wire format.

Layout QR sharing deliberately avoids a new wire protocol. A saved layout is
already a compact colon/comma string of key, position, scale, visibility and
lock bits; prefixing that with a three-line envelope gives one payload both
Android and the browser can parse. Android renders it with the ZXing core jar
that was already bundled for pairing, and reuses the camera scanner with a
`layout_mode` extra so no second Activity is needed. The browser copies and
pastes the same text, and accepts it in a URL hash for chat/message sharing.

The format is not a secret and carries no host, key, token or connection state,
so it needs no server route or authentication. The existing `applyLayout` path
already ignores unknown keys and clamps values, which keeps a bad QR from
changing unrelated controls. Imports replace a same-named saved layout rather
than silently creating duplicates; `LayoutStore.save()` reports that case so
the toast can say "updated" instead of "imported".

The Android peek/height control was removed in the same pass. It duplicated
normal scrolling, and its `sheetExpanded` / `toggleSheetHeight()` state had no
surviving UI after the tabs-only redesign; keeping it would only leave a dead
code path behind.

## Browser canvas sizing (2.1.1)

The safe-area pass made `#pad-canvas` absolutely positioned with
`inset: var(--safe-*)` but left `width:auto; height:auto`. A canvas is a
replaced element, so `auto` resolves to its bitmap size rather than stretching
to the inset box. `resize()` then read that bitmap-sized rect, multiplied it by
the device pixel ratio, and wrote it back into `canvas.width/height`, which
enlarged the CSS box again on the next pass. On phones the pad could therefore
zoom itself up until the controls were off-screen.

The fix sizes the canvas explicitly against `#app`:
`width: calc(100% - var(--safe-left) - var(--safe-right))` and the matching
height. The safe-area insets still keep the pad clear of the notch and home
indicator, but the bitmap no longer feeds back into the layout.
`pc/test_web.py` now asserts both explicit sizing rules so the regression
cannot return unnoticed.

## iOS standalone resize timing (2.1.2)

Even with the canvas sized correctly, a Home Screen web app on iOS can settle
its layout viewport and `env(safe-area-inset-*)` values *after* the first paint
without emitting `resize` or `visualViewport.resize`. The pad then keeps the
bitmap drawn for the initial box, which CSS stretches into the final box until
a later event triggers `resize()` — matching the report that restarting the app
a few times eventually fixes it.

`resize()` now tracks a geometry key (CSS box plus DPR) and only reallocates the
bitmap when it changes, so repeated checks are cheap and never churn the canvas
or restart the entry animation. A `ResizeObserver` on the canvas catches box
changes directly, and a short burst of timed rechecks on launch, `pageshow`,
visibility return and `orientationchange` covers browsers where iOS reports the
final geometry through no event at all. `pc/test_web.py` asserts the new hooks.

## Windows DS4 stick Y axis (2.1.3)

A pad that identifies as a PS4/DualShock 4 gets a different automatic mapping
in SDL/Steam and many games. On Windows, slots P5-P8 use the DS4 backend
automatically, and `--pad ds4` makes every slot DS4. `_apply_ds4()` passed the
same positive-up Y float to vgamepad that the X360 path uses, but vgamepad
0.2.0 writes that float straight into the DS4 report bytes `bThumbLY` /
`bThumbRY`, whose convention is 0 = up, 255 = down. Pushing a stick up was
therefore reported as down, and auto-mapping applied the DS4 inversion again.

`_apply_ds4()` now negates both Y axes; X, triggers, d-pad and buttons are
unchanged. X360 (XInput positive-up), Linux evdev (already flipped in
`linux_pad.py`) and Android Bluetooth HID (already flips with `axis(-ly)`) keep
their existing behaviour. `test_multi.py` now checks the DS4 floats against the
vgamepad byte formula so the convention cannot silently regress again.

## P1 as the party host (2.1.4)

Release 2.1.0 made the *first registered peer* the host, independent of the pad
it happened to occupy. That was confusing in practice: a phone with a saved P5
preference became the host on P5, while the controller at P1 had no host powers.
The host role now belongs to the **P1 slot**, not to a connection order.

`_register_peer()` places the first peer on P1 even when its saved `want_slot`
says otherwise; later guests keep their saved pads. `_sync_host_locked()` is
called after every slot ownership change and derives `host_token` from
`slots[0].peer`, so a P1 swap transfers the role to the new occupant without a
new handshake or packet layout change. When P1 is emptied, the next peer is
moved up and receives a `SLOT_ACCEPTED` result with a fresh request id; that
updates the app's `wantSlot` and browser `prefs.slot`, so it does not keep asking
for its old pad and bounce back. A `skip_token` keeps the player who just left
P1 from being promoted straight back into it.

The existing lock enforcement points already read `host_token`, so they needed
no protocol changes: after a P1 swap the new host can rearrange seats and the
old host is just another guest. PONG and the browser's `ps` broadcast already
carry the role, so phones and tabs discover the handoff on their next poll.
`test_multi.py` now asserts forced P1, host handoff on free-slot moves, swaps and
disconnects, and PONG role bits; `test_web.py` skips the registration `ps` event
and checks the browser P1/host behaviour.

## Browser pad version label (2.1.5)

The browser pad received real fixes in 2.1.1, 2.1.2 and 2.1.4, but its visible
version constant stayed at 1.7.0 from the last UI rework. That made a current
pad look like an old build and made bug reports ambiguous: the served files were
new, while the footer claimed otherwise.

`pc/web/app.js` and `pc/web/index.html` now use the release version, and
`test_web.py` checks both the served script constant and the page labels so the
browser pad cannot quietly fall behind the app and server again. This is a
labelling fix only: the WebSocket protocol, 29-byte input packet, pad layout and
party behaviour are unchanged.
