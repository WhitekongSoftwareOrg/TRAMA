use super::*;
use chrono::{DateTime, SecondsFormat, Utc};
use rusqlite::{OptionalExtension, params};
use sha2::{Digest, Sha256};
use std::os::unix::fs::MetadataExt;
fn digest(value: &str) -> String {
    format!("{:x}", Sha256::digest(value.as_bytes()))
}
fn instant(t: DateTime<Utc>) -> String {
    t.to_rfc3339_opts(SecondsFormat::Micros, false)
}
fn scope(b: &Binding) -> String {
    let s = &b.scope;
    digest(&json!([s.phase, s.project, s.folder, s.key]).to_string())
}
fn generation(b: &Binding) -> &str {
    match &b.origin {
        Origin::Agent { generation, .. } => generation,
        _ => "",
    }
}
fn destination(app: &Workspace, b: &Binding, args: &Value) -> Option<String> {
    let Some(i) = target(app, &b.scope, args).ok()? else {
        return Some(digest("instance"));
    };
    let p = app.tabs[i].borrow();
    let root = if b.scope.key.is_empty() {
        &p.path
    } else {
        &b.scope.folder
    };
    let meta = root.metadata().ok()?;
    Some(digest(
        &json!([p.id, root, meta.dev(), meta.ino(), args["entry"]]).to_string(),
    ))
}
fn retire(db: &Connection, instance: &str, reason: &str) -> Local<()> {
    db.execute("UPDATE scheduled_actions SET state=CASE WHEN state='running' THEN 'unknown' ELSE 'cancelled' END,result=? WHERE instance=? AND state IN ('pending','running','awaiting_user')",params![json!({"reason":reason}).to_string(),instance])?;
    Ok(())
}
impl Drop for Control {
    fn drop(&mut self) {
        if let Ok(db) = self.db() {
            let _ = retire(&db, &self.instance, "closed");
        }
    }
}
impl Control {
    fn db(&self) -> Local<Connection> {
        let db = Connection::open_with_flags(&self.database, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.busy_timeout(Duration::from_millis(150))?;
        Ok(db)
    }
    pub(super) fn recover(&self) -> Local<()> {
        let db = self.db()?;
        let mut q=db.prepare("SELECT DISTINCT instance,pid,stamp FROM scheduled_actions WHERE state IN ('pending','running','awaiting_user')")?;
        let rows = q
            .query_map([], |r| {
                Ok((
                    r.get::<_, String>(0)?,
                    r.get::<_, u32>(1)?,
                    r.get::<_, String>(2)?,
                ))
            })?
            .collect::<rusqlite::Result<Vec<_>>>()?;
        for (instance, pid, stamp) in rows {
            if process(pid).is_some_and(|(_, s)| s != stamp)
                || !Path::new(&format!("/proc/{pid}")).exists()
            {
                retire(&db, &instance, "interrupted")?
            }
        }
        Ok(())
    }
    pub(super) fn schedule(&self, app: &Workspace, token: &str, r: &Value) -> Value {
        match self.command(app, token, r) {
            Ok(v) => v,
            Err(e) => fail(&e.to_string(), app.english),
        }
    }
    fn command(&self, app: &Workspace, token: &str, r: &Value) -> Local<Value> {
        let b = &self.links[token];
        let owner = &b.scope.session;
        let scope = scope(b);
        let generation = generation(b);
        let mut db = self.db()?;
        let tx = db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
        let cmd = r["command"].as_str().ok_or("invalid")?;
        let mut reference = r["id"].as_str().unwrap_or("").to_string();
        if cmd == "schedule.create" {
            let name = r["action"].as_str().ok_or("invalid")?;
            let args = &r["args"];
            if PROTOCOL["policy"][name]["schedule"] != true || args.get("decision").is_some() {
                return Err("schedule".into());
            }
            available(&b.scope, name, self.desktop)?;
            let key = r["key"].as_str().ok_or("invalid")?;
            if key.is_empty()
                || key.chars().count() > 96
                || !key
                    .chars()
                    .all(|c| c.is_alphanumeric() || "_.-".contains(c))
                || ["password", "secret", "token", "credential", "bearer"]
                    .iter()
                    .any(|s| key.to_lowercase().contains(s))
            {
                return Err("invalid".into());
            }
            let dedup = digest(&json!(key).to_string());
            let raw = r["at"].as_str().ok_or("time")?;
            let at = DateTime::parse_from_rfc3339(raw)
                .map_err(|_| "time")?
                .to_utc();
            let due = instant(at);
            if let Some((old,time,action,payload))=tx.query_row("SELECT id,due,action,args FROM scheduled_actions WHERE owner=? AND scope=? AND dedup=?",params![owner,scope,dedup],|r|Ok((r.get::<_,String>(0)?,r.get::<_,String>(1)?,r.get::<_,String>(2)?,r.get::<_,String>(3)?))).optional()?{
 if time!=due||action!=name||serde_json::from_str::<Value>(&payload)?!=*args{return Err("conflict".into())}
 reference=old
 }else{
 if at<=Utc::now(){return Err("time".into())}
 if name=="theme.set"&&!crate::settings::PALETTES.contains_key(args["theme"].as_str().unwrap_or("")){return Err("theme".into())}
 let target=destination(app,b,args).ok_or("target")?;
 let pid=std::process::id();let stamp=process(pid).ok_or("failed")?.1;
 reference=id();
 tx.execute("INSERT INTO scheduled_actions(id,instance,pid,stamp,owner,scope,generation,dedup,due,action,args,destination) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",params![reference,self.instance,pid,stamp,owner,scope,generation,dedup,due,name,args.to_string(),target])?;
 }
        } else if cmd == "schedule.cancel" {
            tx.execute("UPDATE scheduled_actions SET state='cancelled',result=? WHERE id=? AND instance=? AND generation=? AND owner=? AND scope=? AND state='pending'",params![r#"{"reason":"cancelled"}"#,reference,self.instance,generation,owner,scope])?;
        }
        let mut q=tx.prepare("SELECT id,state,due,action,instance,result FROM scheduled_actions WHERE owner=? AND scope=? AND (?3='' OR id=?3) ORDER BY due")?;
        let mut rows=q.query_map(params![owner,scope,reference],|r|{
 let data=r.get::<_,Option<String>>(5)?.and_then(|s|serde_json::from_str::<Value>(&s).ok());
 Ok(json!({"id":r.get::<_,String>(0)?,"status":r.get::<_,String>(1)?,"at":r.get::<_,String>(2)?,"action":r.get::<_,String>(3)?,"instance":r.get::<_,String>(4)?,"keep_open":true,"result":data}))
 })?.collect::<rusqlite::Result<Vec<_>>>()?;
        drop(q);
        tx.commit()?;
        let mut value = result("succeeded", &id(), Value::Null);
        if cmd == "schedule.list" {
            value["data"] = json!(rows)
        } else {
            let data = rows.pop().ok_or("target")?;
            if cmd == "schedule.cancel" && data["status"] != "cancelled" {
                return Err("unavailable".into());
            }
            value["target"] = json!({"instance":data["instance"]});
            value["data"] = data;
        }
        Ok(value)
    }
    pub(super) fn record(&self, reference: &str, value: &Value) {
        if let Ok(db) = self.db() {
            let _=db.execute("UPDATE scheduled_actions SET state=?,result=? WHERE instance=? AND id=? AND state IN ('running','awaiting_user')",params![value["status"].as_str(),value.get("data").unwrap_or(&value["error"]).to_string(),self.instance,reference]);
        }
    }
    pub(super) fn due(&mut self, app: &mut Workspace, current: Option<usize>) -> bool {
        self.claim(app, current, Utc::now()).unwrap_or(false)
    }
    fn claim(
        &mut self,
        app: &mut Workspace,
        current: Option<usize>,
        now: DateTime<Utc>,
    ) -> Local<bool> {
        let db = self.db()?;
        let Some((reference,owner,generation_id,scope_id,action,args,dest))=db.query_row("UPDATE scheduled_actions SET state='running' WHERE id=(SELECT id FROM scheduled_actions WHERE instance=? AND state='pending' AND due<=? ORDER BY due LIMIT 1) AND state='pending' RETURNING id,owner,generation,scope,action,args,destination",params![self.instance,instant(now)],|r|Ok((r.get::<_,String>(0)?,r.get::<_,String>(1)?,r.get::<_,String>(2)?,r.get::<_,String>(3)?,r.get::<_,String>(4)?,r.get::<_,String>(5)?,r.get::<_,String>(6)?))).optional()?else{return Ok(false)};
        let args = serde_json::from_str::<Value>(&args).unwrap_or_default();
        let reply = if let Some((token, b)) = self.links.iter().find(|(_, b)| {
            b.scope.session == owner
                && generation(b) == generation_id
                && scope(b) == scope_id
                && b.valid(app)
        }) {
            if PROTOCOL["policy"][&action]["schedule"] != true
                || validate(&PROTOCOL["actions"][&action], &args).is_err()
                || args.get("decision").is_some()
            {
                fail("schedule", app.english)
            } else if destination(app, b, &args) != Some(dest) {
                fail("changed", app.english)
            } else {
                let token = token.clone();
                self.dispatch(
                    app,
                    current,
                    &token,
                    &json!({"action":action,"args":args}),
                    reference.clone(),
                )
            }
        } else {
            fail("denied", app.english)
        };
        self.record(&reference, &reply);
        Ok(true)
    }
}
