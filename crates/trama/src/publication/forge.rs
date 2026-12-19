use serde_json::{Value, json};
use std::{
    io::Write,
    process::{Command, Stdio},
};
use trama_storage::Result;

#[derive(Clone, PartialEq)]
pub struct Forge {
    pub host: String,
    pub repo: String,
    cli: &'static str,
}
#[derive(Clone, PartialEq)]
pub struct Review {
    pub url: String,
    pub target: String,
    pub state: String,
    pub head: String,
}
fn encode(v: &str) -> String {
    url::form_urlencoded::byte_serialize(v.as_bytes()).collect()
}
impl Forge {
    pub fn parse(url: &str) -> Option<Self> {
        let (host, path) = if let Some(stripped) = url.strip_prefix("git@") {
            stripped.split_once(':')?
        } else {
            let s = url
                .strip_prefix("https://")
                .or_else(|| url.strip_prefix("ssh://git@"))?;
            s.split_once('/')?
        };
        let repo = path.trim_end_matches('/').trim_end_matches(".git");
        if !repo.contains('/')
            || !repo.split('/').all(|s| {
                !matches!(s, "" | "." | "..")
                    && s.bytes()
                        .all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
            })
        {
            return None;
        }
        let cli = match host {
            "github.com" if repo.matches('/').count() == 1 => "gh",
            "gitlab.com" => "glab",
            "bitbucket.org" => "",
            _ => return None,
        };
        Some(Self {
            host: host.to_owned(),
            repo: repo.into(),
            cli,
        })
    }
    fn endpoint(&self) -> String {
        if self.cli == "gh" {
            format!("repos/{}/pulls", self.repo)
        } else {
            format!("projects/{}/merge_requests", encode(&self.repo))
        }
    }
    pub fn installed(&self) -> bool {
        !self.cli.is_empty()
            && std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default())
                .any(|p| p.is_absolute() && p.join(self.cli).is_file())
    }
    pub fn form(&self, source: &str, base: &str) -> String {
        let prefix = format!("https://{}/{}", self.host, self.repo);
        let (s, b) = (encode(source), encode(base));
        match self.cli {
            "gh" => format!("{prefix}/compare/{b}...{s}?quick_pull=1"),
            "glab" => format!(
                "{prefix}/-/merge_requests/new?merge_request[source_branch]={s}&merge_request[target_branch]={b}"
            ),
            _ => format!("{prefix}/pull-requests/new?source={s}&dest={b}"),
        }
    }
    fn api(&self, endpoint: &str, body: Option<Value>) -> Result<Value> {
        let mut cmd = Command::new("timeout");
        cmd.args(["35", self.cli, "api", "--hostname", &self.host, endpoint])
            .env("GH_PROMPT_DISABLED", "1")
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .stdin(Stdio::null());
        if body.is_some() {
            cmd.args(["--method", "POST", "--input", "-"])
                .stdin(Stdio::piped());
        }
        let mut child = cmd.spawn()?;
        if let Some(b) = body {
            child
                .stdin
                .take()
                .ok_or("stdin")?
                .write_all(&serde_json::to_vec(&b)?)?
        }
        let out = child.wait_with_output()?;
        if !out.status.success() {
            return Err(format!("{} · API", self.host).into());
        }
        Ok(serde_json::from_slice(&out.stdout)?)
    }
    fn parse_row(&self, row: &Value, source: &str) -> Result<Option<Review>> {
        let github = self.cli == "gh";
        let (branch, base, oid, link, id, suffix) = if github {
            let repo = row["head"]["repo"]["full_name"]
                .as_str()
                .ok_or("GitHub · repo")?;
            if !repo.eq_ignore_ascii_case(&self.repo) {
                return Ok(None);
            }
            if row["base"]["repo"]["full_name"]
                .as_str()
                .is_some_and(|s| !s.eq_ignore_ascii_case(&self.repo))
            {
                return Ok(None);
            }
            (
                &row["head"]["ref"],
                &row["base"]["ref"],
                &row["head"]["sha"],
                &row["html_url"],
                &row["number"],
                "pull",
            )
        } else {
            if row["source_project_id"].as_u64().is_none()
                || row["source_project_id"] != row["target_project_id"]
            {
                return Ok(None);
            }
            (
                &row["source_branch"],
                &row["target_branch"],
                &row["sha"],
                &row["web_url"],
                &row["iid"],
                "-/merge_requests",
            )
        };
        if branch.as_str().ok_or("PR · branch")? != source {
            return Ok(None);
        }
        let number = id.as_u64().filter(|n| *n > 0).ok_or("PR · id")?;
        let url = format!("https://{}/{}/{suffix}/{number}", self.host, self.repo);
        if link != &url {
            return Err("PR · URL".into());
        }
        let state = if !row["merged_at"].is_null() {
            "merged"
        } else {
            match row["state"].as_str() {
                Some("opened") => "open",
                Some(s @ ("open" | "closed" | "merged")) => s,
                _ => return Err("PR · state".into()),
            }
        };
        Ok(Some(Review {
            url,
            state: state.into(),
            target: base.as_str().ok_or("PR · base")?.into(),
            head: oid.as_str().ok_or("PR · head")?.into(),
        }))
    }
    pub fn find(&self, source: &str) -> Result<Option<Review>> {
        let filter = if self.cli == "gh" {
            format!(
                "head={}",
                encode(&format!(
                    "{}:{source}",
                    self.repo.split('/').next().unwrap()
                ))
            )
        } else {
            format!("scope=all&source_branch={}", encode(source))
        };
        for page in 1..=100 {
            let rows = self.api(
                &format!(
                    "{}?state=all&per_page=100&page={page}&{filter}",
                    self.endpoint()
                ),
                None,
            )?;
            let rows = rows.as_array().ok_or("PR · list")?;
            for row in rows {
                if let Some(r) = self.parse_row(row, source)? {
                    return Ok(Some(r));
                }
            }
            if rows.len() < 100 {
                return Ok(None);
            }
        }
        Err("PR · pagination".into())
    }
    pub fn create(&self, source: &str, base: &str, title: &str, body: &str) -> Result<Review> {
        if let Some(r) = self.find(source)? {
            return Ok(r);
        }
        let mut fields = if self.cli == "gh" {
            json!({"head":source,"base":base,"title":title})
        } else {
            json!({"source_branch":source,"target_branch":base,"title":title})
        };
        if !body.is_empty() {
            fields[if self.cli == "gh" {
                "body"
            } else {
                "description"
            }] = json!(body);
        }
        let row = self.api(&self.endpoint(), Some(fields))?;
        self.parse_row(&row, source)?
            .filter(|r| r.target == base && r.state == "open")
            .ok_or("PR · response".into())
    }
}
