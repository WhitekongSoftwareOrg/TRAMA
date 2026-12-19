use crate::mux::{protocol, transport};
use portable_pty::{ChildKiller, CommandBuilder, MasterPty, PtySize, native_pty_system};
use serde_json::{Value, json};
use std::{
    collections::HashMap,
    io::{Read, Write},
    path::Path,
    sync::{
        Arc, Condvar, Mutex,
        atomic::{AtomicBool, AtomicU64, Ordering},
        mpsc::{self, SyncSender, TrySendError},
    },
    thread,
    time::{Duration, Instant},
};
use trama_storage::Result;

const SCROLLBACK: usize = 2000;

enum ServerMsg {
    Data(Vec<u8>),
    Exit(i32),
}

struct SessionState {
    cols: u16,
    rows: u16,
    dead: bool,
    exit_code: Option<i32>,
    parser: vt100::Parser,
    master: Box<dyn MasterPty + Send>,
    clients: HashMap<u64, SyncSender<ServerMsg>>,
    options: HashMap<String, String>,
}

struct Session {
    name: String,
    pid: u32,
    remain_on_failed: bool,
    state: Mutex<SessionState>,
    writer: Mutex<Box<dyn Write + Send>>,
    killer: Mutex<Box<dyn ChildKiller + Send + Sync>>,
    reader_done: (Mutex<bool>, Condvar),
}

impl Session {
    fn resize(&self, rows: u16, cols: u16) {
        let rows = rows.max(1);
        let cols = cols.max(1);
        let mut state = self.state.lock().unwrap();
        if (state.rows, state.cols) != (rows, cols) {
            let _ = state.master.resize(PtySize {
                rows,
                cols,
                pixel_width: 0,
                pixel_height: 0,
            });
            state.parser.screen_mut().set_size(rows, cols);
            state.rows = rows;
            state.cols = cols;
        }
    }

    fn write_input(&self, data: &[u8], paste: bool) -> std::io::Result<()> {
        let bracketed = if paste {
            self.state.lock().unwrap().parser.screen().bracketed_paste()
        } else {
            false
        };
        let mut writer = self.writer.lock().unwrap();
        if bracketed {
            writer.write_all(b"\x1b[200~")?;
            for &b in data {
                if b != 0x1b {
                    writer.write_all(&[b])?;
                }
            }
            writer.write_all(b"\x1b[201~")?;
        } else {
            writer.write_all(data)?;
        }
        writer.flush()
    }

    fn kill(&self) {
        if self.pid > 0 {
            transport::kill_tree(self.pid);
        }
        if let Ok(mut killer) = self.killer.lock() {
            let _ = killer.kill();
        }
        if let Ok(mut state) = self.state.lock() {
            state.dead = true;
            state.clients.clear();
        }
    }

    fn info_json(&self) -> Value {
        let state = self.state.lock().unwrap();
        let mut client_ids: Vec<u64> = state.clients.keys().copied().collect();
        client_ids.sort_unstable();
        json!({
            "name": self.name,
            "pid": self.pid,
            "cols": state.cols,
            "rows": state.rows,
            "dead": state.dead,
            "exit_code": state.exit_code,
            "clients": client_ids,
        })
    }
}

struct Registry {
    server: String,
    sessions: Mutex<HashMap<String, Arc<Session>>>,
    had_session: AtomicBool,
    empty_since: Mutex<Option<Instant>>,
    shutdown: AtomicBool,
    next_client: AtomicU64,
}

impl Registry {
    fn new(server: String) -> Self {
        Self {
            server,
            sessions: Mutex::new(HashMap::new()),
            had_session: AtomicBool::new(false),
            empty_since: Mutex::new(None),
            shutdown: AtomicBool::new(false),
            next_client: AtomicU64::new(1),
        }
    }

    fn mark_empty_if_needed(&self, sessions: &HashMap<String, Arc<Session>>) {
        let mut empty = self.empty_since.lock().unwrap();
        if sessions.is_empty() {
            if empty.is_none() {
                *empty = Some(Instant::now());
            }
        } else {
            *empty = None;
        }
    }

    fn remove_session(&self, name: &str, expected: Option<&Arc<Session>>) -> Option<Arc<Session>> {
        let mut map = self.sessions.lock().unwrap();
        if let Some(target) = expected
            && !map.get(name).is_some_and(|cur| Arc::ptr_eq(cur, target))
        {
            return None;
        }
        let removed = map.remove(name);
        self.mark_empty_if_needed(&map);
        removed
    }

    fn kill_all(&self) {
        let list: Vec<Arc<Session>> = {
            let mut map = self.sessions.lock().unwrap();
            let values = map.values().cloned().collect();
            map.clear();
            self.mark_empty_if_needed(&map);
            values
        };
        for session in list {
            session.kill();
        }
    }
}

fn snapshot(parser: &mut vt100::Parser) -> Vec<u8> {
    let mut out = Vec::new();
    let (rows, cols) = parser.screen().size();
    if parser.screen().alternate_screen() {
        // state_formatted restaura modos de entrada, pero no selecciona la pantalla alternativa.
        out.extend_from_slice(b"\x1b[?1049h");
    } else if rows > 0 && cols > 0 {
        parser.screen_mut().set_scrollback(usize::MAX);
        let sb = parser.screen().scrollback();
        if sb > 0 {
            for k in (1..=sb).rev() {
                parser.screen_mut().set_scrollback(k);
                if let Some(row_bytes) = parser.screen().rows_formatted(0, cols).next() {
                    out.extend_from_slice(&row_bytes);
                }
                out.extend_from_slice(b"\x1b[0m\r\n");
            }
            for _ in 0..rows.saturating_sub(1) {
                out.extend_from_slice(b"\r\n");
            }
        }
        parser.screen_mut().set_scrollback(0);
    }
    out.extend_from_slice(&parser.screen().state_formatted());
    out
}

pub fn serve(server: &str) -> Result<()> {
    let Some(listener) = transport::Listener::bind(server)? else {
        return Ok(());
    };
    let registry = Arc::new(Registry::new(server.to_owned()));
    loop {
        if registry.shutdown.load(Ordering::Relaxed) {
            registry.kill_all();
            break;
        }
        match listener.accept() {
            Ok(Some(stream)) => {
                let reg = Arc::clone(&registry);
                let _ = thread::Builder::new()
                    .name("trama-mux-conn".into())
                    .spawn(move || handle_connection(reg, stream));
            }
            Ok(None) => {
                if registry.had_session.load(Ordering::Relaxed) {
                    let is_empty = registry.sessions.lock().unwrap().is_empty();
                    let expired = is_empty
                        && registry
                            .empty_since
                            .lock()
                            .unwrap()
                            .is_some_and(|t| t.elapsed() >= Duration::from_secs(2));
                    if expired {
                        break;
                    }
                }
                thread::sleep(Duration::from_millis(15));
            }
            Err(_) => {
                thread::sleep(Duration::from_millis(25));
            }
        }
    }
    Ok(())
}

fn handle_connection(registry: Arc<Registry>, mut stream: transport::Stream) {
    let _ = stream.set_read_timeout(Some(Duration::from_secs(10)));
    let Ok(req) = protocol::read_json(&mut stream) else {
        return;
    };
    let op = req["op"].as_str().unwrap_or("");
    if op == "attach" {
        let _ = stream.set_read_timeout(None);
        handle_attach(registry, stream, &req);
        return;
    }
    let reply = match op {
        "ping" => json!({"ok": true}),
        "new" => handle_new(&registry, &req),
        "list" => {
            let list: Vec<Value> = {
                let map = registry.sessions.lock().unwrap();
                let mut entries: Vec<_> = map.values().cloned().collect();
                entries.sort_by(|a, b| a.name.cmp(&b.name));
                entries.into_iter().map(|s| s.info_json()).collect()
            };
            json!({"ok": true, "sessions": list})
        }
        "info" => {
            let name = req["name"].as_str().unwrap_or("");
            let session = registry.sessions.lock().unwrap().get(name).cloned();
            match session {
                Some(s) => json!({"ok": true, "session": s.info_json()}),
                None => json!({"ok": false, "error": "session not found"}),
            }
        }
        "kill" => {
            let name = req["name"].as_str().unwrap_or("");
            match registry.remove_session(name, None) {
                Some(s) => {
                    s.kill();
                    json!({"ok": true})
                }
                None => json!({"ok": false, "error": "session not found"}),
            }
        }
        "resize" => {
            let name = req["name"].as_str().unwrap_or("");
            let cols = req["cols"].as_u64().unwrap_or(0) as u16;
            let rows = req["rows"].as_u64().unwrap_or(0) as u16;
            let session = registry.sessions.lock().unwrap().get(name).cloned();
            match session {
                Some(s) => {
                    s.resize(rows, cols);
                    json!({"ok": true})
                }
                None => json!({"ok": false, "error": "session not found"}),
            }
        }
        "capture" => {
            let name = req["name"].as_str().unwrap_or("");
            let cols = req["cols"].as_u64().map(|v| v as u16);
            let rows = req["rows"].as_u64().map(|v| v as u16);
            let session = registry.sessions.lock().unwrap().get(name).cloned();
            match session {
                Some(s) => {
                    if let (Some(c), Some(r)) = (cols, rows) {
                        s.resize(r, c);
                    }
                    let state = s.state.lock().unwrap();
                    let screen = state.parser.screen();
                    json!({
                        "ok": true,
                        "text": screen.contents(),
                        "cols": state.cols,
                        "rows": state.rows,
                        "dead": state.dead,
                    })
                }
                None => json!({"ok": false, "error": "session not found"}),
            }
        }
        "input" => {
            let name = req["name"].as_str().unwrap_or("");
            let paste = req["paste"].as_bool().unwrap_or(false);
            let encoded = req["data"].as_str().unwrap_or("");
            let session = registry.sessions.lock().unwrap().get(name).cloned();
            match (session, data_encoding::BASE64.decode(encoded.as_bytes())) {
                (Some(s), Ok(bytes)) => match s.write_input(&bytes, paste) {
                    Ok(()) => json!({"ok": true}),
                    Err(e) => json!({"ok": false, "error": e.to_string()}),
                },
                (None, _) => json!({"ok": false, "error": "session not found"}),
                (_, Err(_)) => json!({"ok": false, "error": "invalid base64"}),
            }
        }
        "set_option" => {
            let name = req["name"].as_str().unwrap_or("");
            let key = req["key"].as_str().unwrap_or("");
            let value = req["value"].as_str().unwrap_or("");
            let session = registry.sessions.lock().unwrap().get(name).cloned();
            match session {
                Some(s) => {
                    s.state
                        .lock()
                        .unwrap()
                        .options
                        .insert(key.to_owned(), value.to_owned());
                    json!({"ok": true})
                }
                None => json!({"ok": false, "error": "session not found"}),
            }
        }
        "get_option" => {
            let name = req["name"].as_str().unwrap_or("");
            let key = req["key"].as_str().unwrap_or("");
            let session = registry.sessions.lock().unwrap().get(name).cloned();
            match session {
                Some(s) => {
                    let value = s.state.lock().unwrap().options.get(key).cloned();
                    json!({"ok": true, "value": value})
                }
                None => json!({"ok": false, "error": "session not found"}),
            }
        }
        "kill_server" => {
            registry.shutdown.store(true, Ordering::Relaxed);
            registry.kill_all();
            json!({"ok": true})
        }
        _ => json!({"ok": false, "error": "unknown op"}),
    };
    let _ = protocol::write_json(&mut stream, &reply);
}

fn handle_new(registry: &Arc<Registry>, req: &Value) -> Value {
    let Some(name) = req["name"].as_str().filter(|s| !s.is_empty()) else {
        return json!({"ok": false, "error": "missing session name"});
    };
    let Some(program) = req["program"].as_str().filter(|s| !s.is_empty()) else {
        return json!({"ok": false, "error": "missing program"});
    };
    let cwd = req["cwd"].as_str().unwrap_or(".");
    let cols = (req["cols"].as_u64().unwrap_or(90) as u16).max(1);
    let rows = (req["rows"].as_u64().unwrap_or(26) as u16).max(1);
    let remain_on_failed = req["remain_on_failed"].as_bool().unwrap_or(false);
    let banner = req["banner"].as_str();

    {
        let map = registry.sessions.lock().unwrap();
        if map.contains_key(name) {
            return json!({"ok": false, "error": format!("duplicate session: {name}")});
        }
    }

    if !Path::new(cwd).is_dir() {
        return json!({"ok": false, "error": format!("invalid working directory: {cwd}")});
    }

    let pair = match native_pty_system().openpty(PtySize {
        rows,
        cols,
        pixel_width: 0,
        pixel_height: 0,
    }) {
        Ok(p) => p,
        Err(e) => return json!({"ok": false, "error": e.to_string()}),
    };

    let mut cmd = CommandBuilder::new(program);
    cmd.cwd(cwd);
    cmd.env_clear();
    if let Some(envs) = req["env"].as_object() {
        for (k, v) in envs {
            if let Some(val) = v.as_str() {
                cmd.env(k, val);
            }
        }
    }
    cmd.env("TRAMA_MUX", &registry.server);
    cmd.env("TRAMA_MUX_SESSION", name);
    if let Some(args) = req["args"].as_array() {
        for arg in args {
            if let Some(s) = arg.as_str() {
                cmd.arg(s);
            }
        }
    }

    let mut child = match pair.slave.spawn_command(cmd) {
        Ok(c) => c,
        Err(e) => return json!({"ok": false, "error": e.to_string()}),
    };
    // Cerrar el extremo esclavo en el demonio para recibir EOF al salir el proceso hijo.
    drop(pair.slave);

    let pid = child.process_id().unwrap_or(0);
    let killer = child.clone_killer();
    let mut reader = match pair.master.try_clone_reader() {
        Ok(r) => r,
        Err(e) => {
            let _ = child.kill();
            let _ = child.wait();
            return json!({"ok": false, "error": e.to_string()});
        }
    };
    let writer = match pair.master.take_writer() {
        Ok(w) => w,
        Err(e) => {
            let _ = child.kill();
            let _ = child.wait();
            return json!({"ok": false, "error": e.to_string()});
        }
    };

    let mut parser = vt100::Parser::new(rows, cols, SCROLLBACK);
    if let Some(text) = banner {
        parser.process(text.as_bytes());
        parser.process(b"\r\n");
    }

    let session = Arc::new(Session {
        name: name.to_owned(),
        pid,
        remain_on_failed,
        state: Mutex::new(SessionState {
            cols,
            rows,
            dead: false,
            exit_code: None,
            parser,
            master: pair.master,
            clients: HashMap::new(),
            options: HashMap::new(),
        }),
        writer: Mutex::new(writer),
        killer: Mutex::new(killer),
        reader_done: (Mutex::new(false), Condvar::new()),
    });

    {
        let mut map = registry.sessions.lock().unwrap();
        if map.contains_key(name) {
            drop(map);
            session.kill();
            let _ = child.wait();
            return json!({"ok": false, "error": format!("duplicate session: {name}")});
        }
        map.insert(name.to_owned(), Arc::clone(&session));
        registry.had_session.store(true, Ordering::Relaxed);
        *registry.empty_since.lock().unwrap() = None;
    }

    // Hilo lector de salida PTY.
    let read_session = Arc::clone(&session);
    let _ = thread::Builder::new()
        .name(format!("trama-pty-r-{name}"))
        .spawn(move || {
            let mut buf = [0u8; 8192];
            loop {
                match reader.read(&mut buf) {
                    Ok(0) => break,
                    Ok(n) => {
                        let chunk = &buf[..n];
                        let mut state = read_session.state.lock().unwrap();
                        state.parser.process(chunk);
                        if !state.clients.is_empty() {
                            let data = chunk.to_vec();
                            state.clients.retain(|_, tx| {
                                !matches!(
                                    tx.try_send(ServerMsg::Data(data.clone())),
                                    Err(TrySendError::Disconnected(_))
                                )
                            });
                        }
                    }
                    Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
                    Err(_) => break,
                }
            }
            let (lock, cvar) = &read_session.reader_done;
            *lock.lock().unwrap() = true;
            cvar.notify_all();
        });

    // Hilo vigilante del proceso hijo.
    let wait_session = Arc::clone(&session);
    let wait_reg = Arc::clone(registry);
    let wait_name = name.to_owned();
    let _ = thread::Builder::new()
        .name(format!("trama-pty-w-{name}"))
        .spawn(move || {
            let code = match child.wait() {
                Ok(status) => status.exit_code() as i32,
                Err(_) => -1,
            };
            // Dejar drenar la salida final del buffer del kernel antes de cerrar la sesión.
            let (lock, cvar) = &wait_session.reader_done;
            let done = lock.lock().unwrap();
            if !*done {
                let _ = cvar.wait_timeout(done, Duration::from_millis(150));
            }
            let keep = wait_session.remain_on_failed && code != 0;
            {
                let mut state = wait_session.state.lock().unwrap();
                state.dead = true;
                state.exit_code = Some(code);
                for tx in state.clients.values() {
                    let _ = tx.try_send(ServerMsg::Exit(code));
                }
                if !keep {
                    state.clients.clear();
                }
            }
            if !keep {
                wait_reg.remove_session(&wait_name, Some(&wait_session));
            }
        });

    json!({"ok": true, "pid": pid, "name": name})
}

fn handle_attach(registry: Arc<Registry>, mut stream: transport::Stream, req: &Value) {
    let name = req["name"].as_str().unwrap_or("");
    let req_cols = req["cols"].as_u64().unwrap_or(0) as u16;
    let req_rows = req["rows"].as_u64().unwrap_or(0) as u16;

    let Some(session) = registry.sessions.lock().unwrap().get(name).cloned() else {
        let _ = protocol::write_json(
            &mut stream,
            &json!({"ok": false, "error": "session not found"}),
        );
        return;
    };

    let client_id = registry.next_client.fetch_add(1, Ordering::Relaxed);
    let (tx, rx) = mpsc::sync_channel::<ServerMsg>(256);

    let (rows, cols, dead, exit_code, initial) = {
        let mut state = session.state.lock().unwrap();
        if req_rows > 0 && req_cols > 0 && (state.rows, state.cols) != (req_rows, req_cols) {
            let _ = state.master.resize(PtySize {
                rows: req_rows,
                cols: req_cols,
                pixel_width: 0,
                pixel_height: 0,
            });
            state.parser.screen_mut().set_size(req_rows, req_cols);
            state.rows = req_rows;
            state.cols = req_cols;
        }
        let initial = snapshot(&mut state.parser);
        state.clients.insert(client_id, tx);
        (state.rows, state.cols, state.dead, state.exit_code, initial)
    };

    let Ok(mut writer_stream) = stream.try_clone() else {
        session.state.lock().unwrap().clients.remove(&client_id);
        return;
    };

    if protocol::write_json(
        &mut writer_stream,
        &json!({
            "ok": true,
            "rows": rows,
            "cols": cols,
            "client_id": client_id,
            "dead": dead,
        }),
    )
    .is_err()
    {
        session.state.lock().unwrap().clients.remove(&client_id);
        return;
    }

    if !initial.is_empty()
        && protocol::write_frame(&mut writer_stream, protocol::Kind::Data, &initial).is_err()
    {
        session.state.lock().unwrap().clients.remove(&client_id);
        return;
    }
    if dead && protocol::write_exit(&mut writer_stream, exit_code.unwrap_or(-1)).is_err() {
        session.state.lock().unwrap().clients.remove(&client_id);
        return;
    }

    let shutdown_stream = writer_stream.try_clone().ok();
    let writer_handle = thread::Builder::new()
        .name(format!("trama-mux-w-{client_id}"))
        .spawn(move || {
            for msg in rx {
                let res = match msg {
                    ServerMsg::Data(bytes) => {
                        protocol::write_frame(&mut writer_stream, protocol::Kind::Data, &bytes)
                    }
                    ServerMsg::Exit(code) => protocol::write_exit(&mut writer_stream, code),
                };
                if res.is_err() {
                    break;
                }
            }
            writer_stream.shutdown();
        });

    loop {
        match protocol::read_frame(&mut stream) {
            Ok((protocol::Kind::Resize, payload)) => {
                if let Ok((r, c)) = protocol::parse_resize(&payload) {
                    session.resize(r, c);
                }
            }
            Ok((protocol::Kind::Input, payload)) => {
                if let Ok((paste, data)) = protocol::parse_input(&payload) {
                    let _ = session.write_input(data, paste);
                }
            }
            Ok(_) => {}
            Err(_) => break,
        }
    }

    session.state.lock().unwrap().clients.remove(&client_id);
    if let Some(s) = shutdown_stream {
        s.shutdown();
    }
    if let Ok(h) = writer_handle {
        let _ = h.join();
    }
}

#[cfg(test)]
mod snapshot_tests {
    use super::*;

    #[test]
    fn reattach_restores_deep_history_and_live_output() {
        let mut server = vt100::Parser::new(5, 40, SCROLLBACK);
        for i in 0..120 {
            server.process(format!("line-{i}\r\n").as_bytes());
        }
        let mut client = vt100::Parser::new(5, 40, SCROLLBACK);
        client.process(&snapshot(&mut server));
        assert_eq!(client.screen().contents(), server.screen().contents());
        client.screen_mut().set_scrollback(usize::MAX);
        assert_eq!(
            client.screen().contents(),
            "line-0\nline-1\nline-2\nline-3\nline-4"
        );
        client.screen_mut().set_scrollback(0);
        client.process(b"live");
        assert!(client.screen().contents().ends_with("live"));
    }

    #[test]
    fn reattach_keeps_agent_input_modes() {
        let mut server = vt100::Parser::new(5, 40, SCROLLBACK);
        server.process(b"\x1b[?1049h\x1b[?2004h\x1b[?1000h\x1b[?1006hagent");
        let mut client = vt100::Parser::new(5, 40, SCROLLBACK);
        client.process(&snapshot(&mut server));
        assert!(client.screen().alternate_screen());
        assert!(client.screen().bracketed_paste());
        assert_eq!(
            client.screen().mouse_protocol_mode(),
            vt100::MouseProtocolMode::PressRelease
        );
        assert_eq!(
            client.screen().mouse_protocol_encoding(),
            vt100::MouseProtocolEncoding::Sgr
        );
        assert_eq!(client.screen().contents(), "agent");
        client.process(b"\x1b[?1049l");
        assert!(!client.screen().alternate_screen());
    }
}
