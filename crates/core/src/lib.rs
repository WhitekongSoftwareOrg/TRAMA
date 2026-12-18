//! Despacho serializado por la instancia que posee las vistas.
pub mod edit;
pub mod git;
use std::collections::{HashMap, HashSet};

#[derive(Clone, Debug, Eq, PartialEq, Hash)]
pub enum Origin {
    Local,
    Web(String),
    Agent {
        session: String,
        phase: String,
        generation: String,
    },
}

#[derive(Clone, Debug, Eq, PartialEq, Hash)]
pub struct Destination {
    pub tab: String,
    pub resource: String,
    pub revision: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, Hash)]
pub struct Event {
    pub instance: String,
    pub origin: Origin,
    pub id: String,
    pub target: Destination,
    pub action: String,
}

#[derive(Clone, Copy, PartialEq, Debug, Eq)]
pub enum Status {
    Review,
    Running,
    Succeeded,
    Failed,
    Cancelled,
}

#[derive(Clone, Copy, PartialEq, Debug, Eq)]
pub enum Error {
    Denied,
    Duplicate,
    Changed,
    Expired,
}

#[derive(Clone, Copy, PartialEq, Debug, Eq)]
pub enum Permission {
    Allow,
    Review,
}

type Scope = (Origin, Destination, String);
type Key = (Origin, String);

impl Event {
    fn scope(&self) -> Scope {
        (
            self.origin.clone(),
            self.target.clone(),
            self.action.clone(),
        )
    }
    fn key(&self) -> Key {
        (self.origin.clone(), self.id.clone())
    }
}

pub struct Dispatcher {
    instance: String,
    targets: HashSet<Destination>,
    permissions: HashMap<Scope, Permission>,
    operations: HashMap<Key, (Event, Status)>,
}

impl Dispatcher {
    pub fn new(instance: String) -> Self {
        Self {
            instance,
            targets: HashSet::new(),
            permissions: HashMap::new(),
            operations: HashMap::new(),
        }
    }

    pub fn register(&mut self, target: Destination) {
        self.targets.insert(target);
    }

    pub fn remove(&mut self, target: &Destination) {
        self.targets.remove(target);
        self.permissions.retain(|(_, t, _), _| t != target);
        self.cancel(|e| &e.target == target);
    }

    fn cancel(&mut self, filter: impl Fn(&Event) -> bool) {
        for (event, status) in self.operations.values_mut() {
            if matches!(status, Status::Running | Status::Review) && filter(event) {
                *status = Status::Cancelled;
            }
        }
    }

    pub fn grant(
        &mut self,
        origin: Origin,
        target: Destination,
        action: String,
        permission: Permission,
    ) {
        let key = (origin, target, action);
        if self.permissions.insert(key.clone(), permission) != Some(permission) {
            self.cancel(|e| e.scope() == key);
        }
    }

    pub fn revoke(&mut self, origin: &Origin) {
        self.permissions.retain(|(o, _, _), _| o != origin);
        self.cancel(|e| &e.origin == origin);
    }

    fn check(&self, event: &Event) -> Result<Permission, Error> {
        if event.instance != self.instance || event.id.is_empty() {
            return Err(Error::Denied);
        }
        if !self.targets.contains(&event.target) {
            return Err(Error::Changed);
        }
        self.permissions
            .get(&event.scope())
            .copied()
            .ok_or(Error::Denied)
    }

    pub fn status(&self, event: &Event) -> Option<Status> {
        self.operations
            .get(&event.key())
            .filter(|(stored, _)| stored == event)
            .map(|(_, status)| *status)
    }

    pub fn submit(&mut self, event: Event) -> Result<Status, Error> {
        let permission = self.check(&event)?;
        if self.operations.contains_key(&event.key()) {
            return Err(Error::Duplicate);
        }
        let status = match permission {
            Permission::Review => Status::Review,
            Permission::Allow => Status::Running,
        };
        self.operations.insert(event.key(), (event, status));
        Ok(status)
    }

    fn transition(&mut self, event: &Event, from: Status, to: Status) -> Result<(), Error> {
        self.check(event)?;
        let (stored, status) = self
            .operations
            .get_mut(&event.key())
            .ok_or(Error::Expired)?;
        if stored != event || *status != from {
            return Err(Error::Expired);
        }
        *status = to;
        Ok(())
    }

    pub fn decide(&mut self, source: &Origin, event: &Event, approve: bool) -> Result<(), Error> {
        if source != &Origin::Local {
            return Err(Error::Denied);
        }
        self.transition(
            event,
            Status::Review,
            if approve {
                Status::Running
            } else {
                Status::Cancelled
            },
        )
    }

    pub fn finish(&mut self, event: &Event, success: bool) -> Result<&Destination, Error> {
        self.transition(
            event,
            Status::Running,
            if success {
                Status::Succeeded
            } else {
                Status::Failed
            },
        )?;
        Ok(&self.operations[&event.key()].0.target)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn setup(id: &str) -> (Dispatcher, Event) {
        let mut d = Dispatcher::new(id.into());
        let e = Event {
            instance: id.into(),
            origin: Origin::Agent {
                session: "s".into(),
                phase: "free".into(),
                generation: "g".into(),
            },
            id: "1".into(),
            target: Destination {
                tab: "t1".into(),
                resource: "server".into(),
                revision: 1,
            },
            action: "stop".into(),
        };
        d.register(e.target.clone());
        d.grant(
            e.origin.clone(),
            e.target.clone(),
            e.action.clone(),
            Permission::Review,
        );
        (d, e)
    }
    #[test]
    fn one_decision_per_instance() {
        let (mut a, e) = setup("a");
        let (mut b, other) = setup("b");
        assert_eq!(a.submit(e.clone()), Ok(Status::Review));
        assert_eq!(a.submit(e.clone()), Err(Error::Duplicate));
        assert_eq!(b.submit(e.clone()), Err(Error::Denied));
        b.submit(other.clone()).unwrap();
        assert_eq!(a.decide(&e.origin, &e, true), Err(Error::Denied));
        a.decide(&Origin::Local, &e, false).unwrap();
        assert_eq!(a.decide(&Origin::Local, &e, true), Err(Error::Expired));
        b.decide(&Origin::Local, &other, true).unwrap();
        assert_eq!(b.finish(&other, true), Ok(&other.target));
        assert_eq!(b.finish(&other, true), Err(Error::Expired));
    }
    #[test]
    fn late_response() {
        for revoke in [true, false] {
            let (mut d, e) = setup("a");
            d.submit(e.clone()).unwrap();
            d.decide(&Origin::Local, &e, true).unwrap();
            if revoke {
                d.revoke(&e.origin)
            } else {
                d.remove(&e.target);
                d.register(Destination {
                    revision: 2,
                    ..e.target.clone()
                });
            }
            assert!(d.finish(&e, true).is_err());
            assert_eq!(d.status(&e), Some(Status::Cancelled));
        }
    }
}

pub mod catalog;
