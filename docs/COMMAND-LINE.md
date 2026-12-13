# Command-line options

> Part of [lemoGamePad ultimate](../README.md).

## Desktop app options

`lemoGamePad-app` is the released program on Windows and Linux. It contains the
receiver, so these flags change how the panel starts it:

```
lemoGamePad-app --manual-start        # open the panel without starting the receiver
lemoGamePad-app --no-update-check     # skip the GitHub release check on launch
lemoGamePad-app --pad ds4             # virtual DualShock 4 instead of Xbox 360
lemoGamePad-app --port 9999           # different control port (phone setting must match)
lemoGamePad-app --max-phones 8        # allow 1-8 phones at once (default 8)
lemoGamePad-app --no-rumble           # do not forward rumble to the phone
lemoGamePad-app --no-video            # disable the PC screen stream
lemoGamePad-app --no-web              # disable the browser gamepad page
lemoGamePad-app --web-port 8080       # browser pad TCP port (default: control port + 2)
lemoGamePad-app --web-key mysecret    # fixed browser pairing key (overrides the saved one)
lemoGamePad-app --web-key-file lemoGamePad-web.key  # use a different saved key file
lemoGamePad-app --video-port 9990     # override the TCP stream port
lemoGamePad-app --video-fps 60        # stream frame rate, capped at 60 (default 60)
lemoGamePad-app --video-width 480     # balanced-profile width (default 480)
lemoGamePad-app --video-quality 42    # JPEG quality 20-90 (default 42)
lemoGamePad-app --no-install-deps     # hide dependency reminders (no install is automatic)
```

Settings changed in the panel need **Apply & Restart**. The same values are in
**Settings**, and **Settings → About** shows the build version and commit.

**Headless receiver.** A console-only build of the same receiver exists for
servers and scripts, but it is not part of the release downloads; build it from
source with `cargo build --release --manifest-path rust/Cargo.toml` and run
`rust/target/release/lemoGamePad-server`. It accepts the flags above plus
`--no-qr`, `--wifi-qr`, `--list-ip` and `--version`.

**Browser pad.** Unless `--no-web` is passed, the app also hosts a gamepad
page on TCP **control port + 2** (default `9878`). The panel shows the full
URL, including the pairing key saved for reuse:

```
Web pad      : http://192.168.1.20:9878/?k=AbCdEf12
```

The key is created in `~/lemoGamePad-web.key` on first run and reused later;
`--web-key` pins a different one. The port must differ from the control port
and the screen-stream port. The pad is plain LAN HTTP/WS; the
Service Worker/offline Home Screen launch requires HTTPS and is therefore not
available in this build. iPhone can still add the pad to the Home Screen and use
that link while the PC is on. See [Browser pad](WEB.md). Like the phone protocol
this is LAN-only — never forward the port on a router.

**Stable key for bookmarks and Home Screen.** An iPhone added to the Home Screen
keeps the original `?k=` URL. The receiver creates `~/lemoGamePad-web.key` with
owner-only permissions on POSIX and reuses it on later launches, so no flag is
needed for a stable shortcut. `--web-key-file PATH` selects a different file;
an explicit `--web-key` bypasses the file. Keep the key private — it is the only
thing guarding the local page. If the file is unreadable or corrupt, the server
warns and falls back to a random key instead of refusing to start.

**Address for bookmarks and Home Screen.** The panel prints and QRs the
selected LAN-IP URL, for example `http://192.168.1.20:9878/?k=AbCdEf12`. There is
no mDNS `.local` layer now: if DHCP gives the PC a new address, copy the new
`Web pad` URL or rescan the browser QR. The key stays the same by default;
reserve a static DHCP IP to keep the address stable too. An open browser pad
receives a copyable **new link** card when the receiver notices the change, but
a tab that has already lost its socket needs the URL from the panel or console.

**Wi-Fi setup QR.** The panel's **Pairing / QR** tab offers one scannable QR for
the active network so the phone joins the same Wi-Fi before opening a pad link.
The source-only console receiver can do the same with `--wifi-qr`. It uses
`nmcli` on Linux or `netsh wlan` on Windows and never prompts or changes
connections. The payload contains the plaintext password, so it is not printed
to the log and saved PNGs are owner-only on POSIX; enterprise networks and
unreadable PSKs are skipped. Scan the Wi-Fi QR first, then the app/browser QR.

The panel shows the PC IPs, the pairing QR, one line per connected phone
(slot, address, packets/second, battery), the idle state and the slot limit.
Closing the panel quits and unplugs every pad.

**Eight phones on Windows.** XInput, the API most Windows games use for
controllers, has a hard limit of four pads. With the default `x360` backend the
server therefore emulates four Xbox 360 pads and automatically switches pads
5–8 to DualShock 4/HID, which DirectInput and Raw Input games can see. If a
game lists only four controllers, that is the game's XInput limit, not the
server: use `--pad ds4` (all eight as DirectInput) or a game/emulator with
DirectInput support. Linux has no such limit and can use all eight Xbox 360
pads.

**Why Xbox 360 and not a literal DualShock 3?** Windows has no built-in DS3
driver; a true DS3 needs a kernel driver (DsHidMini). Games and emulators
(RPCS3, PCSX2, Steam, RetroArch) all accept a standard pad and map the PS3
layout to it exactly as the [face-button table](ANDROID.md#using-the-pad). Use `--pad ds4` if a game shows
PlayStation button prompts.

---
