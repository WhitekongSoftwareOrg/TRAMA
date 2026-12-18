//! F12. La confirmación conserva una identidad, nunca un índice de fila.
mod inventory;
use inventory::*;
use rustix::process::{Pid, PidfdFlags, Signal, pidfd_open, pidfd_send_signal};
use std::{
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trama_storage::Result;

#[derive(Default)]
struct Snapshot {
    ports: Option<Ports>,
    docker: Option<Docker>,
}
impl Snapshot {
    fn read() -> Self {
        let worker = thread::spawn(|| docker().ok());
        let ports = ports().ok();
        Self {
            ports,
            docker: worker.join().ok().flatten(),
        }
    }
    fn target(&self, key: &Key) -> Option<Target> {
        match key {
            Key::Container(id) => {
                let d = self.docker.as_ref()?;
                let c = &d.rows.iter().find(|(c, _)| &c.id == id)?.0;
                if c.started.is_empty() {
                    return None;
                }
                Some(Target::Container(d.engine.clone()?, c.clone()))
            }
            Key::Port(ep) => {
                let ports = self.ports.as_ref()?;
                let row = ports.get(ep)?;
                if row.owners.len() > 1
                    || row
                        .owners
                        .iter()
                        .any(|o| o.pid == std::process::id() as i32)
                    || row.unknown && !row.owners.is_empty()
                {
                    return None;
                }
                if let Some(d) = &self.docker
                    && d.engine.as_ref().is_some_and(Engine::local)
                {
                    let mut matches = d.rows.iter().filter(|(c, _)| c.published.contains(ep));
                    if let Some((c, _)) = matches.next() {
                        if matches.next().is_some()
                            || row
                                .owners
                                .iter()
                                .any(|o| !matches!(o.name.as_str(), "docker-proxy" | "rootlesskit"))
                        {
                            return None;
                        }
                        return self.target(&Key::Container(c.id.clone()));
                    }
                }
                let owner = row.owners.first()?;
                if row.unknown
                    || owner.start.is_none()
                    || [
                        "docker",
                        "containerd",
                        "rootlesskit",
                        "vpnkit",
                        "slirp4netns",
                    ]
                    .iter()
                    .any(|s| owner.name.starts_with(s))
                {
                    return None;
                }
                let scope = ports
                    .iter()
                    .filter(|(_, r)| r.owners.contains(owner))
                    .map(|(ep, _)| ep.clone())
                    .collect();
                Some(Target::Process(owner.clone(), scope))
            }
        }
    }
    fn listener(&self, key: &Key) -> Option<Listener> {
        if let Key::Port(ep) = key {
            self.ports.as_ref()?.get(ep).cloned()
        } else {
            None
        }
    }
}
#[derive(Clone, PartialEq)]
enum Key {
    Port(Endpoint),
    Container(String),
}
#[derive(Clone, PartialEq)]
enum Target {
    Process(Owner, Vec<Endpoint>),
    Container(Engine, Container),
}
struct Request {
    key: Key,
    target: Target,
    listener: Option<Listener>,
}
impl Request {
    fn send(&self) -> Result<()> {
        let fd = if let Target::Process(o, _) = &self.target {
            Some(pidfd_open(
                Pid::from_raw(o.pid).ok_or("pid")?,
                PidfdFlags::empty(),
            )?)
        } else {
            None
        };
        let current = Snapshot::read();
        if current.target(&self.key).as_ref() != Some(&self.target)
            || current.listener(&self.key) != self.listener
        {
            return Err("changed".into());
        }
        match &self.target {
            Target::Process(o, _) => {
                if Owner::read(&o.name, o.pid) != *o {
                    return Err("changed".into());
                }
                pidfd_send_signal(fd.ok_or("pidfd")?, Signal::TERM)?
            }
            Target::Container(engine, c) => {
                if &Engine::read()? != engine {
                    return Err("changed".into());
                }
                engine.run(&["stop", &c.id])?;
            }
        }
        Ok(())
    }
    fn stopped(&self, now: &Snapshot) -> bool {
        if let Key::Port(ep) = &self.key
            && now.ports.as_ref().is_none_or(|p| p.contains_key(ep))
        {
            return false;
        }
        match &self.target {
            Target::Process(..) => true,
            Target::Container(e, c) => now.docker.as_ref().is_some_and(|d| {
                d.engine.as_ref() == Some(e) && !d.rows.iter().any(|(x, _)| x.id == c.id)
            }),
        }
    }
    fn execute(self, en: bool) -> (Snapshot, String) {
        if let Err(e) = self.send() {
            let message = match (e.to_string().as_str(), en) {
                ("changed", true) => "Target or ports changed. Select again.",
                ("changed", false) => {
                    "El destino o sus puertos han cambiado. Vuelve a seleccionarlo."
                }
                (_, true) => "Stop failed or could not be verified.",
                (_, false) => "Falló la parada o no se pudo verificar.",
            };
            return (Snapshot::read(), message.into());
        }
        let end = Instant::now() + Duration::from_secs(2);
        loop {
            let now = Snapshot::read();
            if self.stopped(&now) {
                return (
                    now,
                    match (&self.key, en) {
                        (Key::Port(_), true) => "Port released",
                        (Key::Port(_), false) => "Puerto libre",
                        (_, true) => "Container stopped",
                        (_, false) => "Contenedor detenido",
                    }
                    .into(),
                );
            }
            if Instant::now() >= end {
                return (
                    now,
                    if en {
                        "Still active or unverified"
                    } else {
                        "Sigue ocupado o sin verificar"
                    }
                    .into(),
                );
            }
            thread::sleep(Duration::from_millis(150))
        }
    }
}
#[derive(Default)]
pub struct Panel {
    snapshot: Snapshot,
    en: bool,
    pub all: bool,
    pub index: usize,
    request: Option<Request>,
    pending: Option<JoinHandle<(Snapshot, String)>>,
    message: String,
}
impl Panel {
    #[cfg(feature = "gpui")]
    pub fn ready(&self) -> bool {
        self.pending.is_none()
    }
    pub fn show(&mut self, en: bool) {
        self.en = en;
        self.request = None;
        self.all = false;
        self.index = 0;
        self.refresh()
    }
    pub fn refresh(&mut self) {
        if self.pending.is_none() {
            self.message.clear();
            self.pending = Some(thread::spawn(|| (Snapshot::read(), String::new())))
        }
    }
    pub fn poll(&mut self) -> bool {
        if self.pending.as_ref().is_some_and(|h| h.is_finished()) {
            if let Ok((snapshot, message)) = self.pending.take().unwrap().join() {
                self.snapshot = snapshot;
                self.message = message;
                self.step(0)
            }
            return true;
        }
        false
    }
    pub fn title(&self) -> &'static str {
        self.tr("Servicios", "Services")
    }
    fn tr(&self, es: &'static str, en: &'static str) -> &'static str {
        if self.en { en } else { es }
    }
    pub fn info(&self) -> String {
        let mut labels = vec![self.message.as_str()];
        if self.pending.is_some() {
            labels.push(self.tr("Pendiente…", "Pending…"))
        } else {
            if self.snapshot.ports.is_none() {
                labels.push(self.tr("Puertos no disponibles", "Ports unavailable"))
            }
            if self.snapshot.docker.is_none() {
                labels.push(self.tr("Docker no disponible", "Docker unavailable"))
            }
        }
        labels.join("  ")
    }
    fn keys(&self) -> Vec<Key> {
        let mut keys = vec![];
        if let Some(p) = &self.snapshot.ports {
            keys.extend(
                p.keys()
                    .filter(|ep| self.all || dev(ep.0))
                    .cloned()
                    .map(Key::Port),
            )
        }
        if let Some(d) = &self.snapshot.docker {
            keys.extend(d.rows.iter().map(|(c, _)| Key::Container(c.id.clone())))
        }
        keys
    }
    pub fn rows(&self) -> Vec<String> {
        self.keys()
            .iter()
            .map(|key| {
                let label = match key {
                    Key::Port(ep) => {
                        let row = self.snapshot.listener(key).unwrap();
                        let owners = row
                            .owners
                            .iter()
                            .map(|o| {
                                if o.pid == std::process::id() as i32 {
                                    self.tr("Trama (propio)", "Trama (self)").into()
                                } else {
                                    format!("{} · {}", o.name, o.pid)
                                }
                            })
                            .collect::<Vec<_>>()
                            .join(", ");
                        format!("{ep}   {owners}")
                    }
                    Key::Container(id) => {
                        let (c, state) = self
                            .snapshot
                            .docker
                            .as_ref()
                            .unwrap()
                            .rows
                            .iter()
                            .find(|(c, _)| &c.id == id)
                            .unwrap();
                        format!("Docker · {}  {}  {state}  {}", c.name, c.image, c.mapping)
                    }
                };
                let action = match self.snapshot.target(key) {
                    Some(Target::Container(..)) => self.tr("Detener contenedor", "Stop container"),
                    Some(Target::Process(..)) => self.tr("Liberar puerto", "Release port"),
                    None => self.tr("Responsable no verificable", "Unverified owner"),
                };
                format!("{label}    ·    {action}")
            })
            .collect()
    }
    pub fn prompt(&self) -> Option<String> {
        let r = self.request.as_ref()?;
        let (label, scope) = match &r.target {
            Target::Process(o, ports) => (format!("{} · PID {}", o.name, o.pid), ports),
            Target::Container(_, c) => (
                format!(
                    "Docker · {} · {} {}",
                    c.name,
                    c.id,
                    if c.remove {
                        self.tr(
                            "Se eliminará automáticamente al salir",
                            "Will be removed automatically on exit",
                        )
                    } else {
                        ""
                    }
                ),
                &c.published,
            ),
        };
        Some(format!(
            "{label}\n{}\n{}",
            scope
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
                .join(", "),
            self.tr(
                "Ctrl+S Detener    Esc Cancelar",
                "Ctrl+S Stop    Esc Cancel"
            )
        ))
    }
    fn step(&mut self, n: isize) {
        self.index = self
            .index
            .saturating_add_signed(n)
            .min(self.keys().len().saturating_sub(1))
    }
    pub fn key(&mut self, k: &str) -> bool {
        if self.request.is_some() {
            match k {
                "escape" => self.request = None,
                "confirm" => {
                    let req = self.request.take().unwrap();
                    let en = self.en;
                    self.pending = Some(thread::spawn(move || req.execute(en)))
                }
                _ => (),
            }
            return false;
        }
        match k {
            "escape" | "f12" => return true,
            "down" => self.step(1),
            "up" => self.step(-1),
            "tab" | "left" | "right" => {
                self.all = !self.all;
                self.index = 0
            }
            "r" => self.refresh(),
            "enter" if self.pending.is_none() => {
                if let Some(key) = self.keys().get(self.index).cloned() {
                    self.message.clear();
                    if let Some(target) = self.snapshot.target(&key) {
                        self.request = Some(Request {
                            listener: self.snapshot.listener(&key),
                            key,
                            target,
                        })
                    } else {
                        self.message = self
                            .tr(
                                "No se identifica un único responsable verificable",
                                "Cannot verify a single owner",
                            )
                            .into()
                    }
                }
            }
            _ => (),
        }
        false
    }
}
