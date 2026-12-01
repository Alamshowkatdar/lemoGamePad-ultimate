//! Detect the PC's active Wi-Fi network and build a WIFI: setup QR payload.
//!
//! The payload contains the plaintext password. It must never be written to
//! status files, logs or ordinary pairing QRs; only an explicit Wi-Fi QR may
//! render it.

use std::io;
use std::path::Path;
use std::process::Command;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Wifi {
    pub ssid: String,
    pub password: String,
    pub hidden: bool,
}

impl Wifi {
    /// QR payload with the WIFI: format's five reserved characters escaped.
    pub fn payload(&self) -> String {
        let mut payload = if self.password.is_empty() {
            "WIFI:T:nopass;".to_owned()
        } else {
            "WIFI:T:WPA;".to_owned()
        };
        payload.push_str(&format!("S={};", escape(&self.ssid)));
        if !self.password.is_empty() {
            payload.push_str(&format!("P={};", escape(&self.password)));
        }
        if self.hidden {
            payload.push_str("H=true;");
        }
        payload.push(';');
        payload
    }
}

fn escape(value: &str) -> String {
    let mut escaped = String::with_capacity(value.len());
    for character in value.chars() {
        match character {
            '\\' | ';' | ',' | ':' | '"' => {
                escaped.push('\\');
                escaped.push(character);
            }
            _ => escaped.push(character),
        }
    }
    escaped
}

fn output(program: &str, args: &[&str]) -> Option<String> {
    let result = Command::new(program).args(args).output().ok()?;
    if !result.status.success() {
        return None;
    }
    Some(String::from_utf8_lossy(&result.stdout).into_owned())
}

fn value_after(lines: &str, marker: &str) -> String {
    for line in lines.lines() {
        let line = line.trim();
        if line
            .to_ascii_lowercase()
            .starts_with(&marker.to_ascii_lowercase())
        {
            if let Some((_, value)) = line.split_once(':') {
                return value.trim().trim_matches('"').to_owned();
            }
        }
    }
    String::new()
}

#[cfg(target_os = "linux")]
fn platform_detect() -> Result<Wifi, String> {
    let table = output("nmcli", &["-t", "-f", "active,ssid", "dev", "wifi"])
        .ok_or_else(|| "nmcli is not available".to_string())?;
    let mut ssid = String::new();
    for line in table.lines() {
        if let Some((active, name)) = line.split_once(':') {
            if active.trim() == "yes" && !name.trim().is_empty() {
                ssid = name.trim().to_owned();
                break;
            }
        }
    }
    if ssid.is_empty() {
        return Err("no active Wi-Fi connection".into());
    }
    let key_mgmt = output(
        "nmcli",
        &[
            "-g",
            "802-11-wireless-security.key-mgmt",
            "connection",
            "show",
            &ssid,
        ],
    )
    .unwrap_or_default();
    if key_mgmt.contains("802-1x") {
        return Err("the active network uses enterprise authentication".into());
    }
    if key_mgmt.trim().is_empty() || key_mgmt.trim() == "none" {
        return Ok(Wifi {
            ssid,
            password: String::new(),
            hidden: false,
        });
    }
    let password = output(
        "nmcli",
        &[
            "-s",
            "-g",
            "802-11-wireless-security.psk",
            "connection",
            "show",
            &ssid,
        ],
    )
    .unwrap_or_default();
    if password.trim().is_empty() {
        return Err("the saved Wi-Fi password is not readable".into());
    }
    Ok(Wifi {
        ssid,
        password: password.trim().to_owned(),
        hidden: false,
    })
}

#[cfg(target_os = "windows")]
fn platform_detect() -> Result<Wifi, String> {
    let interfaces = output("netsh", &["wlan", "show", "interfaces"])
        .ok_or_else(|| "netsh is not available".to_string())?;
    let ssid = value_after(&interfaces, "SSID");
    if ssid.is_empty() {
        return Err("no active Wi-Fi connection".into());
    }
    let profile_name = format!("name={ssid}");
    let profile = output(
        "netsh",
        &["wlan", "show", "profile", &profile_name, "key=clear"],
    )
    .unwrap_or_default();
    let password = value_after(&profile, "Key Content");
    if !password.is_empty() {
        return Ok(Wifi {
            ssid,
            password,
            hidden: false,
        });
    }
    let auth = value_after(&profile, "Authentication").to_ascii_lowercase();
    if auth.contains("open") || auth.is_empty() {
        return Ok(Wifi {
            ssid,
            password: String::new(),
            hidden: false,
        });
    }
    Err("the Wi-Fi key needs Administrator access or enterprise authentication".into())
}

#[cfg(not(any(target_os = "linux", target_os = "windows")))]
fn platform_detect() -> Result<Wifi, String> {
    Err("automatic Wi-Fi detection is not available on this platform".into())
}

/// Read the active wireless network without prompting or changing settings.
pub fn detect() -> Result<Wifi, String> {
    platform_detect()
}

/// Create/restrict the PNG before writing so a multi-user host never sees the
/// password in a file with default umask permissions, even briefly.
#[cfg(unix)]
fn prepare_private_png(path: &Path) -> io::Result<()> {
    use std::fs::OpenOptions;
    use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};

    if path.exists() {
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
    }
    OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(true)
        .mode(0o600)
        .open(path)?;
    Ok(())
}

/// QR images with a plaintext password get owner-only permissions on Unix.
pub fn save_png(payload: &str, path: &Path) -> io::Result<()> {
    #[cfg(unix)]
    prepare_private_png(path)?;
    crate::qr::save_png(payload, path)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{escape, Wifi};

    #[test]
    fn escapes_reserved_wifi_characters() {
        assert_eq!(escape(r#"a\;b,c:d"e"#), r#"a\\\;b\,c\:d\"e"#);
    }

    #[test]
    fn payload_matches_station_qr_format() {
        let wifi = Wifi {
            ssid: "Office;5G".into(),
            password: "p:a\\ss".into(),
            hidden: false,
        };
        assert_eq!(wifi.payload(), r#"WIFI:T:WPA;S=Office\;5G;P=p\:a\\ss;;"#);
        let open = Wifi {
            ssid: "Guest".into(),
            password: String::new(),
            hidden: true,
        };
        assert_eq!(open.payload(), "WIFI:T:nopass;S=Guest;H=true;;");
    }
}
