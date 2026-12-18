//! Un tramo por fila de la página. Los carriles nunca reordenan el catálogo.
use super::MUTED;
use crate::branch_graph::{Graph, Origin};
use gpui_kit::{Bounds, IntoElement, PathBuilder, Styled, canvas, fill, point, px, rgb, size};
use trama_core::catalog::Catalog;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Mark {
    None,
    Open,
    Integrated,
    Unknown,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Start {
    Detached,
    Base,
    Outside,
    Linked,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Line {
    Empty,
    Through,
    Parent(bool),
    Child(bool),
}

#[derive(Clone, Copy)]
pub(super) struct Segment {
    pub pos: usize,
    mark: Mark,
    trunk: bool,
    start: Start,
    lanes: [Line; 2],
}

pub(super) fn page(c: &Catalog, graph: &Graph) -> Vec<Segment> {
    let node = |pos: usize| graph.get(&c.entries[c.visible[pos]].key);
    let trunk = c.page().any(|pos| node(pos).is_some());
    let mut rows: Vec<_> = c
        .page()
        .map(|pos| Segment {
            pos,
            trunk,
            mark: match node(pos).map(|n| n.integrated) {
                None => Mark::None,
                Some(None) => Mark::Unknown,
                Some(Some(false)) => Mark::Open,
                Some(Some(true)) => Mark::Integrated,
            },
            start: Start::Detached,
            lanes: [Line::Empty; 2],
        })
        .collect();
    for child in 0..rows.len() {
        let Some(n) = node(rows[child].pos) else {
            continue;
        };
        let name = match &n.origin {
            Origin::Unknown => continue,
            Origin::Base => {
                rows[child].start = Start::Base;
                continue;
            }
            Origin::Branch(name) => name,
        };
        if !graph.values().any(|other| other.name == *name) {
            continue;
        }
        rows[child].start = Start::Outside;
        let Some(parent) = rows
            .iter()
            .position(|row| node(row.pos).is_some_and(|p| p.name == *name))
        else {
            continue;
        };
        let interval = child.min(parent)..=child.max(parent);
        let Some(lane) = (0..2).find(|&lane| {
            rows[interval.clone()]
                .iter()
                .all(|row| row.lanes[lane] == Line::Empty)
        }) else {
            continue;
        };
        for row in &mut rows[interval] {
            row.lanes[lane] = Line::Through
        }
        rows[parent].lanes[lane] = Line::Parent(parent < child);
        rows[child].lanes[lane] = Line::Child(child < parent);
        rows[child].start = Start::Linked;
    }
    rows
}

impl Segment {
    pub(super) fn label(self, en: bool, node: Option<&crate::branch_graph::Node>) -> String {
        let state = match (self.mark, en) {
            (Mark::None, false) => "Sin rama propia",
            (Mark::None, true) => "No dedicated branch",
            (Mark::Unknown, false) => "Integración sin verificar",
            (Mark::Unknown, true) => "Integration unverified",
            (Mark::Integrated, false) => "Integrada en la base",
            (Mark::Integrated, true) => "Integrated into base",
            (Mark::Open, false) => "Sin integrar en la base",
            (Mark::Open, true) => "Not integrated into base",
        };
        let Some(node) = node else {
            return state.into();
        };
        let mut label = format!("{}, {state}", node.name);
        if !node.source.is_empty() {
            label.push_str(if en { ", source " } else { ", origen " });
            label.push_str(trama_core::git::short(&node.source));
        }
        if self.start == Start::Outside {
            label.push_str(if en {
                ", continues off screen"
            } else {
                ", continúa fuera de vista"
            });
        }
        label
    }

    pub(super) fn margin(self) -> impl IntoElement {
        canvas(
            |_, _, _| (),
            move |bounds, _, window, _| {
                let at = |x, y| bounds.origin + point(px(x), px(y));
                let bottom = f32::from(bounds.size.height);
                let y = f32::from(window.rem_size()) * 1.375;
                let mut path = PathBuilder::stroke(px(1.7));
                if self.trunk {
                    path.move_to(at(6., 0.));
                    path.line_to(at(6., bottom));
                }
                if self.mark == Mark::None {
                    path.move_to(at(16., y));
                    path.line_to(at(25., y));
                } else {
                    path.move_to(at(21., y));
                    match self.start {
                        Start::Base => {
                            path.cubic_bezier_to(at(6., y + 17.), at(21., y + 12.), at(6., y + 5.))
                        }
                        Start::Outside => {
                            path.line_to(at(30., y + 8.));
                            path.line_to(at(30., y + 3.));
                            path.move_to(at(30., y + 8.));
                            path.line_to(at(25., y + 8.));
                        }
                        Start::Detached => path.line_to(at(21., y + 9.)),
                        Start::Linked => {}
                    }
                    path.move_to(at(21., y));
                    match self.mark {
                        Mark::Integrated => {
                            path.cubic_bezier_to(at(6., y - 17.), at(21., y - 12.), at(6., y - 5.))
                        }
                        Mark::Unknown => {
                            path.move_to(at(18., y - 12.));
                            path.cubic_bezier_to(
                                at(21., y - 6.),
                                at(18., y - 19.),
                                at(30., y - 15.),
                            );
                        }
                        Mark::Open => path.line_to(at(21., y - 8.)),
                        Mark::None => unreachable!(),
                    }
                    window.paint_quad(
                        fill(
                            Bounds::new(at(18., y - 3.), size(px(6.), px(6.))),
                            rgb(0xd2e6ff),
                        )
                        .corner_radii(px(3.)),
                    );
                }
                for (i, line) in self.lanes.into_iter().enumerate() {
                    let x = 33. + i as f32 * 6.;
                    match line {
                        Line::Empty => continue,
                        Line::Through => {
                            path.move_to(at(x, 0.));
                            path.line_to(at(x, bottom));
                        }
                        Line::Parent(down) | Line::Child(down) => {
                            let dy = if down { 6. } else { -6. };
                            path.move_to(at(x, if down { bottom } else { 0. }));
                            path.line_to(at(x, y + dy));
                            path.curve_to(at(x - 6., y), at(x, y));
                            path.line_to(at(21., y));
                            if matches!(line, Line::Parent(_)) {
                                path.move_to(at(24., y - 3.));
                                path.line_to(at(27., y));
                                path.line_to(at(24., y + 3.));
                            }
                        }
                    }
                }
                if let Ok(path) = path.build() {
                    window.paint_path(path, rgb(MUTED));
                }
            },
        )
        .w(px(if self.trunk { 46. } else { 32. }))
        .flex_shrink_0()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::branch_graph::Node;
    use trama_core::catalog::{Entry, Filter, Kind};

    fn catalog(names: &str) -> Catalog {
        let mut c = Catalog::default();
        c.replace(
            names
                .split_whitespace()
                .map(|name| Entry::new(name.into(), Kind::Change, name.into(), vec![]))
                .collect(),
        );
        c
    }
    fn node(name: &str, origin: Origin) -> Node {
        Node {
            name: name.into(),
            source: String::new(),
            origin,
            integrated: Some(false),
        }
    }
    #[test]
    fn graph_order() {
        let c = catalog("B D G A C E F");
        let graph = Graph::from([
            ("A".into(), node("a", Origin::Base)),
            ("other".into(), node("other", Origin::Base)),
        ]);
        let rows = page(&c, &graph);
        assert_eq!(
            rows.iter()
                .map(|r| c.entries[c.visible[r.pos]].title.as_str())
                .collect::<Vec<_>>(),
            ["B", "D", "G", "A", "C", "E", "F"]
        );
        assert_eq!(rows.iter().filter(|r| r.mark != Mark::None).count(), 1);
        assert!(rows.iter().all(|r| r.trunk));
        assert!(
            page(&c, &Graph::new())
                .iter()
                .all(|r| !r.trunk && r.mark == Mark::None)
        );
        assert!(page(&Catalog::default(), &graph).is_empty());
    }
    #[test]
    fn graph_child_first() {
        let mut c = catalog("B C A");
        let graph = Graph::from([
            ("A".into(), node("a", Origin::Base)),
            ("B".into(), node("b", Origin::Branch("a".into()))),
            ("C".into(), node("c", Origin::Base)),
        ]);
        let rows = page(&c, &graph);
        assert_eq!(rows[0].lanes[0], Line::Child(true));
        assert_eq!(rows[1].lanes[0], Line::Through);
        assert_eq!(rows[1].start, Start::Base);
        assert_eq!(rows[2].lanes[0], Line::Parent(false));
        c.search(Filter::All, "B".into());
        assert_eq!(page(&c, &graph)[0].start, Start::Outside);
        c.visible = vec![0];
        c.visible.resize(100, 1);
        c.visible.push(2);
        assert_eq!(page(&c, &graph)[0].start, Start::Outside);
    }

    #[test]
    fn graph_catalog_pages_and_filters() -> std::io::Result<()> {
        use trama_core::catalog::{self, AgentState, Group, Publication};
        let tmp = tempfile::tempdir()?;
        for i in 0..101 {
            let path = if i == 100 {
                "specs/zz-needle".to_string()
            } else {
                format!("changes/item-{i:03}")
            };
            let dir = tmp.path().join("openspec").join(path);
            std::fs::create_dir_all(&dir)?;
            std::fs::write(
                dir.join(if i == 100 { "spec.md" } else { "proposal.md" }),
                "needle",
            )?;
        }
        let mut c = Catalog::default();
        c.replace(catalog::scan(tmp.path())?);
        c.entries[0].agent = AgentState::Working;
        c.entries[1].publication = Publication::Push;
        c.entries[2].publication = Publication::Pr;
        let graph = Graph::from([(c.entries[1].key.clone(), node("one", Origin::Base))]);
        let check = |c: &Catalog| {
            let rows = page(c, &graph);
            let keys = rows
                .iter()
                .map(|r| c.entries[c.visible[r.pos]].key.clone())
                .collect::<Vec<_>>();
            assert_eq!(
                keys,
                c.visible[c.page()]
                    .iter()
                    .map(|&i| c.entries[i].key.clone())
                    .collect::<Vec<_>>()
            );
            let mut map = crate::activity::Map::default();
            map.layout(c, 14, 5);
            for (_, _, pos) in map.cells().filter(|(_, _, pos)| c.page().contains(pos)) {
                assert_eq!(keys[pos - c.page().start], c.entries[c.visible[pos]].key);
            }
            keys
        };
        c.search(Filter::All, "needle".into());
        // La búsqueda conserva la selección aunque se desplace a la segunda página.
        c.select(0);
        let first = check(&c);
        assert_eq!(first.len(), 100);
        assert!(first[0].ends_with("zz-needle"));
        c.select(100);
        assert_eq!(check(&c).len(), 1);
        c.select(0);
        assert_eq!(first, check(&c));
        c.search(Filter::Changes, "needle".into());
        for group in Group::OPTIONS {
            c.subgroup(group);
            assert_eq!(check(&c).len(), if group == Group::All { 100 } else { 1 });
        }
        c.search(Filter::Pending, "needle".into());
        assert_eq!(check(&c).len(), 99);
        c.search(Filter::Specs, "needle".into());
        assert_eq!(check(&c).len(), 1);
        Ok(())
    }
}
