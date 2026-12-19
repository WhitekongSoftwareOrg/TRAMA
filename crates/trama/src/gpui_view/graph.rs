use gpui_kit::{Bounds, IntoElement, PathBuilder, Styled, canvas, fill, point, px, rgb, size};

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

const BASE: u32 = 0x62b6ff;
const BASE_X: f32 = 6.;
const DOT: f32 = 25.;
fn lane_x(lane: usize) -> f32 {
    44. + lane as f32 * 12.
}
const COLORS: [u32; 8] = [
    0x55dfae, 0xc49aff, 0xffae60, 0xff8099, 0x55dce5, 0xef93da, 0xc0df70, 0xffda73,
];

#[derive(Default)]
struct Lines {
    start: Start,
    color: u32,
    parent: u32,
    colors: [u32; 2],
    origin: Option<(f32, u32)>,
    // Dos carriles reutilizables para acotar el ancho en paneles estrechos.
    lanes: [Option<Track>; 2],
}

pub(super) struct Segment<'a> {
    pub pos: usize,
    pub entry: &'a Entry,
    pub link: Option<&'a Link>,
    pub trunk: bool,
    width: f32,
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
                width: 0.,
                lines: Lines::default(),
            }
        })
        .collect();
    let trunk = rows.iter().any(|r| r.link.is_some());
    // La paleta depende del proyecto completo y no de la página o del filtro.
    let mut names: Vec<_> = graph.links.values().map(|l| l.name.as_str()).collect();
    names.extend(
        graph
            .links
            .values()
            .filter_map(|l| crate::branches::local_base(&l.source)),
    );
    names.sort_unstable();
    names.dedup();
    let color = |name: &str| {
        if graph.base.strip_prefix("refs/heads/") == Some(name) {
            BASE
        } else {
            COLORS[names.binary_search(&name).unwrap_or_default() % COLORS.len()]
        }
    };
    for row in &mut rows {
        row.trunk = trunk;
        if let Some(link) = row.link {
            row.lines.color = color(&link.name);
        }
    }
    for child in 0..rows.len() {
        let Some(link) = rows[child].link.filter(|l| l.verified) else {
            continue;
        };
        let source = crate::branches::local_base(&link.source);
        if link.source == graph.base
            || source.is_some_and(|name| graph.base.strip_prefix("refs/heads/") == Some(name))
        {
            rows[child].lines.start = Start::Base;
            continue;
        }
        let Some(name) = source else {
            continue;
        };
        if name == link.name {
            continue;
        }
        rows[child].lines.parent = color(name);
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
            rows[i].lines.colors[lane] = color(name);
            rows[i].lines.lanes[lane] = Some(if i == parent {
                Track::Fork(child > parent)
            } else if i == child {
                Track::Child(parent > child)
            } else {
                Track::Through
            });
        }
    }
    let mut width: f32 = if trunk { 35. } else { 18. };
    for row in &mut rows {
        let lines = &mut row.lines;
        for (lane, track) in lines.lanes.iter().enumerate() {
            if track.is_some() {
                width = width.max(lane_x(lane) + 7.);
            }
            if matches!(track, Some(Track::Child(_))) {
                lines.origin = Some((lane_x(lane), lines.parent));
            }
        }
        match lines.start {
            Start::Base => lines.origin = Some((BASE_X, BASE)),
            Start::Continuation => {
                // No superponer una rama fuera de página a un carril que cruza esta fila.
                let lane = lines
                    .lanes
                    .iter()
                    .position(Option::is_none)
                    .unwrap_or(lines.lanes.len());
                lines.origin = Some((lane_x(lane), lines.parent));
                width = width.max(lane_x(lane) + 7.);
            }
            _ => {}
        }
    }
    for row in &mut rows {
        row.width = width;
    }
    rows
}

impl Segment<'_> {
    pub fn description(&self, en: bool, base: &str) -> String {
        let Some(link) = self.link else {
            return if en { "No branch" } else { "Sin rama" }.into();
        };
        let state = match (link.integrated, en) {
            (Some(false), false) if link.merged_into_origin => {
                "Sin integrar en la base seleccionada"
            }
            (Some(false), true) if link.merged_into_origin => "Not merged into the selected base",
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
        if link.merged_into_origin && link.source != base {
            let label = if en { "Merged into" } else { "Fusionada en" };
            text.push_str(&format!(
                " · {label} {}",
                crate::branches::local_base(&link.source).unwrap_or_default()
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

    fn destination(&self) -> Option<(f32, u32)> {
        let link = self.link?;
        if link.merged_into_origin {
            return self.lines.origin;
        }
        (link.integrated == Some(true)).then_some((BASE_X, BASE))
    }

    pub fn margin(self) -> impl IntoElement {
        let state = self.link.map(|l| l.integrated);
        let destination = self.destination();
        let origin = self.lines.origin;
        let merged_origin = destination.is_some() && destination == origin;
        let lines = self.lines;
        let trunk = self.trunk;
        let width = self.width;
        canvas(
            |_, _, _| (),
            move |bounds, _, window, _| {
                // La ordenación es la del catálogo. Cada fila representa una rama, no un commit.
                let y = f32::from(bounds.size.height) / 2.;
                // La rama nace abajo y se fusiona arriba, independientemente del orden de la lista.
                let fork_y = (y - 8.).max(0.);
                let merge_y = -fork_y;
                let top = -y;
                let bottom = y;
                let p = |x, dy| bounds.origin + point(px(x), px(y + dy));
                let node = |x, dy, r: f32, color| {
                    fill(
                        Bounds::new(p(x - r, dy - r), size(px(2. * r), px(2. * r))),
                        rgb(color),
                    )
                    .corner_radii(px(r))
                };
                let mut stroke = |path: PathBuilder, color| {
                    if let Ok(path) = path.build() {
                        window.paint_path(path, rgb(color));
                    }
                };
                if trunk {
                    let mut path = PathBuilder::stroke(px(2.));
                    path.move_to(p(BASE_X, top));
                    path.line_to(p(BASE_X, bottom));
                    stroke(path, BASE);
                }
                for (lane, track) in lines.lanes.into_iter().enumerate() {
                    let Some(track) = track else { continue };
                    let x = lane_x(lane);
                    let mut path = PathBuilder::stroke(px(2.));
                    match track {
                        Track::Through => {
                            path.move_to(p(x, top));
                            path.line_to(p(x, bottom));
                        }
                        Track::Fork(down) => {
                            let sign = if down { 1. } else { -1. };
                            path.move_to(p(DOT, 0.));
                            path.curve_to(p(x, sign * 14.), p(x, 0.));
                            path.line_to(p(x, if down { bottom } else { top }));
                        }
                        Track::Child(down) => {
                            path.move_to(p(x, if down { bottom } else { top }));
                            path.line_to(p(
                                x,
                                if down && merged_origin {
                                    merge_y
                                } else {
                                    fork_y
                                },
                            ));
                        }
                    }
                    stroke(path, lines.colors[lane]);
                }
                if lines.start == Start::Continuation
                    && let Some((x, color)) = origin
                {
                    let mut path = PathBuilder::stroke(px(2.));
                    path.move_to(p(x - 3., fork_y + 4.));
                    path.line_to(p(x, fork_y));
                    path.line_to(p(x + 3., fork_y + 4.));
                    if merged_origin {
                        path.move_to(p(x, fork_y));
                        path.line_to(p(x, merge_y));
                    }
                    stroke(path, color);
                }
                let Some(integrated) = state else {
                    window.paint_quad(node(if trunk { DOT } else { 9. }, 0., 2.5, super::MUTED));
                    return;
                };
                // Reservar un tramo recto junto al nodo para distinguir salida y retorno.
                let bend = fork_y.min(18.);
                let mut path = PathBuilder::stroke(px(2.3));
                if let Some((x, _)) = origin {
                    path.move_to(p(x, fork_y));
                    path.cubic_bezier_to(
                        p(DOT, fork_y - bend),
                        p(x, fork_y - bend * 0.55),
                        p(DOT, fork_y - bend * 0.45),
                    );
                } else {
                    path.move_to(p(DOT, 10.));
                }
                path.line_to(p(DOT, 0.));
                if let Some((x, _)) = destination {
                    path.line_to(p(DOT, merge_y + bend));
                    path.cubic_bezier_to(
                        p(x, merge_y),
                        p(DOT, merge_y + bend * 0.45),
                        p(x, merge_y + bend * 0.55),
                    );
                }
                stroke(path, lines.color);
                if let Some((x, color)) = origin {
                    window.paint_quad(node(x, fork_y, 3., color));
                }
                if let Some((x, color)) = destination {
                    window.paint_quad(node(x, merge_y, 5., color));
                    window.paint_quad(node(x, merge_y, 2.3, super::PANEL));
                }
                window.paint_quad(node(DOT, 0., 5., lines.color));
                if destination.is_none() {
                    window.paint_quad(node(DOT, 0., 2.7, super::PANEL));
                    if integrated.is_none() {
                        window.paint_quad(node(DOT, 0., 1.3, super::MUTED));
                    }
                }
            },
        )
        .w(px(width))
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
    fn merge_uses_the_selected_base_color_only_when_confirmed() {
        let c = catalog(&["A"]);
        let mut graph = Graph::default();
        graph.base = "refs/heads/develop".into();
        for integrated in [None, Some(false), Some(true)] {
            graph.links.insert(
                "A".into(),
                Link {
                    name: "A".into(),
                    source: graph.base.clone(),
                    verified: true,
                    integrated,
                    ..Default::default()
                },
            );
            let rows = page(&c, &graph);
            assert_eq!(rows[0].lines.origin, Some((BASE_X, BASE)));
            assert_ne!(rows[0].lines.color, BASE);
            assert_eq!(
                rows[0].destination(),
                (integrated == Some(true)).then_some((BASE_X, BASE))
            );
        }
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
        graph
            .links
            .get_mut(std::path::Path::new("B"))
            .unwrap()
            .merged_into_origin = true;
        let rows = page(&c, &graph);
        let parent_color = rows[2].lines.color;
        assert_ne!(parent_color, rows[0].lines.color);
        assert_ne!(parent_color, BASE);
        assert_eq!(rows[0].destination(), Some((lane_x(0), parent_color)));
        assert_eq!(rows[1].destination(), None);
        assert_eq!(rows[1].lines.colors[0], parent_color);
        assert_eq!(rows[0].lines.lanes[0], Some(Track::Child(true)));
        assert_eq!(rows[1].lines.start, Start::Base);
        assert_eq!(rows[1].lines.lanes[0], Some(Track::Through));
        assert_eq!(rows[2].lines.lanes[0], Some(Track::Fork(false)));
        c.visible.pop();
        assert_eq!(
            page(&c, &graph)[0].destination(),
            Some((lane_x(0), parent_color))
        );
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
