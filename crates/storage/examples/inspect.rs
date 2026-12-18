//! Inspección de perfiles ficticios para migration.test_profile.
use trama_storage::{Profile, Result, directory};
fn main() -> Result<()> {
    let mut profile = Profile::open(&directory()?)?;
    let associations = profile.transaction(|tx| {
        let mut stmt=tx.prepare("SELECT agents.name, agents.project, agents.tool, branches.folder FROM agents JOIN branches ON agents.project=branches.project")?;
        Ok(stmt.query_map([], |row| Ok([row.get::<_,String>(0)?,row.get(1)?,row.get(2)?,row.get(3)?]))?.collect::<rusqlite::Result<Vec<_>>>()?)
    })?;
    println!(
        "{}",
        serde_json::json!([
            profile.home,
            profile.server,
            profile.projects()?,
            profile.settings(),
            associations
        ])
    );
    Ok(())
}
