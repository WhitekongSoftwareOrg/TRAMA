//! Una vista de la misma instancia. Solo la interfaz local resuelve solicitudes de acceso.
use crossterm::event::{
    Event, KeyCode, KeyEvent, KeyModifiers, MouseButton, MouseEvent, MouseEventKind,
};
use serde_json::{Value, json};
use std::{
    collections::{HashMap, HashSet, VecDeque},
    io::{Read, Write},
    net::{TcpListener, TcpStream},
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, AtomicUsize, Ordering},
        mpsc,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trama_storage::Result;
use tungstenite::{Message, WebSocket, protocol::WebSocketConfig};
fn secret() -> String {
    format!(
        "{}{}",
        uuid::Uuid::new_v4().simple(),
        uuid::Uuid::new_v4().simple()
    )
}
#[derive(Default)]
struct Access {
    tickets: HashMap<String, Instant>,
    sessions: HashSet<String>,
    attempts: VecDeque<Instant>,
    requests: VecDeque<(String, Option<bool>)>,
}
struct Shared {
    host: String,
    active: AtomicBool,
    clients: AtomicUsize,
    access: Mutex<Access>,
    frame: Mutex<String>,
    input: mpsc::SyncSender<(String, Value)>,
}
pub struct Web {
    shared: Arc<Shared>,
    input: mpsc::Receiver<(String, Value)>,
    server: Option<JoinHandle<()>>,
    pub url: String,
}
impl Drop for Web {
    fn drop(&mut self) {
        self.shared.active.store(false, Ordering::Release);
        if let Some(server) = self.server.take() {
            let _ = server.join();
        }
    }
}
fn reserve() -> std::io::Result<Vec<TcpListener>> {
    for _ in 0..5 {
        let v4 = TcpListener::bind(("127.0.0.1", 0))?;
        let port = v4.local_addr()?.port();
        match TcpListener::bind(("::1", port)) {
            Ok(v6) => return Ok(vec![v4, v6]),
            Err(e)
                if e.kind() == std::io::ErrorKind::AddrNotAvailable
                    || e.raw_os_error() == Some(97) =>
            {
                return Ok(vec![v4]);
            }
            Err(e) if e.kind() == std::io::ErrorKind::AddrInUse => continue,
            Err(e) => return Err(e),
        }
    }
    Err(std::io::ErrorKind::AddrInUse.into())
}
impl Web {
    pub fn start() -> Result<Self> {
        let sockets = reserve()?;
        let host = format!("localhost:{}", sockets[0].local_addr()?.port());
        for s in &sockets {
            s.set_nonblocking(true)?
        }
        let url = format!("http://{host}/");
        let (tx, input) = mpsc::sync_channel(128);
        let shared = Arc::new(Shared {
            host,
            active: AtomicBool::new(true),
            clients: AtomicUsize::new(0),
            frame: Default::default(),
            input: tx,
            access: Default::default(),
        });
        let state = shared.clone();
        let server = thread::Builder::new()
            .name("trama-loopback".into())
            .spawn(move || {
                let mut clients: Vec<(TcpStream, JoinHandle<()>)> = vec![];
                while state.active.load(Ordering::Acquire) {
                    clients.retain(|(_, c)| !c.is_finished());
                    for listener in &sockets {
                        if clients.len() < 24
                            && let Ok((socket, peer)) = listener.accept()
                            && peer.ip().is_loopback()
                            && let Ok(copy) = socket.try_clone()
                        {
                            let state = state.clone();
                            clients.push((
                                copy,
                                thread::spawn(move || {
                                    let _ = serve(socket, &state);
                                }),
                            ));
                        }
                    }
                    thread::sleep(Duration::from_millis(20));
                }
                // Un proceso entre fork y exec puede conservar una copia breve del descriptor.
                for listener in sockets {
                    let _ = rustix::net::shutdown(listener, rustix::net::Shutdown::Both);
                }
                for (s, _) in &clients {
                    let _ = s.shutdown(std::net::Shutdown::Both);
                }
                for (_, c) in clients {
                    let _ = c.join();
                }
            })?;
        Ok(Self {
            shared,
            input,
            server: Some(server),
            url,
        })
    }
    pub fn connected(&self) -> bool {
        self.shared.clients.load(Ordering::Acquire) > 0
    }
    pub fn launch(&self) {
        let key = secret();
        if let Ok(mut a) = self.shared.access.lock() {
            a.tickets.retain(|_, t| *t > Instant::now());
            a.tickets
                .insert(key.clone(), Instant::now() + Duration::from_secs(30));
        }
        let url = format!("{}#{key}", self.url);
        let state = self.shared.clone();
        thread::spawn(move || {
            if !std::process::Command::new("xdg-open")
                .arg(url)
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null())
                .status()
                .is_ok_and(|s| s.success())
                && let Ok(mut a) = state.access.lock()
            {
                a.tickets.remove(&key);
            }
        });
    }
    pub fn pending(&self) -> Option<String> {
        self.shared
            .access
            .lock()
            .ok()?
            .requests
            .iter()
            .find(|(_, v)| v.is_none())
            .map(|(r, _)| r.clone())
    }
    pub fn decide(&self, reference: &str, allow: bool) {
        if let Ok(mut a) = self.shared.access.lock()
            && let Some((_, reply)) = a
                .requests
                .iter_mut()
                .find(|(r, _)| r == reference && r.len() == 8)
            && reply.is_none()
        {
            *reply = Some(allow)
        }
    }
    pub fn draw(&self, lines: Vec<String>, width: usize, cursor: (usize, usize)) {
        if !self.connected() {
            return;
        }
        let mut rows = serde_json::Map::new();
        let h = lines.len();
        for (i, line) in lines.into_iter().enumerate() {
            rows.insert(i.to_string(), json!([[line, width, null, null, 0]]));
        }
        if let Ok(mut frame) = self.shared.frame.lock() {
            *frame = json!({"size":[width,h],"rows":rows,"cursor":cursor}).to_string()
        }
    }
    pub fn event(&self, width: u16, height: u16) -> Option<Event> {
        let (token, data) = self.input.try_recv().ok()?;
        let a = self.shared.access.lock().ok()?;
        if !a.sessions.contains(&token) || !a.requests.is_empty() {
            return None;
        }
        input(data, width, height)
    }
}
pub fn approval(reference: &str, en: bool) -> String {
    if en {
        format!("Allow browser access?  {reference}    Ctrl+Y Allow    Esc Deny")
    } else {
        format!("¿Permitir acceso web?  {reference}    Ctrl+Y Permitir    Esc Denegar")
    }
}
fn input(data: Value, w: u16, h: u16) -> Option<Event> {
    let mut mods = KeyModifiers::empty();
    for (key, m) in [
        ("ctrl", KeyModifiers::CONTROL),
        ("shift", KeyModifiers::SHIFT),
        ("alt", KeyModifiers::ALT),
    ] {
        if data[key] == true {
            mods.insert(m)
        }
    }
    if let Some(key) = data["key"].as_str() {
        let code = match key {
            "enter" => KeyCode::Enter,
            "escape" => KeyCode::Esc,
            "tab" => KeyCode::Tab,
            "delete" => KeyCode::Delete,
            "backspace" => KeyCode::Backspace,
            "up" => KeyCode::Up,
            "down" => KeyCode::Down,
            "left" => KeyCode::Left,
            "right" => KeyCode::Right,
            "home" => KeyCode::Home,
            "end" => KeyCode::End,
            "pageup" => KeyCode::PageUp,
            "pagedown" => KeyCode::PageDown,
            _ if key.chars().count() == 1 && !key.chars().next()?.is_control() => {
                KeyCode::Char(key.chars().next()?)
            }
            _ => {
                let n = key.strip_prefix('f')?.parse::<u8>().ok()?;
                if !(1..=12).contains(&n) {
                    return None;
                }
                KeyCode::F(n)
            }
        };
        return Some(Event::Key(KeyEvent::new(code, mods)));
    }
    if data["size"] != json!([w, h]) {
        return None;
    }
    let x = data["x"].as_u64()?;
    let y = data["y"].as_u64()?;
    if x >= w as u64 || y >= h as u64 {
        return None;
    }
    let kind = match data["mouse"].as_str()? {
        "down" => MouseEventKind::Down(MouseButton::Left),
        "up" => MouseEventKind::Up(MouseButton::Left),
        "wheelUp" => MouseEventKind::ScrollUp,
        "wheelDown" => MouseEventKind::ScrollDown,
        "move" if data["held"] == true => MouseEventKind::Drag(MouseButton::Left),
        _ => return None,
    };
    Some(Event::Mouse(MouseEvent {
        kind,
        column: x as u16,
        row: y as u16,
        modifiers: mods,
    }))
}
pub fn config() -> WebSocketConfig {
    WebSocketConfig::default()
        .max_message_size(Some(4096))
        .max_frame_size(Some(4096))
}
fn serve(mut stream: TcpStream, s: &Shared) -> Result<()> {
    stream.set_read_timeout(Some(Duration::from_secs(5)))?;
    stream.set_write_timeout(Some(Duration::from_secs(2)))?;
    let mut buf = [0; 8192];
    let deadline = Instant::now() + Duration::from_secs(5);
    let size = loop {
        let n = stream.peek(&mut buf)?;
        if n == 0 || n == buf.len() || Instant::now() >= deadline {
            return Ok(());
        }
        if let Some(i) = buf[..n].windows(4).position(|w| w == b"\r\n\r\n") {
            break i + 4;
        }
        thread::sleep(Duration::from_millis(5))
    };
    let mut lines = std::str::from_utf8(&buf[..size])?.split("\r\n");
    let request = lines.next().ok_or("http")?;
    let mut headers = HashMap::new();
    for line in lines.take_while(|s| !s.is_empty()) {
        let (k, v) = line.split_once(':').ok_or("header")?;
        if k.trim() != k || headers.insert(k.to_lowercase(), v.trim()).is_some() {
            return Ok(());
        }
    }
    let host = headers.get("host") == Some(&s.host.as_str());
    if host
        && request == "GET /view HTTP/1.1"
        && headers.get("origin") == Some(&format!("http://{}", s.host).as_str())
        && headers.contains_key("upgrade")
    {
        let mut ws =
            tungstenite::accept_with_config(stream, Some(config())).map_err(|_| "handshake")?;
        return view(&mut ws, s);
    }
    let (status, mime, text): (_, _, &[u8]) =
        match (host && !headers.contains_key("upgrade"), request) {
            (true, "GET / HTTP/1.1") => (
                "200 OK",
                "text/html",
                include_bytes!("../../../panel/local.html"),
            ),
            (true, "GET /local.js HTTP/1.1") => (
                "200 OK",
                "text/javascript",
                include_bytes!("../web/local.js"),
            ),
            (true, "GET /client.wasm HTTP/1.1") => (
                "200 OK",
                "application/wasm",
                include_bytes!(concat!(env!("OUT_DIR"), "/client.wasm")),
            ),
            _ => ("403 Forbidden", "text/plain", b"Forbidden"),
        };
    stream.read_exact(&mut buf[..size])?;
    write!(
        stream,
        "HTTP/1.1 {status}\r\nConnection: close\r\nContent-Type: {mime}\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nContent-Security-Policy: default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; connect-src 'self' ws://{}\r\nContent-Length: {}\r\n\r\n",
        s.host,
        text.len()
    )?;
    stream.write_all(text)?;
    Ok(())
}
pub fn timeout(e: &tungstenite::Error) -> bool {
    matches!(e,tungstenite::Error::Io(e) if matches!(e.kind(),std::io::ErrorKind::TimedOut|std::io::ErrorKind::WouldBlock))
}
fn manual(ws: &mut WebSocket<TcpStream>, s: &Shared) -> Result<bool> {
    let now = Instant::now();
    let reference = secret()[..8].to_uppercase();
    {
        let mut a = s.access.lock().map_err(|_| "busy")?;
        a.attempts.retain(|t| t.elapsed() < Duration::from_secs(60));
        if a.attempts.len() >= 5 {
            return Ok(false);
        }
        a.attempts.push_back(now);
        ws.send(Message::text(json!({"request":reference}).to_string()))?;
        a.requests.push_back((reference.clone(), None));
    }
    let allowed = loop {
        if now.elapsed() > Duration::from_secs(60) || !s.active.load(Ordering::Acquire) {
            break false;
        }
        match ws.read() {
            Err(e) if timeout(&e) => (),
            _ => break false,
        }
        let a = s.access.lock().map_err(|_| "busy")?;
        if let Some(reply) = a
            .requests
            .iter()
            .find(|(r, _)| r == &reference)
            .and_then(|(_, v)| *v)
        {
            break reply;
        }
    };
    s.access
        .lock()
        .map_err(|_| "busy")?
        .requests
        .retain(|(r, _)| r != &reference);
    Ok(allowed)
}
fn view(ws: &mut WebSocket<TcpStream>, s: &Shared) -> Result<()> {
    ws.get_ref()
        .set_read_timeout(Some(Duration::from_secs(10)))?;
    let auth: Value = serde_json::from_str(ws.read()?.to_text()?)?;
    ws.get_ref()
        .set_read_timeout(Some(Duration::from_millis(50)))?;
    let authorized = if auth == json!({"request":true}) {
        manual(ws, s)?
    } else {
        let mut a = s.access.lock().map_err(|_| "busy")?;
        if let Some(k) = auth["ticket"].as_str() {
            a.tickets.remove(k).is_some_and(|t| t > Instant::now())
        } else {
            auth["resume"]
                .as_str()
                .is_some_and(|k| a.sessions.remove(k))
        }
    };
    if !authorized {
        return Ok(());
    }
    let token = secret();
    ws.send(Message::text(json!({"resume":token}).to_string()))?;
    s.access
        .lock()
        .map_err(|_| "busy")?
        .sessions
        .insert(token.clone());
    s.clients.fetch_add(1, Ordering::AcqRel);
    let result = frames(ws, s, &token);
    s.clients.fetch_sub(1, Ordering::AcqRel);
    result
}
fn frames(ws: &mut WebSocket<TcpStream>, s: &Shared, token: &str) -> Result<()> {
    let mut last = String::new();
    while s.active.load(Ordering::Acquire) {
        if !s
            .access
            .lock()
            .map_err(|_| "busy")?
            .sessions
            .contains(token)
        {
            break;
        }
        let frame = s.frame.lock().map_err(|_| "busy")?.clone();
        if !frame.is_empty() && last != frame {
            ws.send(Message::text(frame.as_str()))?;
            last = frame
        }
        match ws.read() {
            Ok(Message::Text(text)) => {
                let data = serde_json::from_str(&text)?;
                if s.access.lock().map_err(|_| "busy")?.requests.is_empty() {
                    let _ = s.input.try_send((token.into(), data));
                }
            }
            Ok(Message::Close(_)) => break,
            Err(e) if timeout(&e) => (),
            Err(_) => break,
            _ => (),
        }
    }
    Ok(())
}

#[test]
fn occupied_port_and_drop_are_isolated() -> Result<()> {
    let held = TcpListener::bind(("127.0.0.1", 0))?;
    let a = Web::start()?;
    let b = Web::start()?;
    assert_ne!(a.url, b.url);
    let (_, port) = a.shared.host.split_once(':').unwrap();
    let addr = ("127.0.0.1", port.parse::<u16>()?);
    assert_ne!(addr.1, held.local_addr()?.port());
    drop(a);
    assert!(TcpStream::connect(addr).is_err());
    assert!(TcpStream::connect(&b.shared.host).is_ok());
    assert!(input(json!({"mouse":"down","size":[4,4],"x":2,"y":1}), 5, 4).is_none());
    Ok(())
}
