//! Transporte local multiplataforma para el demonio de sesiones PTY.
//! En Unix usa sockets de dominio en un directorio privado con verificación UID.
//! En Windows (y otros sistemas sin AF_UNIX) usa loopback TCP autenticado por token local.
use std::{
    env,
    fs::{self, File},
    io::{self, Read, Write},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    time::Duration,
};

pub fn valid_server(server: &str) -> bool {
    !server.is_empty()
        && server.len() <= 48
        && server
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'))
}

pub fn runtime_dir() -> io::Result<PathBuf> {
    if let Some(dir) = env::var_os("TRAMA_MUX_DIR")
        .map(PathBuf::from)
        .filter(|p| !p.as_os_str().is_empty())
    {
        return ensure_private_dir(dir);
    }
    #[cfg(unix)]
    {
        let base = env::var_os("XDG_RUNTIME_DIR")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute() && p.is_dir())
            .map(|p| p.join("trama-mux"))
            .unwrap_or_else(|| {
                let uid = rustix::process::getuid().as_raw();
                env::temp_dir().join(format!("trama-mux-{uid}"))
            });
        ensure_private_dir(base)
    }
    #[cfg(not(unix))]
    {
        let base = env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
            .unwrap_or_else(env::temp_dir)
            .join("trama-mux");
        ensure_private_dir(base)
    }
}

fn ensure_private_dir(dir: PathBuf) -> io::Result<PathBuf> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::{DirBuilderExt, MetadataExt, PermissionsExt};
        if !dir.exists() {
            fs::DirBuilder::new()
                .recursive(true)
                .mode(0o700)
                .create(&dir)?;
        }
        let meta = fs::symlink_metadata(&dir)?;
        if !meta.is_dir() || meta.file_type().is_symlink() {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                "mux directory is not a regular directory",
            ));
        }
        let uid = rustix::process::getuid().as_raw();
        if meta.uid() != uid {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                "mux directory owned by another user",
            ));
        }
        let _ = fs::set_permissions(&dir, fs::Permissions::from_mode(0o700));
        Ok(dir)
    }
    #[cfg(not(unix))]
    {
        fs::create_dir_all(&dir)?;
        Ok(dir)
    }
}

#[cfg(unix)]
mod imp {
    use super::*;
    use rustix::fs::{FlockOperation, flock};
    use rustix::net::sockopt::socket_peercred;
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::net::{UnixListener, UnixStream};
    use std::os::unix::process::CommandExt;

    pub struct Stream(UnixStream);

    impl Stream {
        pub fn try_clone(&self) -> io::Result<Self> {
            Ok(Self(self.0.try_clone()?))
        }
        pub fn set_read_timeout(&self, dur: Option<Duration>) -> io::Result<()> {
            self.0.set_read_timeout(dur)
        }
        pub fn set_write_timeout(&self, dur: Option<Duration>) -> io::Result<()> {
            self.0.set_write_timeout(dur)
        }
        pub fn shutdown(&self) {
            let _ = self.0.shutdown(std::net::Shutdown::Both);
        }
    }

    impl Read for Stream {
        fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
            self.0.read(buf)
        }
    }

    impl Write for Stream {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            self.0.write(buf)
        }
        fn flush(&mut self) -> io::Result<()> {
            self.0.flush()
        }
    }

    pub struct Listener {
        inner: UnixListener,
        sock_path: PathBuf,
        _lock: File,
    }

    impl Listener {
        pub fn bind(server: &str) -> io::Result<Option<Self>> {
            if !valid_server(server) {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "invalid mux server name",
                ));
            }
            let dir = runtime_dir()?;
            let lock_path = dir.join(format!("{server}.lock"));
            let lock = fs::OpenOptions::new()
                .create(true)
                .truncate(false)
                .read(true)
                .write(true)
                .open(&lock_path)?;
            if flock(&lock, FlockOperation::NonBlockingLockExclusive).is_err() {
                // Otro demonio ya posee el servidor.
                return Ok(None);
            }
            let sock_path = dir.join(format!("{server}.sock"));
            let _ = fs::remove_file(&sock_path);
            let inner = UnixListener::bind(&sock_path)?;
            let _ = fs::set_permissions(&sock_path, fs::Permissions::from_mode(0o600));
            inner.set_nonblocking(true)?;
            Ok(Some(Self {
                inner,
                sock_path,
                _lock: lock,
            }))
        }

        pub fn accept(&self) -> io::Result<Option<Stream>> {
            match self.inner.accept() {
                Ok((stream, _)) => {
                    let creds = socket_peercred(&stream)?;
                    if creds.uid != rustix::process::getuid() {
                        return Err(io::Error::new(
                            io::ErrorKind::PermissionDenied,
                            "unauthorized peer uid",
                        ));
                    }
                    stream.set_nonblocking(false)?;
                    Ok(Some(Stream(stream)))
                }
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => Ok(None),
                Err(e) => Err(e),
            }
        }
    }

    impl Drop for Listener {
        fn drop(&mut self) {
            let _ = fs::remove_file(&self.sock_path);
        }
    }

    pub fn connect(server: &str) -> io::Result<Stream> {
        if !valid_server(server) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "invalid mux server name",
            ));
        }
        let dir = runtime_dir()?;
        let sock_path = dir.join(format!("{server}.sock"));
        let stream = UnixStream::connect(sock_path)?;
        stream.set_nonblocking(false)?;
        Ok(Stream(stream))
    }

    pub fn spawn_daemon(exe: &Path, server: &str) -> io::Result<()> {
        let mut cmd = Command::new(exe);
        cmd.args(["--mux", server])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        // SAFETY: setsid() es async-signal-safe y desacopla el demonio de la terminal/sesión padre.
        unsafe {
            cmd.pre_exec(|| {
                let _ = rustix::process::setsid();
                Ok(())
            });
        }
        let _child = cmd.spawn()?;
        Ok(())
    }

    pub fn kill_tree(pid: u32) {
        if let Some(p) = rustix::process::Pid::from_raw(pid as i32) {
            let _ = rustix::process::kill_process_group(p, rustix::process::Signal::HUP);
            let _ = rustix::process::kill_process_group(p, rustix::process::Signal::TERM);
        }
    }
}

#[cfg(not(unix))]
mod imp {
    use super::*;
    use std::net::{TcpListener, TcpStream};
    use subtle::ConstantTimeEq;

    pub struct Stream(TcpStream);

    impl Stream {
        pub fn try_clone(&self) -> io::Result<Self> {
            Ok(Self(self.0.try_clone()?))
        }
        pub fn set_read_timeout(&self, dur: Option<Duration>) -> io::Result<()> {
            self.0.set_read_timeout(dur)
        }
        pub fn set_write_timeout(&self, dur: Option<Duration>) -> io::Result<()> {
            self.0.set_write_timeout(dur)
        }
        pub fn shutdown(&self) {
            let _ = self.0.shutdown(std::net::Shutdown::Both);
        }
    }

    impl Read for Stream {
        fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
            self.0.read(buf)
        }
    }

    impl Write for Stream {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            self.0.write(buf)
        }
        fn flush(&mut self) -> io::Result<()> {
            self.0.flush()
        }
    }

    pub struct Listener {
        inner: TcpListener,
        addr_path: PathBuf,
        token: [u8; 32],
    }

    impl Listener {
        pub fn bind(server: &str) -> io::Result<Option<Self>> {
            if !valid_server(server) {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "invalid mux server name",
                ));
            }
            if connect(server).is_ok() {
                return Ok(None);
            }
            let dir = runtime_dir()?;
            let addr_path = dir.join(format!("{server}.addr"));
            let inner = TcpListener::bind("127.0.0.1:0")?;
            let port = inner.local_addr()?.port();
            let a = *uuid::Uuid::new_v4().as_bytes();
            let b = *uuid::Uuid::new_v4().as_bytes();
            let mut token = [0u8; 32];
            token[..16].copy_from_slice(&a);
            token[16..].copy_from_slice(&b);
            let encoded = data_encoding::HEXLOWER.encode(&token);
            let mut tmp = tempfile::NamedTempFile::new_in(&dir)?;
            writeln!(tmp, "{port} {encoded}")?;
            tmp.persist(&addr_path).map_err(|e| e.error)?;
            inner.set_nonblocking(true)?;
            Ok(Some(Self {
                inner,
                addr_path,
                token,
            }))
        }

        pub fn accept(&self) -> io::Result<Option<Stream>> {
            match self.inner.accept() {
                Ok((mut stream, _)) => {
                    stream.set_nonblocking(false)?;
                    let _ = stream.set_read_timeout(Some(Duration::from_secs(2)));
                    let mut provided = [0u8; 32];
                    stream.read_exact(&mut provided)?;
                    if !bool::from(provided.ct_eq(&self.token)) {
                        return Err(io::Error::new(
                            io::ErrorKind::PermissionDenied,
                            "invalid mux auth token",
                        ));
                    }
                    let _ = stream.set_read_timeout(None);
                    Ok(Some(Stream(stream)))
                }
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => Ok(None),
                Err(e) => Err(e),
            }
        }
    }

    impl Drop for Listener {
        fn drop(&mut self) {
            let _ = fs::remove_file(&self.addr_path);
        }
    }

    pub fn connect(server: &str) -> io::Result<Stream> {
        if !valid_server(server) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "invalid mux server name",
            ));
        }
        let dir = runtime_dir()?;
        let addr_path = dir.join(format!("{server}.addr"));
        let raw = fs::read_to_string(addr_path)?;
        let mut parts = raw.split_whitespace();
        let port: u16 = parts
            .next()
            .and_then(|s| s.parse().ok())
            .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "invalid mux port"))?;
        let token = parts
            .next()
            .and_then(|s| data_encoding::HEXLOWER.decode(s.as_bytes()).ok())
            .filter(|t| t.len() == 32)
            .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "invalid mux token"))?;
        let mut stream = TcpStream::connect(("127.0.0.1", port))?;
        stream.set_nodelay(true)?;
        stream.write_all(&token)?;
        Ok(Stream(stream))
    }

    pub fn spawn_daemon(exe: &Path, server: &str) -> io::Result<()> {
        let mut cmd = Command::new(exe);
        cmd.args(["--mux", server])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const DETACHED_PROCESS: u32 = 0x0000_0008;
            const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            cmd.creation_flags(DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW);
        }
        let _child = cmd.spawn()?;
        Ok(())
    }

    pub fn kill_tree(_pid: u32) {}
}

pub use imp::{Listener, Stream, connect, kill_tree, spawn_daemon};
