//! Demonio nativo de sesiones PTY de Trama (reemplaza la dependencia externa de tmux).
pub mod protocol;
mod server;
mod transport;

use serde_json::{Map, Value, json};
use std::{
    collections::BTreeMap,
    env,
    io::{self, Read, Write},
    path::Path,
    thread,
    time::{Duration, Instant},
};
use trama_storage::Result;

pub use server::serve;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SessionInfo {
    pub name: String,
    pub pid: u32,
    pub cols: u16,
    pub rows: u16,
    pub dead: bool,
    pub exit_code: Option<i32>,
    pub clients: Vec<u64>,
}

impl SessionInfo {
    fn from_value(v: &Value) -> Option<Self> {
        Some(Self {
            name: v["name"].as_str()?.to_owned(),
            pid: v["pid"].as_u64()? as u32,
            cols: v["cols"].as_u64()? as u16,
            rows: v["rows"].as_u64()? as u16,
            dead: v["dead"].as_bool()?,
            exit_code: v["exit_code"].as_i64().map(|c| c as i32),
            clients: v["clients"]
                .as_array()
                .map(|a| a.iter().filter_map(Value::as_u64).collect())
                .unwrap_or_default(),
        })
    }
}

pub struct NewSession<'a> {
    pub name: &'a str,
    pub cwd: &'a Path,
    pub cols: u16,
    pub rows: u16,
    pub program: &'a str,
    pub args: &'a [String],
    pub env: BTreeMap<String, String>,
    pub remain_on_failed: bool,
    pub banner: Option<String>,
}

#[allow(dead_code)]
pub struct Attached {
    pub rows: u16,
    pub cols: u16,
    pub client_id: u64,
    pub dead: bool,
    reader: transport::Stream,
    writer: transport::Stream,
}

impl Attached {
    pub fn split(self) -> (AttachedReader, AttachedWriter) {
        (AttachedReader(self.reader), AttachedWriter(self.writer))
    }
}

pub struct AttachedReader(transport::Stream);

impl AttachedReader {
    pub fn next_event(&mut self) -> io::Result<Option<AttachEvent>> {
        match protocol::read_frame(&mut self.0) {
            Ok((protocol::Kind::Data, bytes)) => Ok(Some(AttachEvent::Data(bytes))),
            Ok((protocol::Kind::Exit, payload)) => {
                Ok(Some(AttachEvent::Exit(protocol::parse_exit(&payload)?)))
            }
            Ok(_) => Ok(Some(AttachEvent::Data(Vec::new()))),
            Err(e)
                if matches!(
                    e.kind(),
                    io::ErrorKind::UnexpectedEof
                        | io::ErrorKind::ConnectionReset
                        | io::ErrorKind::BrokenPipe
                        | io::ErrorKind::ConnectionAborted
                ) =>
            {
                Ok(None)
            }
            Err(e) => Err(e),
        }
    }
}

pub struct AttachedWriter(transport::Stream);

impl AttachedWriter {
    pub fn resize(&mut self, rows: u16, cols: u16) -> io::Result<()> {
        protocol::write_resize(&mut self.0, rows, cols)
    }

    pub fn input(&mut self, data: &[u8], paste: bool) -> io::Result<()> {
        protocol::write_input(&mut self.0, data, paste)
    }

    pub fn close(&self) {
        self.0.shutdown();
    }
}

pub enum AttachEvent {
    Data(Vec<u8>),
    Exit(#[allow(dead_code)] i32),
}

fn ensure_running(server: &str) -> Result<transport::Stream> {
    if let Ok(stream) = transport::connect(server) {
        return Ok(stream);
    }
    let exe = env::current_exe()?;
    transport::spawn_daemon(&exe, server)?;
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        if let Ok(stream) = transport::connect(server) {
            return Ok(stream);
        }
        if Instant::now() >= deadline {
            return Err(format!("No se pudo iniciar el servidor de sesiones {server}").into());
        }
        thread::sleep(Duration::from_millis(20));
    }
}

fn call(server: &str, req: Value, auto_start: bool) -> Result<Value> {
    let mut stream = if auto_start {
        ensure_running(server)?
    } else {
        transport::connect(server)?
    };
    let _ = stream.set_read_timeout(Some(Duration::from_secs(10)));
    let _ = stream.set_write_timeout(Some(Duration::from_secs(5)));
    protocol::write_json(&mut stream, &req)?;
    let reply = protocol::read_json(&mut stream)?;
    if reply["ok"].as_bool() == Some(true) {
        Ok(reply)
    } else {
        Err(reply["error"]
            .as_str()
            .unwrap_or("Error en el servidor de sesiones")
            .into())
    }
}

pub fn new_session(server: &str, spec: NewSession<'_>) -> Result<u32> {
    let mut env_map = Map::with_capacity(spec.env.len());
    for (k, v) in spec.env {
        env_map.insert(k, Value::String(v));
    }
    let reply = call(
        server,
        json!({
            "op": "new",
            "name": spec.name,
            "cwd": spec.cwd.to_str().ok_or("Ruta no válida")?,
            "cols": spec.cols,
            "rows": spec.rows,
            "program": spec.program,
            "args": spec.args,
            "env": env_map,
            "remain_on_failed": spec.remain_on_failed,
            "banner": spec.banner,
        }),
        true,
    )?;
    Ok(reply["pid"].as_u64().unwrap_or(0) as u32)
}

pub fn list_sessions(server: &str) -> Result<Vec<SessionInfo>> {
    let reply = match call(server, json!({"op": "list"}), false) {
        Ok(r) => r,
        Err(_) => return Ok(Vec::new()),
    };
    let list = reply["sessions"]
        .as_array()
        .map(|arr| arr.iter().filter_map(SessionInfo::from_value).collect())
        .unwrap_or_default();
    Ok(list)
}

pub fn session_info(server: &str, name: &str) -> Result<Option<SessionInfo>> {
    match call(server, json!({"op": "info", "name": name}), false) {
        Ok(reply) => Ok(SessionInfo::from_value(&reply["session"])),
        Err(_) => Ok(None),
    }
}

pub fn has_session(server: &str, name: &str) -> bool {
    session_info(server, name).ok().flatten().is_some()
}

pub fn kill_session(server: &str, name: &str) -> Result<()> {
    let _ = call(server, json!({"op": "kill", "name": name}), false)?;
    Ok(())
}

pub fn kill_server(server: &str) -> Result<()> {
    let _ = call(server, json!({"op": "kill_server"}), false);
    Ok(())
}

pub fn capture(server: &str, name: &str, size: Option<(u16, u16)>) -> Result<String> {
    let mut req = json!({"op": "capture", "name": name});
    if let Some((cols, rows)) = size {
        req["cols"] = json!(cols.max(1));
        req["rows"] = json!(rows.max(1));
    }
    let reply = call(server, req, false)?;
    Ok(reply["text"].as_str().unwrap_or_default().to_owned())
}

pub fn input(server: &str, name: &str, text: &str, paste: bool) -> Result<()> {
    let encoded = data_encoding::BASE64.encode(text.as_bytes());
    let _ = call(
        server,
        json!({
            "op": "input",
            "name": name,
            "data": encoded,
            "paste": paste,
        }),
        false,
    )?;
    Ok(())
}

pub fn set_option(server: &str, name: &str, key: &str, value: &str) -> Result<()> {
    let _ = call(
        server,
        json!({
            "op": "set_option",
            "name": name,
            "key": key,
            "value": value,
        }),
        false,
    )?;
    Ok(())
}

pub fn get_option(server: &str, name: &str, key: &str) -> Result<Option<String>> {
    let reply = call(
        server,
        json!({
            "op": "get_option",
            "name": name,
            "key": key,
        }),
        false,
    )?;
    Ok(reply["value"].as_str().map(str::to_owned))
}

pub fn attach(server: &str, name: &str, rows: u16, cols: u16) -> Result<Attached> {
    let mut stream = transport::connect(server)?;
    let _ = stream.set_read_timeout(Some(Duration::from_secs(5)));
    protocol::write_json(
        &mut stream,
        &json!({
            "op": "attach",
            "name": name,
            "rows": rows,
            "cols": cols,
        }),
    )?;
    let reply = protocol::read_json(&mut stream)?;
    if reply["ok"].as_bool() != Some(true) {
        return Err(reply["error"]
            .as_str()
            .unwrap_or("No se pudo adjuntar a la sesión")
            .into());
    }
    let _ = stream.set_read_timeout(None);
    let writer = stream.try_clone()?;
    Ok(Attached {
        rows: (reply["rows"].as_u64().unwrap_or(26) as u16).max(1),
        cols: (reply["cols"].as_u64().unwrap_or(90) as u16).max(1),
        client_id: reply["client_id"].as_u64().unwrap_or(0),
        dead: reply["dead"].as_bool().unwrap_or(false),
        reader: stream,
        writer,
    })
}

/// Puente interactivo TTY <-> demonio (usado por VTE de referencia o depuración directa).
pub fn attach_tty(server: &str, name: &str) -> Result<()> {
    let (cols, rows) = crossterm::terminal::size().unwrap_or((90, 26));
    let attached = attach(server, name, rows, cols)?;
    let (mut reader, mut writer) = attached.split();
    let raw = crossterm::terminal::enable_raw_mode().is_ok();
    struct RawGuard(bool);
    impl Drop for RawGuard {
        fn drop(&mut self) {
            if self.0 {
                let _ = crossterm::terminal::disable_raw_mode();
            }
        }
    }
    let _guard = RawGuard(raw);
    let done = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
    let done_in = std::sync::Arc::clone(&done);
    let _in_handle = thread::spawn(move || {
        let mut stdin = io::stdin();
        let mut buf = [0u8; 4096];
        let mut last_size = (cols, rows);
        loop {
            if done_in.load(std::sync::atomic::Ordering::Relaxed) {
                break;
            }
            if let Ok(sz) = crossterm::terminal::size()
                && sz != last_size
            {
                last_size = sz;
                let _ = writer.resize(sz.1, sz.0);
            }
            match stdin.read(&mut buf) {
                Ok(0) => break,
                Ok(n) => {
                    if writer.input(&buf[..n], false).is_err() {
                        break;
                    }
                }
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                Err(_) => break,
            }
        }
        writer.close();
    });

    let mut stdout = io::stdout();
    while let Ok(Some(event)) = reader.next_event() {
        match event {
            AttachEvent::Data(bytes) => {
                if stdout.write_all(&bytes).is_err() || stdout.flush().is_err() {
                    break;
                }
            }
            AttachEvent::Exit(_) => break,
        }
    }
    done.store(true, std::sync::atomic::Ordering::Relaxed);
    Ok(())
}

/// Subcomandos internos de inspección y limpieza (`trama --mux-ctl <server> <op> ...`).
pub fn ctl(server: &str, args: &[String]) -> Result<()> {
    match args.first().map(String::as_str) {
        Some("ls") => {
            for s in list_sessions(server)? {
                println!("{}", s.name);
            }
            Ok(())
        }
        Some("clients") => {
            for s in list_sessions(server)? {
                for id in s.clients {
                    println!("{id}");
                }
            }
            Ok(())
        }
        Some("panes") => {
            let list: Vec<Value> = list_sessions(server)?
                .into_iter()
                .map(|s| {
                    json!({
                        "name": s.name,
                        "pid": s.pid,
                        "cols": s.cols,
                        "rows": s.rows,
                        "dead": s.dead,
                        "clients": s.clients,
                    })
                })
                .collect();
            println!("{}", serde_json::to_string(&list)?);
            Ok(())
        }
        Some("capture") => {
            let name = args.get(1).ok_or("missing session name")?;
            print!("{}", capture(server, name, None)?);
            Ok(())
        }
        Some("new") => {
            let name = args.get(1).ok_or("missing session name")?;
            let cwd = args.get(2).ok_or("missing cwd")?;
            let program = args.get(3).ok_or("missing program")?;
            let rest: Vec<String> = args[4..].to_vec();
            let mut env_map = BTreeMap::new();
            for (k, v) in env::vars() {
                if crate::shell::allowed(&k) {
                    env_map.insert(k, v);
                }
            }
            env_map.insert("TERM".into(), "xterm-256color".into());
            let pid = new_session(
                server,
                NewSession {
                    name,
                    cwd: Path::new(cwd),
                    cols: 90,
                    rows: 26,
                    program,
                    args: &rest,
                    env: env_map,
                    remain_on_failed: false,
                    banner: None,
                },
            )?;
            println!("{pid}");
            Ok(())
        }
        Some("kill-session") => {
            let name = args.get(1).ok_or("missing session name")?;
            kill_session(server, name)
        }
        Some("kill-server") => kill_server(server),
        _ => Err(
            "Uso: trama --mux-ctl <server> <ls|clients|panes|capture|new|kill-session|kill-server>"
                .into(),
        ),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Mutex;

    static MUX_TEST_LOCK: Mutex<()> = Mutex::new(());

    fn start_in_process_server(server: &str) -> thread::JoinHandle<()> {
        let name = server.to_owned();
        let handle = thread::spawn(move || {
            let _ = serve(&name);
        });
        let deadline = Instant::now() + Duration::from_secs(3);
        while Instant::now() < deadline {
            if transport::connect(server).is_ok() {
                return handle;
            }
            thread::sleep(Duration::from_millis(15));
        }
        panic!("mux server failed to start");
    }

    #[test]
    fn session_lifecycle_capture_attach_and_scrollback() -> Result<()> {
        let _guard = MUX_TEST_LOCK.lock().unwrap();
        let dir = tempfile::tempdir()?;
        let server = format!("test-{}", &uuid::Uuid::new_v4().simple().to_string()[..10]);
        let handle = start_in_process_server(&server);

        let mut env_map = BTreeMap::new();
        env_map.insert("TERM".into(), "xterm-256color".into());
        env_map.insert("PATH".into(), env::var("PATH").unwrap_or_default());

        let pid = new_session(
            &server,
            NewSession {
                name: "s1",
                cwd: dir.path(),
                cols: 80,
                rows: 10,
                program: "/bin/sh",
                args: &[
                    "-c".into(),
                    "for i in $(seq 1 15); do echo line-$i; done; exec /bin/sh -i".into(),
                ],
                env: env_map.clone(),
                remain_on_failed: false,
                banner: None,
            },
        )?;
        assert!(pid > 0);
        assert!(has_session(&server, "s1"));

        // Esperar a que las 15 líneas aparezcan.
        let deadline = Instant::now() + Duration::from_secs(4);
        while Instant::now() < deadline {
            if capture(&server, "s1", None)?.contains("line-15") {
                break;
            }
            thread::sleep(Duration::from_millis(25));
        }
        let text = capture(&server, "s1", None)?;
        assert!(text.contains("line-15"), "screen was: {text:?}");

        // Probar attach y verificación de scrollback + entrada + redimensionado.
        let attached = attach(&server, "s1", 0, 0)?;
        assert_eq!((attached.rows, attached.cols), (10, 80));
        let (mut reader, mut writer) = attached.split();
        let mut parser = vt100::Parser::new(10, 80, 2000);
        if let Some(AttachEvent::Data(bytes)) = reader.next_event()? {
            parser.process(&bytes);
        }
        assert!(parser.screen().contents().contains("line-15"));
        parser.screen_mut().set_scrollback(usize::MAX);
        assert!(parser.screen().scrollback() > 0);
        parser.screen_mut().set_scrollback(0);

        writer.resize(20, 100)?;
        writer.input(b"echo hello-mux\r", false)?;
        let deadline = Instant::now() + Duration::from_secs(4);
        while Instant::now() < deadline {
            if capture(&server, "s1", None)?.contains("hello-mux") {
                break;
            }
            thread::sleep(Duration::from_millis(25));
        }
        let info = session_info(&server, "s1")?.unwrap();
        assert_eq!((info.rows, info.cols), (20, 100));
        assert_eq!(info.clients.len(), 1);
        writer.close();
        drop(reader);

        // Verificar que al desconectar el cliente la sesión sigue viva.
        let deadline = Instant::now() + Duration::from_secs(2);
        while Instant::now() < deadline {
            if session_info(&server, "s1")?.is_some_and(|i| i.clients.is_empty()) {
                break;
            }
            thread::sleep(Duration::from_millis(20));
        }
        assert!(session_info(&server, "s1")?.unwrap().clients.is_empty());

        // Probar opciones (@ready).
        set_option(&server, "s1", "@ready", "1")?;
        assert_eq!(get_option(&server, "s1", "@ready")?.as_deref(), Some("1"));

        // Probar remain_on_failed.
        let _ = new_session(
            &server,
            NewSession {
                name: "fail",
                cwd: dir.path(),
                cols: 80,
                rows: 10,
                program: "/bin/sh",
                args: &["-c".into(), "echo boom; exit 7".into()],
                env: env_map,
                remain_on_failed: true,
                banner: None,
            },
        )?;
        let deadline = Instant::now() + Duration::from_secs(3);
        while Instant::now() < deadline {
            if session_info(&server, "fail")?.is_some_and(|i| i.dead) {
                break;
            }
            thread::sleep(Duration::from_millis(20));
        }
        let failed = session_info(&server, "fail")?.unwrap();
        assert!(failed.dead);
        assert_eq!(failed.exit_code, Some(7));
        assert!(capture(&server, "fail", None)?.contains("boom"));

        kill_session(&server, "s1")?;
        assert!(!has_session(&server, "s1"));
        kill_server(&server)?;
        let _ = handle.join();
        Ok(())
    }

    #[test]
    fn shell_panel_status_and_bracketed_paste_without_tmux() -> Result<()> {
        let _guard = MUX_TEST_LOCK.lock().unwrap();
        let dir = tempfile::tempdir()?;
        let data = dir.path().join("data");
        let project = dir.path().join("proj");
        std::fs::create_dir_all(&project)?;
        let mut profile = trama_storage::Profile::open(&data)?;
        let server = profile.server.clone();
        let handle = start_in_process_server(&server);

        // Abrir shell de proyecto y comprobar reutilización.
        let s1 = crate::shell::Shell::open(&mut profile, &project)?;
        let s2 = crate::shell::Shell::open(&mut profile, &project)?;
        assert_eq!(s1.name, s2.name);
        let pid = session_info(&server, &s1.name)?.unwrap().pid;
        assert!(pid > 0);

        // Probar attach de GPUI Panel (si la feature está activa): entrada, redimensionado, detach y reattach.
        #[cfg(feature = "gpui")]
        {
            let mut panel = crate::gpui_view::pty::Panel::attach(&s1)?;
            panel.resize(18, 92);
            let out_file = project.join("out.txt");
            // Esperar a que la shell esté lista y pegar sin ejecutar automáticamente.
            let deadline = Instant::now() + Duration::from_secs(3);
            while Instant::now() < deadline {
                let _ = panel.poll();
                if !capture(&server, &s1.name, None)?.trim().is_empty() {
                    break;
                }
                thread::sleep(Duration::from_millis(25));
            }
            assert!(panel.send("printf 'único' > out.txt", true));
            let deadline = Instant::now() + Duration::from_secs(3);
            while Instant::now() < deadline {
                let _ = panel.poll();
                if capture(&server, &s1.name, None)?.contains("único") {
                    break;
                }
                thread::sleep(Duration::from_millis(25));
            }
            assert!(
                !out_file.exists(),
                "paste should not execute command before Return"
            );
            assert!(panel.send("\r", false));
            let deadline = Instant::now() + Duration::from_secs(4);
            while Instant::now() < deadline {
                let _ = panel.poll();
                if out_file.exists()
                    && std::fs::read_to_string(&out_file).ok().as_deref() == Some("único")
                {
                    break;
                }
                thread::sleep(Duration::from_millis(25));
            }
            assert_eq!(std::fs::read_to_string(&out_file)?, "único");
            let info = session_info(&server, &s1.name)?.unwrap();
            assert_eq!((info.rows, info.cols), (18, 92));
            assert_eq!(info.clients.len(), 1);
            let first_client = info.clients[0];
            drop(panel);

            // Al cerrar el panel, el cliente se desconecta pero el proceso sigue vivo con el mismo PID.
            let deadline = Instant::now() + Duration::from_secs(2);
            while Instant::now() < deadline {
                if session_info(&server, &s1.name)?.is_some_and(|i| i.clients.is_empty()) {
                    break;
                }
                thread::sleep(Duration::from_millis(20));
            }
            let after_drop = session_info(&server, &s1.name)?.unwrap();
            assert_eq!(after_drop.pid, pid);
            assert!(after_drop.clients.is_empty());

            // Re-adjuntar produce un nuevo client_id sobre el mismo PID.
            let panel2 = crate::gpui_view::pty::Panel::attach(&s1)?;
            let reattached = session_info(&server, &s1.name)?.unwrap();
            assert_eq!(reattached.pid, pid);
            assert_eq!(reattached.clients.len(), 1);
            assert_ne!(reattached.clients[0], first_client);
            drop(panel2);
        }

        // Probar pantalla e input desde el modo terminal (Ratatui).
        s1.input("printf 'hola-tui' >> out.txt\r", false)?;
        let deadline = Instant::now() + Duration::from_secs(4);
        let out_file = project.join("out.txt");
        while Instant::now() < deadline {
            if std::fs::read_to_string(&out_file)
                .map(|s| s.contains("hola-tui"))
                .unwrap_or(false)
            {
                break;
            }
            thread::sleep(Duration::from_millis(25));
        }
        let screen = s1.screen(116, 30)?;
        assert!(
            screen.contains("hola-tui") || std::fs::read_to_string(&out_file)?.contains("hola-tui")
        );
        assert_eq!(session_info(&server, &s1.name)?.unwrap().cols, 116);

        // Probar detección de estado de agente (status::agents) sobre sesión del demonio.
        let mut env_map = BTreeMap::new();
        env_map.insert("TERM".into(), "xterm-256color".into());
        env_map.insert("PATH".into(), env::var("PATH").unwrap_or_default());
        new_session(
            &server,
            NewSession {
                name: "cx-agent1",
                cwd: &project,
                cols: 80,
                rows: 10,
                program: "/bin/sh",
                args: &["-c".into(), "printf 'Esc to interrupt\\n'; sleep 20".into()],
                env: env_map,
                remain_on_failed: false,
                banner: None,
            },
        )?;
        profile.transaction(|tx| {
            tx.execute(
                "INSERT INTO agents(name,project,mode,spec,initial,tool) VALUES('cx-agent1',?,'develop','changes/demo','[]','codex')",
                [project.to_str().unwrap()],
            )?;
            Ok(())
        })?;
        let deadline = Instant::now() + Duration::from_secs(3);
        let mut detected = false;
        while Instant::now() < deadline {
            let states = profile.transaction(|tx| crate::status::agents(tx, &project, &server))?;
            if states.get("changes/demo") == Some(&trama_core::catalog::AgentState::Working) {
                detected = true;
                break;
            }
            thread::sleep(Duration::from_millis(25));
        }
        assert!(
            detected,
            "agent Working state was not detected from mux capture"
        );

        kill_server(&server)?;
        let _ = handle.join();
        Ok(())
    }
}
