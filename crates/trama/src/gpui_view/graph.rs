use gpui_kit::{IntoElement, PathBuilder, Styled, canvas, point, px, rgb};

use crate::workspace::graph::{Graph, Link};
use trama_core::catalog::{Catalog, Entry};

#[derive(Clone, Copy, PartialEq, Debug, Default)]
enum Start {
    #[default]
    Detached,
    Base,
    Parent,
    Continuation,
}
#[derive(Clone, Copy, PartialEq, Debug)]
enum Track {
    Through,
    Fork(bool),
    Child(bool),
}

#[derive(Default)]
struct Lines {
    start: Start,
    // Dos carriles reutilizables para acotar el ancho en paneles estrechos.
    lanes: [Option<Track>; 2],
}

pub(super) struct Segment<'a> {
    pub pos: usize,
    pub entry: &'a Entry,
    pub link: Option<&'a Link>,
    pub trunk: bool,
    lines: Lines,
}

pub(super) fn page<'a>(catalog: &'a Catalog, graph: &'a Graph) -> Vec<Segment<'a>> {
    let mut rows: Vec<_> = catalog
        .page()
        .map(|pos| {
            let entry = &catalog.entries[catalog.visible[pos]];
            Segment {
                pos,
                entry,
                link: graph.links.get(&entry.key),
                trunk: false,
                lines: Lines::default(),
            }
        })
        .collect();
    let trunk = rows.iter().any(|r| r.link.is_some());
    for row in &mut rows {
        row.trunk = trunk;
    }
    for child in 0..rows.len() {
        let Some(link) = rows[child].link.filter(|l| l.verified) else {
            continue;
        };
        if link.source == graph.base {
            rows[child].lines.start = Start::Base;
            continue;
        }
        let Some(name) = link.source.strip_prefix("refs/heads/") else {
            continue;
        };
        if name == link.name || !graph.links.values().any(|l| l.name == name) {
            continue;
        }
        rows[child].lines.start = Start::Continuation;
        let Some(parent) = rows
            .iter()
            .position(|row| row.link.is_some_and(|l| l.name == name))
        else {
            continue;
        };
        let interval = child.min(parent)..=child.max(parent);
        let Some(lane) = (0..2).find(|&lane| {
            rows[interval.clone()]
                .iter()
                .all(|r| r.lines.lanes[lane].is_none())
        }) else {
            continue;
        };
        rows[child].lines.start = Start::Parent;
        for i in interval {
            rows[i].lines.lanes[lane] = Some(if i == parent {
                Track::Fork(child > parent)
            } else if i == child {
                Track::Child(parent > child)
            } else {
                Track::Through
            });
        }
    }
    rows
}

impl Segment<'_> {
    pub fn description(&self, en: bool, base: &str) -> String {
        let Some(link) = self.link else {
            return if en { "No branch" } else { "Sin rama" }.into();
        };
        let state = match (link.integrated, en) {
            (Some(false), false) => "Rama abierta",
            (Some(false), true) => "Open branch",
            (Some(true), false) => "Rama integrada",
            (Some(true), true) => "Integrated branch",
            (None, false) => "Integración sin verificar",
            (None, true) => "Integration unknown",
        };
        let mut text = format!("{state} · {}", link.name);
        if !base.is_empty() {
            text.push_str(&format!(" · Base {}", trama_core::git::short(base)));
        }
        if !link.source.is_empty() {
            let origin = if en { "Source" } else { "Origen" };
            text.push_str(&format!(
                " · {origin} {}",
                trama_core::git::short(&link.source)
            ));
        }
        if self.lines.start == Start::Continuation {
            text.push_str(if en {
                " · Continues off graph"
            } else {
                " · Continúa fuera del gráfico"
            });
        }
        text
    }

    pub fn margin(self) -> impl IntoElement {
        let state = self.link.map(|l| l.integrated);
        let lines = self.lines;
        let trunk = self.trunk;
        canvas(
            |_, _, _| (),
            move |bounds, _, window, _| {
                let mut path = PathBuilder::stroke(px(1.7));
                // Centro de la primera línea del título, aunque ocupe varias líneas.
                let y = f32::from(window.rem_size()) * (0.75 + 1.25 / 2.);
                let height = f32::from(bounds.size.height);
                let p = |x, dy| bounds.origin + point(px(x), px(y + dy));
                if trunk {
                    path.move_to(p(7., -y));
                    path.line_to(p(7., height - y));
                }
                if let Some(integrated) = state {
                    if lines.start == Start::Base {
                        path.move_to(p(7., -15.));
                        path.curve_to(p(20., -3.), p(20., -15.));
                    } else {
                        path.move_to(p(20., -9.));
                        path.line_to(p(20., -3.));
                    }
                    if lines.start == Start::Continuation {
                        path.move_to(p(16., -11.));
                        path.line_to(p(20., -15.));
                        path.line_to(p(24., -11.));
                        path.move_to(p(20., -3.));
                    }
                    match integrated {
                        Some(true) => {
                            path.line_to(p(20., 3.));
                            path.curve_to(p(7., 15.), p(20., 15.));
                        }
                        Some(false) => {
                            path.line_to(p(20., 6.));
                            path.move_to(p(16., 6.));
                            path.line_to(p(24., 6.));
                        }
                        None => {
                            path.move_to(p(16., 1.));
                            path.curve_to(p(24., 1.), p(20., -6.));
                            path.curve_to(p(20., 7.), p(24., 4.));
                            path.move_to(p(20., 9.));
                            path.line_to(p(20., 11.));
                        }
                    }
                } else {
                    path.move_to(p(16., 0.));
                    path.line_to(p(24., 0.));
                }
                for (lane, track) in lines.lanes.into_iter().enumerate() {
                    let x = 29. + lane as f32 * 5.;
                    match track {
                        None => continue,
                        Some(Track::Through) => {
                            path.move_to(p(x, -y));
                            path.line_to(p(x, height - y));
                        }
                        Some(t @ (Track::Child(down) | Track::Fork(down))) => {
                            let dy = if matches!(t, Track::Child(_)) {
                                -9.
                            } else {
                                -3.
                            };
                            path.move_to(p(20., dy));
                            path.curve_to(p(x, dy + if down { 6. } else { -6. }), p(x, dy));
                            path.line_to(p(x, if down { height - y } else { -y }));
                        }
                    }
                }
                if let Ok(path) = path.build() {
                    window.paint_path(path, rgb(super::MUTED));
                }
            },
        )
        .w(px(if trunk { 40. } else { 30. }))
        .self_stretch()
        .flex_shrink_0()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use trama_core::catalog::Kind;

    fn catalog(names: &[&str]) -> Catalog {
        Catalog {
            entries: names
                .iter()
                .map(|name| Entry::new(name.into(), Kind::Change, name.to_string(), vec![]))
                .collect(),
            visible: (0..names.len()).collect(),
            ..Default::default()
        }
    }

    #[test]
    fn only_visible_keys_in_catalog_order() {
        let mut c = catalog(&["A", "B", "C", "D", "E", "F", "G"]);
        c.visible = vec![1, 3, 6, 0, 2, 4, 5];
        let mut graph = Graph::default();
        for name in ["unrelated", "G"] {
            let rows = page(&c, &graph);
            assert!(rows.iter().all(|r| !r.trunk));
            graph.links.insert(
                name.into(),
                Link {
                    name: name.into(),
                    ..Default::default()
                },
            );
        }
        let rows = page(&c, &graph);
        assert!(rows.iter().all(|r| r.trunk));
        for (i, key) in ["B", "D", "G", "A", "C", "E", "F"].iter().enumerate() {
            assert_eq!(rows[i].pos, i);
            assert_eq!(rows[i].entry.key.to_str(), Some(*key));
            assert_eq!(rows[i].link.is_some(), *key == "G");
        }
        assert_eq!(rows.len(), 7);
        c.visible.clear();
        assert!(page(&c, &graph).is_empty());
    }

    #[test]
    fn child_above_parent_and_across_pages() {
        let mut c = catalog(&["B", "C", "A"]);
        let mut graph = Graph::default();
        graph.base = "refs/heads/main".into();
        for name in ["B", "C", "A"] {
            graph.links.insert(
                name.into(),
                Link {
                    name: name.into(),
                    source: if name == "B" {
                        "refs/heads/A".into()
                    } else {
                        graph.base.clone()
                    },
                    verified: true,
                    ..Default::default()
                },
            );
        }
        let rows = page(&c, &graph);
        assert_eq!(rows[0].lines.lanes[0], Some(Track::Child(true)));
        assert_eq!(rows[1].lines.start, Start::Base);
        assert_eq!(rows[1].lines.lanes[0], Some(Track::Through));
        assert_eq!(rows[2].lines.lanes[0], Some(Track::Fork(false)));
        c.visible.pop();
        assert_eq!(page(&c, &graph)[0].lines.start, Start::Continuation);
        for i in 3..101 {
            c.entries.push(Entry::new(
                i.to_string().into(),
                Kind::Change,
                i.to_string(),
                vec![],
            ));
            c.visible.push(i);
        }
        c.visible.push(2);
        assert_eq!(page(&c, &graph)[0].lines.start, Start::Continuation);
        graph
            .links
            .get_mut(std::path::Path::new("B"))
            .unwrap()
            .verified = false;
        assert_eq!(page(&c, &graph)[0].lines.start, Start::Detached);
    }

    #[test]
    fn page_keys_follow_search_filters_and_map() -> std::io::Result<()> {
        use trama_core::catalog::{self, AgentState, Filter, Group, Publication};
        let tmp = tempfile::tempdir()?;
        for i in 0..100 {
            let path = tmp.path().join(format!("openspec/changes/needle{i:03}"));
            std::fs::create_dir_all(&path)?;
            std::fs::write(path.join("proposal.md"), "test")?;
        }
        let spec = tmp.path().join("openspec/specs/current");
        std::fs::create_dir_all(&spec)?;
        std::fs::write(spec.join("spec.md"), "needle")?;
        let mut c = Catalog {
            entries: catalog::scan(tmp.path())?,
            ..Default::default()
        };
        c.entries[4].agent = AgentState::Working;
        c.entries[5].publication = Publication::Push;
        c.entries[6].publication = Publication::Pr;
        let graph = Graph::default();
        for filter in [Filter::All, Filter::Changes, Filter::Pending, Filter::Specs] {
            c.search(filter, "needle".into());
            for group in Group::OPTIONS {
                if group != Group::All && filter != Filter::Changes {
                    continue;
                }
                c.subgroup(group);
                for pos in [0, 100, 0] {
                    c.select(pos);
                    let rows = page(&c, &graph);
                    assert!(!rows.is_empty());
                    if filter == Filter::All {
                        assert_eq!(rows.len(), if pos == 100 { 1 } else { 100 });
                        assert!(
                            rows.iter()
                                .all(|r| r.entry.title.starts_with("needle") == (pos != 100))
                        );
                    }
                    let mut map = crate::activity::Map::default();
                    map.layout(&c, 14, 8);
                    assert!(rows.iter().map(|r| &r.entry.key).eq(c.page().map(|i| {
                        let position = map.at(i % 14, i / 14).unwrap();
                        &c.entries[c.visible[position]].key
                    })));
                }
            }
        }
        Ok(())
    }
}
