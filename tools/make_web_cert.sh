#!/usr/bin/env bash
# Create a local CA plus a legacy browser-pad HTTPS certificate that covers the
# supplied host name and LAN IP. Existing CA files are reused so the phone only
# has to trust the CA once. This helper is not used by the plain 2.2.12 pad.
set -euo pipefail

host=${1:-$(hostname)}
ip=${2:-$(hostname -I 2>/dev/null | awk '{print $1}')}
out=${3:-/tmp/opencode/lmgb-cert}
ios_port=${4:-9878}
android_port=${5:-9879}

if [[ -z "$host" || -z "$ip" || ! "$ios_port" =~ ^[0-9]+$ || ! "$android_port" =~ ^[0-9]+$ ]]; then
  echo "usage: $0 [HOSTNAME] [LAN_IP] [OUTPUT_DIR] [IOS_PORT] [ANDROID_PORT]" >&2
  exit 2
fi
mkdir -p "$out"

if [[ ! -f "$out/ca.crt" || ! -f "$out/ca.key" ]]; then
  openssl req -x509 -newkey rsa:2048 -nodes \
    -keyout "$out/ca.key" -out "$out/ca.crt" -days 825 \
    -subj "/CN=LemoGamePad Local CA" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null
fi

openssl req -newkey rsa:2048 -nodes \
  -keyout "$out/key.pem" -out "$out/leaf.csr" \
  -subj "/CN=$host" >/dev/null
cat > "$out/leaf.ext" <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:$host,DNS:localhost,IP:$ip,IP:127.0.0.1
EOF
openssl x509 -req -in "$out/leaf.csr" \
  -CA "$out/ca.crt" -CAkey "$out/ca.key" -CAcreateserial \
  -out "$out/leaf.pem" -days 365 -sha256 -extfile "$out/leaf.ext" >/dev/null
cat "$out/leaf.pem" "$out/ca.crt" > "$out/cert.pem"
openssl verify -CAfile "$out/ca.crt" "$out/leaf.pem"

openssl x509 -in "$out/ca.crt" -outform DER -out "$out/ca.der"

openssl req -newkey rsa:2048 -nodes \
  -keyout "$out/android-key.pem" -out "$out/android.csr" \
  -subj "/CN=Android pad ($host)" >/dev/null
cat > "$out/android.ext" <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:$host,DNS:localhost,IP:$ip,IP:127.0.0.1
EOF
openssl x509 -req -in "$out/android.csr" \
  -CA "$out/ca.crt" -CAkey "$out/ca.key" -CAcreateserial \
  -out "$out/android-leaf.pem" -days 365 -sha256 -extfile "$out/android.ext" >/dev/null
cat "$out/android-leaf.pem" "$out/ca.crt" > "$out/android-cert.pem"
openssl verify -CAfile "$out/ca.crt" "$out/android-leaf.pem"

python3 - "$out" <<'PY'
import base64, pathlib, subprocess, sys
out = pathlib.Path(sys.argv[1])
der = (out / "ca.der").read_bytes()
b64 = base64.b64encode(der).decode()
(out / "ca.mobileconfig").write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>PayloadContent</key><array><dict>
<key>PayloadContent</key><data>{b64}</data>
<key>PayloadDisplayName</key><string>LemoGamePad Local CA</string>
<key>PayloadIdentifier</key><string>com.alamshowkat.lemogamepad.localca.credential</string>
<key>PayloadType</key><string>com.apple.security.root</string>
<key>PayloadUUID</key><string>8F3C0A21-6B4D-4E7A-9C15-2D8E0F1A7B31</string>
<key>PayloadVersion</key><integer>1</integer>
</dict></array>
<key>PayloadDisplayName</key><string>LemoGamePad Local CA</string>
<key>PayloadIdentifier</key><string>com.alamshowkat.lemogamepad.localca</string>
<key>PayloadRemovalDisallowed</key><false/>
<key>PayloadType</key><string>Configuration</string>
<key>PayloadUUID</key><string>B12E4D76-9A08-4C3F-8D55-6F0A1C2E3B49</string>
<key>PayloadVersion</key><integer>1</integer>
</dict></plist>
''')
PY

cat <<EOF

CA profile to install and trust on iPhone:
  $out/ca.mobileconfig
CA certificate for Android manual trust:
  $out/ca.der
CA certificate in PEM form:
  $out/ca.crt

Receiver arguments:
  --web-tls-cert $out/cert.pem --web-tls-key $out/key.pem \\
  --web-android-tls-cert $out/android-cert.pem --web-android-tls-key $out/android-key.pem

Browser URLs:
  iOS:     https://$host:$ios_port/?k=<printed key>
  Android: https://$ip:$android_port/?k=<printed key>
EOF
