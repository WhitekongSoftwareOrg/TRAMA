//! Datos del margen del catálogo, independientes de los indicadores de publicación.
use crate::{branches::Branch, status::Remote};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
};
use trama_core::git;

pub type Graph = HashMap<PathBuf, Node>;

#[derive(PartialEq, Debug)]
pub struct Node {
    pub name: String,
    pub source: String,
    pub origin: Origin,
    pub integrated: Option<bool>,
}

impl Node {
    pub fn new(branch: &Branch) -> Self {
        Self {
            name: branch.name.clone(),
            source: branch.source.clone(),
            origin: Origin::Unknown,
            integrated: None,
        }
    }
}

pub fn revision(path: &Path, base: &str) -> Option<String> {
    let reference = if base.is_empty() { "HEAD" } else { base };
    crate::base::run(
        path,
        &[
            "rev-parse",
            "--verify",
            "--end-of-options",
            &format!("{reference}^{{commit}}"),
        ],
    )
    .ok()
}

impl Node {
    pub fn compare(
        &mut self,
        branch: &Branch,
        local: Option<&(String, bool)>,
        target: Option<&str>,
        remote: &Remote,
    ) {
        let Some((head, dirty)) = local else { return };
        self.integrated = target.and_then(|target| {
            if *dirty {
                return Some(false);
            }
            if remote.merged(branch, head, target) {
                return Some(true);
            }
            git::ancestor(&branch.root, head, target)
        });
    }
}

#[derive(PartialEq, Debug)]
pub enum Origin {
    Unknown,
    Base,
    Branch(String),
}

impl Node {
    pub fn verify_origin(&mut self, branch: &Branch, head: &str, base: &str) {
        let source = &branch.source;
        if source.is_empty() || git::ancestor(&branch.root, &branch.base, head) != Some(true) {
            return;
        }
        let reference = if source.starts_with("refs/") {
            source.clone()
        } else {
            format!("refs/heads/{source}")
        };
        if let Some(tip) = revision(&branch.root, &reference)
            && git::ancestor(&branch.root, &branch.base, &tip) == Some(true)
        {
            if reference == base {
                self.origin = Origin::Base;
            } else if let Some(name) = reference.strip_prefix("refs/heads/")
                && name != self.name
            {
                self.origin = Origin::Branch(name.to_owned());
            }
        }
    }
}
