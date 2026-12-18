//! Conexiones solo acredita presencia. No comparte mensajes, credenciales ni estado de Web.
mod route;
use serde_json::{Value, json};
use std::{
    collections::HashMap,
    net::{TcpListener, TcpStream},
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, Ordering},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use subtle::ConstantTimeEq;
use trama_storage::Result;
use tungstenite::{Message, WebSocket};
#[derive(Default)]
struct State {
    ticket: Option<(String, String, Instant)>,
    clients: HashMap<String, String>,
    attempts: HashMap<String, Vec<Instant>>,
    busy: bool,
    failed: bool,
}
impl State {
    fn issue(&mut self, host: &str, now: Instant) {
        let key = data_encoding::BASE32_NOPAD.encode(uuid::Uuid::new_v4().as_bytes());
        self.ticket = Some((
            format!("T1/{}/{key}", host.replace(':', "/")),
            key,
            now + Duration::from_secs(300),
        ));
        self.busy = false
    }
    fn consume(&mut self, key: &str, now: Instant) -> bool {
        if self.ticket.as_ref().is_some_and(|(_, secret, until)| {
            now < *until && bool::from(secret.as_bytes().ct_eq(key.as_bytes()))
        }) {
            self.ticket = None;
            return true;
        }
        false
    }
    fn permit(&mut self, peer: &str) -> bool {
        self.attempts.retain(|_, times| {
            times.retain(|t| t.elapsed() < Duration::from_secs(60));
            !times.is_empty()
        });
        let times = self.attempts.entry(peer.into()).or_default();
        if times.len() >= 5 {
            return false;
        }
        times.push(Instant::now());
        true
    }
}
#[derive(Default)]
pub struct Connections {
    state: Arc<Mutex<State>>,
    active: Arc<AtomicBool>,
    worker: Option<JoinHandle<()>>,
    instance: String,
}
impl Drop for Connections {
    fn drop(&mut self) {
        self.active.store(false, Ordering::Release);
        if let Some(h) = self.worker.take() {
            let _ = h.join();
        }
    }
}
impl Connections {
    #[cfg(feature = "gpui")]
    pub fn code(&self) -> Option<String> {
        self.state
            .lock()
            .ok()?
            .ticket
            .as_ref()
            .filter(|(_, _, t)| *t > Instant::now())
            .map(|(code, _, _)| code.clone())
    }

    pub fn generate(&mut self) {
        let mut lock = self.state.lock().unwrap();
        if lock.busy {
            return;
        }
        lock.failed = false;
        lock.busy = true;
        lock.ticket = None;
        if self.active.swap(true, Ordering::AcqRel) {
            return;
        }
        let state = self.state.clone();
        let active = self.active.clone();
        if self.instance.is_empty() {
            self.instance = uuid::Uuid::new_v4().simple().to_string()[..16].into()
        }
        let instance = self.instance.clone();
        self.worker = Some(thread::spawn(move || {
            loop {
                let result = run(&state, &active, &instance);
                let mut s = state.lock().unwrap();
                if result.is_ok() && s.busy && active.load(Ordering::Acquire) {
                    continue;
                }
                s.failed = result.is_err();
                s.busy = false;
                s.clients.clear();
                s.ticket = None;
                active.store(false, Ordering::Release);
                break;
            }
        }));
    }
    pub fn text(&self, en: bool) -> String {
        let s = self.state.lock().unwrap();
        let mut text = if en {
            format!("Connected devices · {}", s.clients.len())
        } else {
            format!("Dispositivos conectados · {}", s.clients.len())
        };
        for (id, kind) in &s.clients {
            text.push_str(&format!("\n{kind} · {id}"))
        }
        if s.failed {
            text.push_str(if en {
                "\nCheck Tailscale, MagicDNS, HTTPS and private Serve access."
            } else {
                "\nComprueba Tailscale, MagicDNS, HTTPS y el acceso privado de Serve."
            })
        }
        if s.busy {
            text.push_str(if en {
                "\nChecking…"
            } else {
                "\nComprobando…"
            })
        }
        if let Some((code, _, until)) = &s.ticket
            && *until > Instant::now()
        {
            text.push_str(&format!(
                "\n{code}\n{} s",
                until.saturating_duration_since(Instant::now()).as_secs() + 1
            ))
        }
        text
    }
}
fn run(state: &Mutex<State>, active: &AtomicBool, instance: &str) -> Result<()> {
    let listener = TcpListener::bind(("127.0.0.1", 0))?;
    listener.set_nonblocking(true)?;
    let mut route = route::Route::open(listener.local_addr()?.port(), active)?;
    let mut check = Instant::now();
    let mut clients = Clients::new();
    while active.load(Ordering::Acquire) {
        if check <= Instant::now() || state.lock().unwrap().busy {
            route.check()?;
            check = Instant::now() + Duration::from_secs(1);
            let mut s = state.lock().unwrap();
            if s.busy {
                s.issue(&route.destination, Instant::now())
            }
            if s.ticket
                .as_ref()
                .is_none_or(|(_, _, t)| *t <= Instant::now())
                && clients.is_empty()
            {
                return Ok(());
            }
        }
        if let Ok((socket, _)) = listener.accept()
            && state.lock().unwrap().ticket.is_some()
            && route::trusted(&socket).unwrap_or(false)
            && let Ok((mut ws, kind)) = authenticate(socket, &mut route, state)
        {
            let id = uuid::Uuid::new_v4().simple().to_string()[..12].to_string();
            if ws
                .send(Message::text(
                    json!({"type":"connected","instance":instance,"connection":id}).to_string(),
                ))
                .is_ok()
            {
                ws.get_ref()
                    .set_read_timeout(Some(Duration::from_millis(5)))?;
                state.lock().unwrap().clients.insert(id.clone(), kind);
                clients.insert(id, (ws, Instant::now(), None));
            }
        }
        poll(&mut clients, state);
        thread::sleep(Duration::from_millis(40))
    }
    Ok(())
}
type Clients = HashMap<String, (WebSocket<TcpStream>, Instant, Option<Instant>)>;
fn poll(clients: &mut Clients, state: &Mutex<State>) {
    clients.retain(|id, (ws, last, ping)| {
        let keep = match ws.read() {
            Ok(Message::Pong(_)) => {
                *ping = None;
                true
            }
            Ok(Message::Ping(_)) => ws.flush().is_ok(),
            Err(e) if crate::web::timeout(&e) => true,
            _ => false,
        };
        let mut keep = keep && ping.is_none_or(|t| t.elapsed() < Duration::from_secs(10));
        if last.elapsed() >= Duration::from_secs(15) && ping.is_none() {
            *last = Instant::now();
            *ping = Some(*last);
            keep &= ws.send(Message::Ping(Default::default())).is_ok()
        }
        if !keep {
            state.lock().unwrap().clients.remove(id);
        }
        keep
    });
}
fn origin(s: &str) -> bool {
    let Some(host) = s.strip_prefix("https://") else {
        return false;
    };
    let name = if let Some((name, port)) = host.rsplit_once(':') {
        if port.len() > 5
            || !port.bytes().all(|c| c.is_ascii_digit())
            || port.parse::<u16>().unwrap_or_default() == 0
        {
            return false;
        }
        name
    } else {
        host
    };
    name.len() <= 253 && name.split('.').all(route::label)
}
fn authenticate(
    socket: TcpStream,
    route: &mut route::Route,
    state: &Mutex<State>,
) -> Result<(WebSocket<TcpStream>, String)> {
    use tungstenite::handshake::server::{Request, Response};
    let now = Instant::now();
    socket.set_read_timeout(Some(Duration::from_secs(5)))?;
    socket.set_write_timeout(Some(Duration::from_secs(1)))?;
    let mut source = None;
    let mut web = false;
    let mut ws = tungstenite::accept_hdr_with_config(
        socket,
        |req: &Request, res: Response| {
            let h = req.headers();
            let single = |k: &str| {
                let mut all = h.get_all(k).iter();
                let v = all.next()?.to_str().ok()?;
                all.next().is_none().then_some(v)
            };
            web = h.contains_key("origin");
            if req.uri() == "/trama/v1"
                && single("host") == Some(route.destination.as_str())
                && single("x-forwarded-host") == Some(route.destination.as_str())
                && single("x-forwarded-proto") == Some("https")
                && !h.contains_key("tailscale-funnel-request")
                && (!web || single("origin").is_some_and(origin))
            {
                source = single("x-forwarded-for").map(str::to_owned)
            }
            Ok(res)
        },
        Some(
            crate::web::config()
                .max_message_size(Some(1024))
                .max_frame_size(Some(1024)),
        ),
    )
    .map_err(|_| "handshake")?;
    let source = source.ok_or("source")?;
    let peer = route::peer(&route.check()?, &source).ok_or("peer")?;
    if !state.lock().unwrap().permit(&peer) {
        return Err("limit".into());
    }
    ws.get_ref().set_read_timeout(Some(
        Duration::from_secs(5)
            .checked_sub(now.elapsed())
            .ok_or("deadline")?,
    ))?;
    let Message::Text(text) = ws.read()? else {
        return Err("frame".into());
    };
    let data: Value = serde_json::from_str(&text)?;
    let kind = data["client"].as_str().ok_or("client")?;
    if data.as_object().is_none_or(|v| v.len() != 3)
        || data["type"] != "pair"
        || !(kind == "android" || web && kind == "web")
        || now.elapsed() > Duration::from_secs(5)
    {
        return Err("pair".into());
    }
    let mut s = state.lock().unwrap();
    if !s.consume(data["secret"].as_str().ok_or("secret")?, Instant::now()) {
        return Err("secret".into());
    }
    s.attempts.remove(&peer);
    Ok((ws, kind.into()))
}
#[test]
fn rotation_and_race() {
    let mut s = State::default();
    let now = Instant::now();
    s.issue("device.net.ts.net:8443", now);
    let old = s.ticket.as_ref().unwrap().1.clone();
    assert!(!s.consume(&old, now + Duration::from_secs(300)));
    s.issue("device.net.ts.net:8443", now);
    assert!(!s.consume(&old, now));
    let current = s.ticket.as_ref().unwrap().1.clone();
    let state = Mutex::new(s);
    thread::scope(|scope| {
        let redeem = || {
            state
                .lock()
                .unwrap()
                .consume(&current, now + Duration::from_secs(299))
        };
        let a = scope.spawn(redeem);
        let b = scope.spawn(redeem);
        assert_ne!(a.join().unwrap(), b.join().unwrap())
    });
    assert!(origin("https://app.test:443"));
    assert!(!origin("https://a.test/"));
}

#[test]
fn presence_only_and_disconnect() -> Result<()> {
    use tungstenite::protocol::Role;
    let listener = TcpListener::bind(("127.0.0.1", 0))?;
    let state = Mutex::new(State::default());
    let mut clients = Clients::new();
    let pair = |id: &str, clients: &mut Clients| -> Result<_> {
        let peer = TcpStream::connect(listener.local_addr()?)?;
        let (socket, _) = listener.accept()?;
        for stream in [&peer, &socket] {
            stream.set_read_timeout(Some(Duration::from_millis(100)))?;
        }
        state
            .lock()
            .unwrap()
            .clients
            .insert(id.into(), "android".into());
        clients.insert(
            id.into(),
            (
                WebSocket::from_raw_socket(socket, Role::Server, None),
                Instant::now(),
                None,
            ),
        );
        Ok(WebSocket::from_raw_socket(peer, Role::Client, None))
    };
    let mut a = pair("a", &mut clients)?;
    let mut b = pair("b", &mut clients)?;
    a.send(Message::text("project.open"))?;
    b.send(Message::Ping(Default::default()))?;
    poll(&mut clients, &state);
    assert!(a.read().is_err());
    assert_eq!(b.read()?, Message::Pong(Default::default()));
    assert_eq!(clients.len(), 1);
    assert_eq!(state.lock().unwrap().clients.len(), 1);
    b.close(None)?;
    poll(&mut clients, &state);
    assert!(state.lock().unwrap().clients.is_empty());
    let mut c = pair("c", &mut clients)?;
    drop(clients);
    assert!(c.read().is_err());
    Ok(())
}
