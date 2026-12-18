use serde_json::{Value, json};
use std::{
    collections::HashMap,
    net::{IpAddr, TcpStream},
    process::{Child, Command, Stdio},
    thread,
    time::{Duration, Instant},
};
use trama_storage::Result;

fn query(args: &[&str]) -> Result<Value> {
    let out = Command::new("timeout")
        .args(["3", "tailscale"])
        .args(args)
        .arg("--json")
        .stdin(Stdio::null())
        .output()?;
    if !out.status.success() {
        return Err("Tailscale".into());
    }
    Ok(serde_json::from_slice(&out.stdout)?)
}
pub(super) fn label(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 63
        && !s.starts_with('-')
        && !s.ends_with('-')
        && s.bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}
fn private(s: &str) -> Option<IpAddr> {
    let ip = s.parse().ok()?;
    match ip {
        IpAddr::V4(v) if v.octets()[0] == 100 && (64..128).contains(&v.octets()[1]) => Some(ip),
        IpAddr::V6(v) if v.segments()[..3] == [0xfd7a, 0x115c, 0xa1e0] => Some(ip),
        _ => None,
    }
}
fn identity(status: &Value) -> Option<(String, IpAddr, Value)> {
    let node = &status["Self"];
    let network = &status["CurrentTailnet"];
    let host = node["DNSName"]
        .as_str()?
        .strip_suffix('.')
        .unwrap_or(node["DNSName"].as_str()?);
    let labels = host.split('.').collect::<Vec<_>>();
    if status["BackendState"] != "Running"
        || node["Online"] != true
        || node["ID"].as_str()?.is_empty()
        || network["MagicDNSEnabled"] != true
        || labels.len() != 4
        || !host.ends_with(".ts.net")
        || !labels.iter().all(|v| label(v))
        || host.split_once('.')?.1 != network["MagicDNSSuffix"]
        || !status["CertDomains"].as_array()?.iter().any(|d| d == host)
    {
        return None;
    }
    Some((
        host.into(),
        private(node["TailscaleIPs"][0].as_str()?)?,
        json!([node["ID"], network["StableID"], network["Name"]]),
    ))
}
fn routes(config: &Value) -> Result<HashMap<u16, (bool, &Value)>> {
    let mut result = HashMap::new();
    if config.get("Foreground").is_some_and(|v| !v.is_object()) {
        return Err("Foreground".into());
    }
    let fg = config["Foreground"]
        .as_object()
        .into_iter()
        .flat_map(|m| m.values());
    for (index, entry) in std::iter::once(config).chain(fg).enumerate() {
        if !entry.is_object()
            || entry
                .get("AllowFunnel")
                .is_some_and(|v| v.as_object().is_none_or(|m| m.values().any(|v| v != false)))
        {
            return Err("Funnel".into());
        }
        for key in ["TCP", "Web"] {
            if let Some(map) = entry.get(key) {
                for dest in map.as_object().ok_or("Serve")?.keys() {
                    let port = if key == "Web" {
                        dest.rsplit_once(':').ok_or("Web")?.1
                    } else {
                        dest
                    }
                    .parse()?;
                    if let Some((_, previous)) = result.insert(port, (index != 0, entry))
                        && !std::ptr::eq(previous, entry)
                    {
                        return Err("Serve".into());
                    }
                }
            }
        }
    }
    Ok(result)
}
pub(super) fn peer(status: &Value, address: &str) -> Option<String> {
    let ip = private(address)?;
    let mut peers = status["Peer"].as_object()?.values().filter(|p| {
        p["TailscaleIPs"]
            .as_array()
            .is_some_and(|ips| ips.iter().any(|a| a.as_str().and_then(private) == Some(ip)))
    });
    let node = peers.next()?;
    if peers.next().is_some()
        || node["ShareeNode"] == true
        || node["InNetworkMap"] != true
        || node["Online"] != true
        || node["DNSName"]
            .as_str()?
            .trim_end_matches('.')
            .split_once('.')?
            .1
            != status["CurrentTailnet"]["MagicDNSSuffix"]
    {
        return None;
    }
    node["ID"]
        .as_str()
        .filter(|s| !s.is_empty())
        .map(str::to_owned)
}
pub(super) fn trusted(socket: &TcpStream) -> Result<bool> {
    let peer = socket.peer_addr()?;
    let local = socket.local_addr()?;
    if !peer.ip().is_loopback() || !local.ip().is_loopback() {
        return Ok(false);
    }
    let source = format!("0100007F:{:04X}", peer.port());
    let target = format!("0100007F:{:04X}", local.port());
    Ok(std::fs::read_to_string("/proc/net/tcp")?
        .lines()
        .any(|line| {
            let parts = line.split_whitespace().collect::<Vec<_>>();
            parts.len() > 7
                && parts[1] == source
                && parts[2] == target
                && parts[3] == "01"
                && parts[7] == "0"
        }))
}
pub(super) struct Route {
    identity: (String, IpAddr, Value),
    port: u16,
    pub destination: String,
    target: String,
    process: Child,
}
impl Drop for Route {
    fn drop(&mut self) {
        let _ = self.process.kill();
        let _ = self.process.wait();
    }
}
impl Route {
    pub fn open(local: u16, active: &std::sync::atomic::AtomicBool) -> Result<Self> {
        let identity = identity(&query(&["status"])?).ok_or("MagicDNS")?;
        let config = query(&["serve", "status"])?;
        let used = routes(&config)?;
        let port = (8443..8453).find(|p| !used.contains_key(p)).ok_or("port")?;
        let destination = format!("{}:{port}", identity.0);
        let target = format!("http://127.0.0.1:{local}");
        let mut cmd = Command::new("tailscale");
        cmd.args(["serve", &format!("--https={port}"), &target])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        use std::os::unix::process::CommandExt;
        let parent = std::process::id();
        // Solo llamadas al sistema seguras entre fork y exec.
        unsafe {
            cmd.pre_exec(move || {
                rustix::process::set_parent_process_death_signal(Some(
                    rustix::process::Signal::TERM,
                ))?;
                if rustix::process::getppid().is_none_or(|p| p.as_raw_pid() as u32 != parent) {
                    return Err(std::io::ErrorKind::Interrupted.into());
                }
                Ok(())
            });
        }
        let mut route = Self {
            identity,
            port,
            destination,
            target,
            process: cmd.spawn()?,
        };
        let deadline = Instant::now() + Duration::from_secs(8);
        while !route.owned()? {
            if !active.load(std::sync::atomic::Ordering::Acquire) || Instant::now() > deadline {
                return Err("Serve".into());
            }
            thread::sleep(Duration::from_millis(100))
        }
        let mut roots = rustls::RootCertStore::empty();
        roots.add_parsable_certificates(rustls_native_certs::load_native_certs().certs);
        // Mantiene el proveedor ring ya usado por GPUI y la validación del almacén del sistema.
        #[allow(deprecated)]
        let config = rustls::ClientConfig::builder_with_provider(std::sync::Arc::new(
            rustls::crypto::ring::default_provider(),
        ))
        .with_safe_default_protocol_versions()?
        .with_root_certificates(roots)
        .with_no_client_auth();
        let mut tls =
            rustls::ClientConnection::new(config.into(), route.identity.0.clone().try_into()?)?;
        let limit = Duration::from_secs(3);
        let mut socket = TcpStream::connect_timeout(&(route.identity.1, port).into(), limit)?;
        socket.set_read_timeout(Some(limit))?;
        socket.set_write_timeout(Some(limit))?;
        tls.complete_io(&mut socket)?;
        route.check()?;
        Ok(route)
    }
    fn owned(&mut self) -> Result<bool> {
        if self.process.try_wait()?.is_some() {
            return Err("Serve".into());
        }
        let config = query(&["serve", "status"])?;
        let map = routes(&config)?;
        let Some((true, entry)) = map.get(&self.port) else {
            return Ok(false);
        };
        Ok(entry["TCP"][self.port.to_string()] == json!({"HTTPS":true})
            && entry["Web"]
                == json!({self.destination.clone():{"Handlers":{"/":{"Proxy":self.target}}}}))
    }
    pub fn check(&mut self) -> Result<Value> {
        let status = query(&["status"])?;
        if identity(&status).as_ref() != Some(&self.identity) || !self.owned()? {
            return Err("Serve".into());
        }
        Ok(status)
    }
}

#[test]
fn shared_and_foreign_routes_are_rejected() {
    let status = json!({"CurrentTailnet":{"MagicDNSSuffix":"trama.ts.net"},"Peer":{"first":{"ID":"test","InNetworkMap":true,"Online":true,"DNSName":"device.trama.ts.net.","TailscaleIPs":["100.70.0.2"]}}});
    assert_eq!(peer(&status, "100.70.0.2").as_deref(), Some("test"));
    let mut other = status.clone();
    other["Peer"]["first"]["ShareeNode"] = json!(true);
    assert!(peer(&other, "100.70.0.2").is_none());
    assert!(peer(&status, "127.0.0.1").is_none());
    assert!(routes(&json!({"Foreground":{"a":{"AllowFunnel":{"a":true}}}})).is_err());
    assert!(routes(&json!({"TCP":{"8443":{}},"Foreground":{"a":{"TCP":{"8443":{}}}}})).is_err());
}
