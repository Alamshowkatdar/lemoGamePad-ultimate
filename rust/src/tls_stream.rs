//! Blocking TLS transport for the browser pad.
//!
//! rustls is event-driven, while the web server uses one plain thread per
//! socket. `PadStream` adapts a rustls `ServerConnection` to `Read`/`Write` and
//! shares it between the WebSocket reader and writer handles. The two handles
//! use separate cloned TCP sockets, so a quiet tab cannot block server-pushed
//! slot, rumble or screen messages while the reader thread is waiting for a
//! frame.

use rustls::{ServerConfig, ServerConnection};
use std::fs::File;
use std::io::{self, BufReader, Read, Write};
use std::net::{Shutdown, TcpStream};
use std::sync::{Arc, Mutex};

#[derive(Clone)]
pub struct TlsConfig {
    config: Arc<ServerConfig>,
}

impl TlsConfig {
    pub fn load(cert_path: &str, key_path: &str) -> io::Result<Self> {
        let mut cert_file = BufReader::new(File::open(cert_path)?);
        let certificates = rustls_pemfile::certs(&mut cert_file)
            .collect::<Result<Vec<_>, _>>()
            .map_err(io_error)?;
        if certificates.is_empty() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "no PEM certificate found",
            ));
        }
        let mut key_file = BufReader::new(File::open(key_path)?);
        let key = rustls_pemfile::private_key(&mut key_file)
            .map_err(io_error)?
            .ok_or_else(|| {
                io::Error::new(io::ErrorKind::InvalidData, "no PEM private key found")
            })?;
        let config = ServerConfig::builder()
            .with_no_client_auth()
            .with_single_cert(certificates, key)
            .map_err(io_error)?;
        Ok(Self {
            config: Arc::new(config),
        })
    }

    pub fn connection(&self) -> io::Result<ServerConnection> {
        ServerConnection::new(self.config.clone()).map_err(io_error)
    }
}

fn io_error(error: impl std::fmt::Display) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, error.to_string())
}

struct TlsState {
    connection: ServerConnection,
}

#[derive(Clone)]
pub struct TlsStream {
    state: Arc<Mutex<TlsState>>,
    reader: Arc<TcpStream>,
    writer: Arc<TcpStream>,
}

impl TlsStream {
    pub fn new(socket: TcpStream, connection: ServerConnection) -> io::Result<Self> {
        let reader = socket.try_clone()?;
        Ok(Self {
            state: Arc::new(Mutex::new(TlsState { connection })),
            reader: Arc::new(reader),
            writer: Arc::new(socket),
        })
    }

    fn pump_writes(&self, state: &mut TlsState) -> io::Result<()> {
        while state.connection.wants_write() {
            let mut sink = &*self.writer;
            state.connection.write_tls(&mut sink)?;
        }
        Ok(())
    }

    pub fn shutdown(&self, how: Shutdown) -> io::Result<()> {
        if how == Shutdown::Read {
            return Ok(());
        }
        if let Ok(mut state) = self.state.lock() {
            let _ = state.connection.send_close_notify();
            self.pump_writes(&mut state)?;
        }
        self.writer.shutdown(how)
    }
}

impl Read for TlsStream {
    fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
        loop {
            {
                let mut state = self
                    .state
                    .lock()
                    .unwrap_or_else(|error| error.into_inner());
                match state.connection.reader().read(output) {
                    Ok(count) if count > 0 => {
                        self.pump_writes(&mut state)?;
                        return Ok(count);
                    }
                    _ => {}
                }
                self.pump_writes(&mut state)?;
            }
            let mut wire = [0u8; 8192];
            let count = (&*self.reader).read(&mut wire)?;
            if count == 0 {
                return Ok(0);
            }
            let mut state = self
                .state
                .lock()
                .unwrap_or_else(|error| error.into_inner());
            state.connection.read_tls(&mut &wire[..count])?;
            state.connection.process_new_packets().map_err(io_error)?;
            self.pump_writes(&mut state)?;
        }
    }
}

impl Write for TlsStream {
    fn write(&mut self, buffer: &[u8]) -> io::Result<usize> {
        let mut state = self
            .state
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        let count = state.connection.writer().write(buffer)?;
        self.pump_writes(&mut state)?;
        Ok(count)
    }

    fn flush(&mut self) -> io::Result<()> {
        let mut state = self
            .state
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        self.pump_writes(&mut state)
    }
}

pub enum PadStream {
    Plain(TcpStream),
    Tls(TlsStream),
}

impl PadStream {
    pub fn try_clone(&self) -> io::Result<Self> {
        match self {
            Self::Plain(socket) => Ok(Self::Plain(socket.try_clone()?)),
            Self::Tls(stream) => Ok(Self::Tls(stream.clone())),
        }
    }

    pub fn set_read_timeout(&self, duration: Option<std::time::Duration>) -> io::Result<()> {
        match self {
            Self::Plain(socket) => socket.set_read_timeout(duration),
            Self::Tls(stream) => stream.reader.set_read_timeout(duration),
        }
    }

    pub fn shutdown(&self, how: Shutdown) -> io::Result<()> {
        match self {
            Self::Plain(socket) => socket.shutdown(how),
            Self::Tls(stream) => stream.shutdown(how),
        }
    }
}

impl Read for PadStream {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        match self {
            Self::Plain(socket) => socket.read(buffer),
            Self::Tls(stream) => stream.read(buffer),
        }
    }
}

impl Write for PadStream {
    fn write(&mut self, buffer: &[u8]) -> io::Result<usize> {
        match self {
            Self::Plain(socket) => socket.write(buffer),
            Self::Tls(stream) => stream.write(buffer),
        }
    }

    fn flush(&mut self) -> io::Result<()> {
        match self {
            Self::Plain(socket) => socket.flush(),
            Self::Tls(stream) => stream.flush(),
        }
    }
}
