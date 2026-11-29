//! Minimal mDNS responder for the browser pad Home Screen link.
//!
//! The normal pairing URL contains a LAN IP. If DHCP moves the PC, a saved
//! Home Screen icon keeps calling the old address. This responder publishes a
//! stable `<name>.local` A record from the receiver, so the shortcut can keep
//! one URL and follow the PC across IP changes. It is deliberately small: it
//! answers A/ANY questions for that one name and does not implement probing or
//! service discovery. On Unix it shares port 5353 with a local responder where
//! possible; otherwise startup falls back to the existing IP-based URL.

use crate::log;
use crate::util::local_ips;
#[cfg(unix)]
use std::os::fd::FromRawFd;
use std::io;
use std::net::{Ipv4Addr, SocketAddr, SocketAddrV4, UdpSocket};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread::{self, JoinHandle};
use std::time::Duration;

const MDNS_ADDR: Ipv4Addr = Ipv4Addr::new(224, 0, 0, 251);
const MDNS_PORT: u16 = 5353;
const TTL_SECS: u32 = 120;

#[cfg(unix)]
fn bind_mdns_socket() -> io::Result<UdpSocket> {
    use std::mem::{size_of, zeroed};

    unsafe {
        let fd = libc::socket(libc::AF_INET, libc::SOCK_DGRAM, 0);
        if fd < 0 {
            return Err(io::Error::last_os_error());
        }
        let reuse: libc::c_int = 1;
        let option = &reuse as *const _ as *const libc::c_void;
        let length = size_of::<libc::c_int>() as libc::socklen_t;
        let _ = libc::setsockopt(fd, libc::SOL_SOCKET, libc::SO_REUSEADDR, option, length);
        #[cfg(target_os = "linux")]
        let _ = libc::setsockopt(fd, libc::SOL_SOCKET, libc::SO_REUSEPORT, option, length);
        let mut address: libc::sockaddr_in = zeroed();
        address.sin_family = libc::AF_INET as libc::sa_family_t;
        address.sin_port = MDNS_PORT.to_be();
        address.sin_addr.s_addr = libc::INADDR_ANY;
        let result = libc::bind(
            fd,
            &address as *const _ as *const libc::sockaddr,
            size_of::<libc::sockaddr_in>() as libc::socklen_t,
        );
        if result != 0 {
            let error = io::Error::last_os_error();
            let _ = libc::close(fd);
            return Err(error);
        }
        Ok(UdpSocket::from_raw_fd(fd))
    }
}

#[cfg(not(unix))]
fn bind_mdns_socket() -> io::Result<UdpSocket> {
    UdpSocket::bind(("0.0.0.0", MDNS_PORT))
}

/// Return the canonical `<name>.local` form, validating DNS labels.
pub fn normalize(raw: &str) -> io::Result<String> {
    let trimmed = raw.trim().trim_end_matches('.');
    if trimmed.is_empty() {
        return Err(invalid("mDNS name is empty"));
    }
    let host = if trimmed.contains('.') {
        trimmed.to_ascii_lowercase()
    } else {
        format!("{}.local", trimmed.to_ascii_lowercase())
    };
    if host.len() > 253 {
        return Err(invalid("mDNS name is too long"));
    }
    for label in host.split('.') {
        if label.is_empty() || label.len() > 63 {
            return Err(invalid("mDNS name has an invalid label"));
        }
        if !label
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
        {
            return Err(invalid("mDNS name may only use a-z, 0-9 and '-'"));
        }
    }
    Ok(host)
}

fn invalid(message: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, message)
}

/// Derive a friendly default from the PC host name. Users can change it in
/// the GUI; the printed link is always what should be added to Home Screen.
pub fn suggest(raw: &str) -> String {
    let first = raw
        .trim()
        .trim_end_matches('.')
        .split('.')
        .next()
        .unwrap_or("");
    let cleaned: String = first
        .to_ascii_lowercase()
        .chars()
        .map(|ch| {
            if ch.is_ascii_lowercase() || ch.is_ascii_digit() || ch == '-' {
                ch
            } else {
                '-'
            }
        })
        .collect();
    let cleaned = cleaned.trim_matches('-');
    if cleaned.is_empty() {
        return "lemogamepad.local".into();
    }
    let truncated: String = cleaned.chars().take(63).collect();
    normalize(&format!("{truncated}.local")).unwrap_or_else(|_| "lemogamepad.local".into())
}

fn encode_name(name: &str) -> Vec<u8> {
    let mut out = Vec::with_capacity(name.len() + 2);
    for label in name.trim_end_matches('.').split('.') {
        out.push(label.len() as u8);
        out.extend_from_slice(label.as_bytes());
    }
    out.push(0);
    out
}

fn decode_name(packet: &[u8], start: usize) -> Option<(String, usize)> {
    let mut labels = Vec::new();
    let mut cursor = start;
    let mut after_pointer = None;
    let mut jumps = 0;
    loop {
        if cursor >= packet.len() || jumps > 16 {
            return None;
        }
        let length = packet[cursor];
        cursor += 1;
        if length & 0xC0 == 0xC0 {
            if cursor >= packet.len() {
                return None;
            }
            let pointer = usize::from(length & 0x3F) << 8 | usize::from(packet[cursor]);
            cursor += 2;
            if after_pointer.is_none() {
                after_pointer = Some(cursor);
            }
            cursor = pointer;
            jumps += 1;
            continue;
        }
        if length == 0 {
            let end = after_pointer.unwrap_or(cursor);
            return Some((labels.join("."), end));
        }
        if length > 63 || cursor + usize::from(length) > packet.len() {
            return None;
        }
        labels.push(String::from_utf8_lossy(&packet[cursor..cursor + usize::from(length)]).into_owned());
        cursor += usize::from(length);
    }
}

struct Question<'a> {
    id: u16,
    name: String,
    kind: u16,
    class: u16,
    unicast: bool,
    raw: &'a [u8],
}

fn questions(packet: &[u8]) -> Vec<Question<'_>> {
    if packet.len() < 12 {
        return Vec::new();
    }
    let id = u16::from_be_bytes([packet[0], packet[1]]);
    let count = usize::from(u16::from_be_bytes([packet[4], packet[5]]));
    let mut cursor = 12;
    let mut found = Vec::new();
    for _ in 0..count {
        let start = cursor;
        let Some((name, after_name)) = decode_name(packet, cursor) else {
            break;
        };
        cursor = after_name;
        if cursor + 4 > packet.len() {
            break;
        }
        let kind = u16::from_be_bytes([packet[cursor], packet[cursor + 1]]);
        let class = u16::from_be_bytes([packet[cursor + 2], packet[cursor + 3]]);
        cursor += 4;
        found.push(Question {
            id,
            name,
            kind,
            class,
            unicast: class & 0x8000 != 0,
            raw: &packet[start..cursor],
        });
    }
    found
}

fn build_response(question: &Question<'_>, ip: Ipv4Addr, legacy: bool) -> Vec<u8> {
    let mut out = Vec::new();
    // Modern mDNS replies use ID 0 and no question section. Safari sometimes
    // sends a legacy query with a random ID; that reply must echo both so the
    // resolver accepts it.
    let transaction = if legacy { question.id } else { 0 };
    out.extend_from_slice(&transaction.to_be_bytes());
    out.extend_from_slice(&0x8400u16.to_be_bytes()); // response, authoritative
    out.extend_from_slice(&u16::from(legacy).to_be_bytes());
    out.extend_from_slice(&1u16.to_be_bytes()); // one A answer
    out.extend_from_slice(&0u16.to_be_bytes());
    out.extend_from_slice(&0u16.to_be_bytes());
    if legacy {
        out.extend_from_slice(question.raw);
        out.extend_from_slice(&0xC00Cu16.to_be_bytes()); // name = echoed question
    } else {
        out.extend_from_slice(&encode_name(&question.name));
    }
    out.extend_from_slice(&1u16.to_be_bytes()); // A
    // Legacy unicast DNS replies use plain IN; mDNS uses IN with cache-flush.
    let answer_class = if legacy { 1u16 } else { 0x8001u16 };
    out.extend_from_slice(&answer_class.to_be_bytes());
    out.extend_from_slice(&TTL_SECS.to_be_bytes());
    out.extend_from_slice(&4u16.to_be_bytes());
    out.extend_from_slice(&ip.octets());
    out
}

fn build_announcement(host: &str, ip: Ipv4Addr) -> Vec<u8> {
    let mut out = Vec::new();
    out.extend_from_slice(&0u16.to_be_bytes()); // mDNS ID
    out.extend_from_slice(&0x8400u16.to_be_bytes());
    out.extend_from_slice(&0u16.to_be_bytes()); // no question
    out.extend_from_slice(&1u16.to_be_bytes()); // one A answer
    out.extend_from_slice(&0u16.to_be_bytes());
    out.extend_from_slice(&0u16.to_be_bytes());
    out.extend_from_slice(&encode_name(host));
    out.extend_from_slice(&1u16.to_be_bytes());
    out.extend_from_slice(&0x8001u16.to_be_bytes());
    out.extend_from_slice(&TTL_SECS.to_be_bytes());
    out.extend_from_slice(&4u16.to_be_bytes());
    out.extend_from_slice(&ip.octets());
    out
}

fn interface_ips() -> Vec<Ipv4Addr> {
    local_ips()
        .iter()
        .filter_map(|text| text.parse::<Ipv4Addr>().ok())
        .filter(|ip| !ip.is_loopback() && !ip.is_unspecified())
        .collect()
}

fn current_ip() -> Ipv4Addr {
    interface_ips()
        .first()
        .copied()
        .unwrap_or(Ipv4Addr::LOCALHOST)
}

pub struct Mdns {
    host: String,
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl Mdns {
    pub fn start(name: &str, _port: u16) -> io::Result<Self> {
        let host = normalize(name)?;
        let socket = bind_mdns_socket()?;
        socket.set_read_timeout(Some(Duration::from_millis(400)))?;
        socket.set_multicast_loop_v4(true)?;
        let _ = socket.set_multicast_ttl_v4(255);
        for interface in interface_ips() {
            let _ = socket.join_multicast_v4(&MDNS_ADDR, &interface);
        }
        let stop = Arc::new(AtomicBool::new(false));
        let worker = socket.try_clone()?;
        let worker_host = host.clone();
        let worker_stop = stop.clone();
        let thread = thread::spawn(move || {
            let mut buffer = [0u8; 1500];
            while !worker_stop.load(Ordering::Relaxed) {
                let (count, from) = match worker.recv_from(&mut buffer) {
                    Ok(value) => value,
                    Err(ref error)
                        if matches!(
                            error.kind(),
                            io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
                        ) =>
                    {
                        continue;
                    }
                    Err(_) => break,
                };
                let packet = &buffer[..count];
                if packet.len() < 12 || packet[2] & 0x80 != 0 {
                    continue; // ignore our own announcements and other replies
                }
                let ip = current_ip();
                for question in questions(packet) {
                    if question.kind != 1 && question.kind != 255 {
                        continue;
                    }
                    if !question.name.eq_ignore_ascii_case(&worker_host) {
                        continue;
                    }
                    log::line(format!(
                        "[mdns] query {} type={} class={:#06x} id={:#06x} from {from}",
                        question.name, question.kind, question.class, question.id
                    ));
                    let legacy = question.id != 0;
                    let response = build_response(&question, ip, legacy);
                    let unicast_reply =
                        question.unicast || legacy || from.port() != MDNS_PORT;
                    let target = if unicast_reply && from.is_ipv4() {
                        from
                    } else {
                        SocketAddr::V4(SocketAddrV4::new(MDNS_ADDR, MDNS_PORT))
                    };
                    let _ = worker.send_to(&response, target);
                    log::line(format!("[mdns] answered {} -> {ip}", question.name));
                }
            }
        });
        Ok(Self {
            host,
            stop,
            thread: Some(thread),
        })
    }

    pub fn host(&self) -> &str {
        &self.host
    }

    pub fn announce(&self) {
        let ip = current_ip();
        let packet = build_announcement(&self.host, ip);
        // Announcements are best effort. A network change can arrive while an
        // interface is still coming up, and the next query will be answered.
        if let Ok(socket) = UdpSocket::bind("0.0.0.0:0") {
            let _ = socket.set_multicast_loop_v4(true);
            let _ = socket.set_multicast_ttl_v4(255);
            let _ = socket.send_to(&packet, SocketAddrV4::new(MDNS_ADDR, MDNS_PORT));
        }
    }

    pub fn stop(&self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

impl Drop for Mdns {
    fn drop(&mut self) {
        self.stop();
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{build_response, decode_name, encode_name, normalize, questions, suggest, TTL_SECS};
    use std::net::Ipv4Addr;

    #[test]
    fn normalizes_mdns_names() {
        assert_eq!(normalize("DESK-PC").unwrap(), "desk-pc.local");
        assert_eq!(normalize("pcpad.lan.").unwrap(), "pcpad.lan");
        assert!(normalize("bad name").is_err());
    }

    #[test]
    fn suggests_a_stable_hostname() {
        assert_eq!(suggest("DESK-PC.example"), "desk-pc.local");
        assert_eq!(suggest("bad_host"), "bad-host.local");
        assert_eq!(suggest(""), "lemogamepad.local");
    }

    #[test]
    fn dns_names_round_trip() {
        let encoded = encode_name("desk-pc.local");
        let (name, end) = decode_name(&encoded, 0).unwrap();
        assert_eq!(name, "desk-pc.local");
        assert_eq!(end, encoded.len());
    }

    #[test]
    fn answers_an_a_query() {
        let mut query = Vec::new();
        query.extend_from_slice(&7u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&1u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&encode_name("desk-pc.local"));
        query.extend_from_slice(&1u16.to_be_bytes());
        query.extend_from_slice(&0x8001u16.to_be_bytes());
        let question = questions(&query).remove(0);
        assert_eq!(question.name, "desk-pc.local");
        assert!(question.unicast);
        let response = build_response(&question, Ipv4Addr::new(192, 168, 1, 25), true);
        assert_eq!(&response[..2], &7u16.to_be_bytes());
        assert_eq!(&response[2..4], &0x8400u16.to_be_bytes());
        assert_eq!(&response[4..6], &1u16.to_be_bytes());
        assert_eq!(&response[6..8], &1u16.to_be_bytes());
        assert_eq!(&response[response.len() - 4..], &[192, 168, 1, 25]);
        assert!(response.windows(4).any(|part| part == TTL_SECS.to_be_bytes()));
    }

    #[test]
    fn answers_safari_legacy_query() {
        let mut query = Vec::new();
        query.extend_from_slice(&0x4ab1u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&1u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&0u16.to_be_bytes());
        query.extend_from_slice(&encode_name("archlinux.local"));
        query.extend_from_slice(&1u16.to_be_bytes());
        query.extend_from_slice(&1u16.to_be_bytes());
        let question = questions(&query).remove(0);
        assert!(!question.unicast);
        let response = build_response(&question, Ipv4Addr::new(192, 168, 1, 25), true);
        assert_eq!(&response[..2], &0x4ab1u16.to_be_bytes());
        assert_eq!(&response[4..6], &1u16.to_be_bytes());
        assert_eq!(&response[6..8], &1u16.to_be_bytes());
        assert_eq!(&response[response.len() - 4..], &[192, 168, 1, 25]);
        assert!(response.windows(4).any(|part| part == [0, 1, 0, 1]));
    }
}
