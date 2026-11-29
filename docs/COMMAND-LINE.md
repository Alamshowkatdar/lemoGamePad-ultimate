# Command-line options

> Part of [lemoGamePad ultimate](../README.md).

## Command-line options

```
lemoGamePad-server.exe                     # virtual Xbox 360 pad (best compatibility)
lemoGamePad-server.exe --pad ds4           # virtual DualShock 4 instead
lemoGamePad-server.exe --port 9999         # different control port (app setting must match)
lemoGamePad-server.exe --max-phones 8      # allow 1-8 phones at once (default 8)
lemoGamePad-server.exe --no-rumble         # do not forward rumble to the phone
lemoGamePad-server.exe --no-video          # disable the PC screen stream
lemoGamePad-server.exe --no-qr             # do not print the pairing QR code
lemoGamePad-server.exe --wifi-qr           # also print the active Wi-Fi join QR (contains the password)
lemoGamePad-server.exe --no-install-deps   # hide dependency reminders (no install is automatic)
lemoGamePad-server.exe --no-web            # disable the browser gamepad page
lemoGamePad-server.exe --web-port 8080     # browser pad TCP port (default: control port + 2)
lemoGamePad-server.exe --web-plain-port 9879  # second browser pad port (HTTPS when its cert is supplied; 0 disables)
lemoGamePad-server.exe --web-key mysecret  # fixed browser pairing key (default: random per run)
lemoGamePad-server.exe --web-key-file lemoGamePad-web.key  # reuse a saved key (stable Home Screen URL)
lemoGamePad-server.exe --web-mdns-name mypc              # advertise mypc.local (default: PC host name)
lemoGamePad-server.exe --no-mdns                         # use the LAN IP link only
lemoGamePad-server.exe --web-tls-cert ios.crt --web-tls-key ios.key  # iOS pad HTTPS/WSS
lemoGamePad-server.exe --web-android-tls-cert android.crt --web-android-tls-key android.key  # Android pad HTTPS/WSS
lemoGamePad-server.exe --video-port 9990   # override the TCP stream port
lemoGamePad-server.exe --video-fps 60      # stream frame rate, capped at 60 (default 60)
lemoGamePad-server.exe --video-width 480   # balanced-profile width (default 480)
lemoGamePad-server.exe --video-quality 42  # JPEG quality 20-90 (default 42)
lemoGamePad-server.exe --list-ip           # print this PC's LAN IPs and exit
```

On Linux use `./rust/target/release/lemoGamePad-server` with the same options
(or the built `dist/lemoGamePad-server`).

**Desktop panel.** `lemoGamePad-app.exe`, `dist/lemoGamePad-app` and `pc/gui.sh`
start the same server with a GUI. The panel accepts the common flags above
(`--port`, `--pad`, `--max-phones`, `--no-rumble`, `--no-video`, `--no-web`,
`--web-port`, `--web-plain-port`, `--web-key`, `--web-key-file`,
`--web-tls-cert`, `--web-tls-key`, `--web-android-tls-cert`,
`--web-android-tls-key`, `--no-install-deps`) as starting values, plus:

```
lemoGamePad-app --manual-start        # open the panel without starting the server
lemoGamePad-app --no-update-check     # skip the GitHub release check on launch
```

Settings changed in the panel need **Apply & Restart**. The console receiver
remains the choice for scripts and headless machines.

**Browser pad.** Unless `--no-web` is passed, the server also hosts a gamepad
page on TCP **control port + 2** (default `9878`). The console prints the full
URL, including a random pairing key:

```
Web pad      : http://192.168.1.20:9878/?k=AbCdEf12
```

Every run gets a new key unless you pass `--web-key`. The port must differ from
the control port and the screen-stream port. See [Browser pad](WEB.md). Like the
phone protocol this is LAN-only — never forward the port on a router.

**Stable key for bookmarks and Home Screen.** An iPhone added to the Home Screen
keeps the original `?k=` URL, so a per-run key breaks that shortcut on the next
launch. Use `--web-key-file PATH` to create a key on first run and reuse it
afterwards (created with owner-only permissions on POSIX); an explicit
`--web-key` takes precedence. Keep the file private — the key is the only thing
guarding the local page. If the file is unreadable or corrupt, the server warns
and falls back to a random key instead of refusing to start.

**Stable address for bookmarks and Home Screen (Rust receiver).** The Rust
receiver also advertises `<PC host name>.local` over mDNS by default. Its console
and QR use that name instead of the current DHCP address, so a saved Home Screen
icon keeps working when the PC gets a new LAN IP. Change it with
`--web-mdns-name NAME`, or disable it with `--no-mdns` to keep IP-only links. If
port 5353 cannot be shared, the receiver warns and falls back to the IP link;
the GUI and status output then show the fallback too. With TLS enabled, the
certificate must include the chosen `.local` name in its subject alternative
names.

**Browser pad HTTPS (optional).** `--web-tls-cert PATH --web-tls-key PATH`
serves the browser page and its two WebSockets over HTTPS/WSS and enables the
iOS offline shell. Both flags are required; a bad PEM file is reported and the
server exits instead of silently serving plain HTTP. The QR and console links
switch to `https://` automatically. The phone app's UDP protocol and the screen
stream are not TLS-wrapped. For iOS, the certificate must be trusted by the
phone; see [Browser pad](WEB.md#offline-pad-and-ios-home-screen). Without these
flags the pad keeps its original plain LAN `http://` / `ws://` behaviour.
With TLS enabled, a second listener opens on `web port + 1` (override with
`--web-plain-port`, disable with `0`). Add `--web-android-tls-cert` and
`--web-android-tls-key` to serve that port over HTTPS with its own certificate,
so iOS and Android browser pads are separate and both get a valid certificate
for their own address. `tools/make_web_cert.sh <PC-name> <LAN-IP>` generates a
reusable local CA, an Android-ready `ca.der`, an iOS `.mobileconfig` and two
leaf certificates covering the `.local` name and the LAN IP.

**Wi-Fi setup QR.** `--wifi-qr` adds one scannable QR for the active network so
the phone joins the same Wi-Fi before opening a pad link. The desktop panels
offer the same QR in their Pairing tab. It uses `nmcli` on Linux or `netsh wlan`
on Windows and never prompts or changes connections. The payload contains the
plaintext password, so the console does not print it and saved PNGs are
owner-only on POSIX; enterprise networks and unreadable PSKs are skipped. Scan
the Wi-Fi QR first, then the app/browser QR.

The console shows the PC IPs, the pairing QR, one line per connected phone
(slot, address, packets/second, battery), the idle state and the slot limit.
`Ctrl+C`, `Ctrl+Break` or closing the window quits and unplugs every pad.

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
