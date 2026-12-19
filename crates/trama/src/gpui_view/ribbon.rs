//! Fondo sin controles. Solo esta entidad solicita fotogramas mientras se pinta Inicio.
use super::*;
use std::{cell::RefCell, f32::consts::TAU, rc::Rc, time::Instant};

const STEPS: usize = 240;
const PERIOD: f32 = 1.;
type Section = [Point<Pixels>; 2];

fn section(bounds: Bounds<Pixels>, t: f32) -> Section {
    let (w, h) = (f32::from(bounds.size.width), f32::from(bounds.size.height));
    let u = TAU * t;
    let (s, c) = u.sin_cos();
    // Proyección de un lazo con profundidad sin(u). La normal transversal
    // gira media vuelta en el plano normal a la tangente espacial.
    let x = 0.39 * w;
    let y = 0.31 * h;
    let dx = -x * s;
    let dy = 2. * y * (2. * u).cos() + 0.09 * h * s;
    let dz = x * c;
    let length = dx.hypot(dy);
    let (twist, normal) = (u * 0.5 - 0.48).sin_cos();
    let tangent = twist * dz / length.hypot(dz);
    [-1., 1.].map(|side| {
        let scale = side * (0.115 * h).min(0.098 * w) / length;
        bounds.origin
            + point(
                px(w * 0.5 + x * c + scale * (-dy * normal + dx * tangent)),
                px(h * 0.5 + y * (2. * u).sin() - 0.09 * h * c
                    + scale * (dx * normal + dy * tangent)),
            )
    })
}

fn phase(seconds: f32) -> f32 {
    seconds.rem_euclid(PERIOD) / PERIOD
}

fn between([a, b]: Section, f: f32) -> Point<Pixels> {
    a + (b - a) * f
}

const MOTIF: &[u8] = b".:+*# ";

#[derive(Debug, Clone, Copy, PartialEq)]
struct Mark {
    center: Point<Pixels>,
    glyph: usize,
    near: bool,
    edge: bool,
}

struct Mesh {
    bounds: Bounds<Pixels>,
    sections: Vec<Section>,
    columns: usize,
    rows: usize,
    cell: Size<Pixels>,
    stride: usize,
    front: Vec<bool>,
}

impl Mesh {
    fn new(bounds: Bounds<Pixels>, cell: Size<Pixels>) -> Self {
        let mut sections: Vec<_> = (0..STEPS)
            .map(|i| section(bounds, i as f32 / STEPS as f32))
            .collect();
        let [a, b] = sections[0];
        sections.push([b, a]);
        let length: f32 = sections
            .windows(2)
            .map(|pair| {
                let d = between(pair[1], 0.5) - between(pair[0], 0.5);
                f32::from(d.x).hypot(d.y.into())
            })
            .sum();
        let pitch = f32::from(cell.width).hypot(cell.height.into());
        let repeats = (length / (pitch * MOTIF.len() as f32)).round().max(1.) as usize;
        let width =
            (0.23 * f32::from(bounds.size.height)).min(0.196 * f32::from(bounds.size.width));
        let rows = (width / f32::from(cell.height)).round().max(2.) as usize + 1;
        let stride = (bounds.size.width / cell.width).ceil().max(1.) as usize;
        let height = (bounds.size.height / cell.height).ceil().max(1.) as usize;
        let mut mesh = Self {
            bounds,
            sections,
            columns: repeats * MOTIF.len(),
            rows,
            cell,
            stride,
            front: vec![false; stride * height],
        };
        mesh.reserve_front();
        mesh
    }

    fn sample(&self, t: f32) -> Section {
        let i = (t as usize).min(STEPS - 1);
        [0, 1].map(|j| between([self.sections[i][j], self.sections[i + 1][j]], t - i as f32))
    }

    fn marks(&self, phase: f32) -> impl Iterator<Item = Mark> + '_ {
        (0..self.columns).flat_map(move |column| {
            let offset = column as f32 + phase * MOTIF.len() as f32;
            let wrap = offset >= self.columns as f32;
            let t = (offset % self.columns as f32) * STEPS as f32 / self.columns as f32;
            let section = self.sample(t);
            (0..self.rows).map(move |row| {
                // Las filas reflejadas comparten motivo al cruzar la media torsión.
                let opposite = self.rows - 1 - row;
                let lane = row.min(opposite);
                let v = if wrap { opposite } else { row };
                Mark {
                    center: between(section, v as f32 / (self.rows - 1) as f32),
                    glyph: (column + lane) % MOTIF.len(),
                    near: t < STEPS as f32 * 0.5,
                    edge: lane == 0,
                }
            })
        })
    }

    fn index(&self, center: Point<Pixels>) -> Option<usize> {
        let p = center - self.bounds.origin;
        if p.x < px(0.)
            || p.y < px(0.)
            || p.x >= self.bounds.size.width
            || p.y >= self.bounds.size.height
        {
            return None;
        }
        Some((p.y / self.cell.height) as usize * self.stride + (p.x / self.cell.width) as usize)
    }

    // Reservar también los huecos. Cada franja de una fila cubre desde
    // el primer hasta el último contacto con el cuadrilátero cercano.
    fn reserve_front(&mut self) {
        for pair in self.sections[..=STEPS / 2].windows(2) {
            let corners = [pair[0][0], pair[0][1], pair[1][1], pair[1][0]].map(|p| {
                let d = p - self.bounds.origin;
                (d.x / self.cell.width, d.y / self.cell.height)
            });
            let first = corners.iter().map(|p| p.1 as usize).min().unwrap();
            let last = corners.iter().map(|p| p.1 as usize).max().unwrap();
            for row in first..=last.min(self.front.len() / self.stride - 1) {
                let top = row as f32;
                let mut left = self.stride;
                let mut right = 0;
                for i in 0..4 {
                    let (x, y) = corners[i];
                    let (u, v) = corners[(i + 1) % 4];
                    if y.max(v) < top || y.min(v) > top + 1. {
                        continue;
                    }
                    for edge in [top, top + 1.] {
                        let f = if y == v {
                            edge - top
                        } else {
                            ((edge - y) / (v - y)).clamp(0., 1.)
                        };
                        let column = (x + f * (u - x)) as usize;
                        left = left.min(column);
                        right = right.max(column);
                    }
                }
                let base = row * self.stride;
                if left < self.stride {
                    self.front[base + left..=base + right.min(self.stride - 1)].fill(true);
                }
            }
        }
    }

    fn frame(&self, phase: f32) -> impl Iterator<Item = Mark> {
        let mut cells: Vec<Option<Mark>> = vec![None; self.front.len()];
        for mark in self.marks(phase) {
            if let Some(i) = self.index(mark.center)
                && (mark.near || !self.front[i])
                && MOTIF[mark.glyph] != b' '
            {
                // En los pliegues, dos centros en celdas contiguas pueden
                // quedar casi en el mismo píxel. Mantener el avance subcelda.
                let row = i / self.stride;
                let x = i % self.stride;
                let start = x.saturating_sub(1);
                let end = (x + 2).min(self.stride);
                let overlaps = (row.saturating_sub(1)
                    ..=(row + 1).min(cells.len() / self.stride - 1))
                    .any(|y| {
                        let base = y * self.stride;
                        cells[base + start..base + end]
                            .iter()
                            .flatten()
                            .any(|other| {
                                let d = mark.center - other.center;
                                d.x.abs() < self.cell.width && d.y.abs() < self.cell.height * 0.7
                            })
                    });
                if !overlaps {
                    cells[i].get_or_insert(mark);
                }
            }
        }
        cells.into_iter().flatten()
    }
}

pub(super) const ICE: [u32; 3] = [0x439bd6, 0x80dfff, 0xe4fdff];

struct Drawing {
    mesh: Mesh,
    scale: f32,
    glyphs: [Vec<ShapedLine>; ICE.len()],
}

impl Drawing {
    fn new(bounds: Bounds<Pixels>, w: &Window) -> Self {
        let glyphs = ICE.map(|color| {
            let run = TextRun {
                len: 1,
                font: font("monospace"),
                color: rgb(color).into(),
                background_color: None,
                underline: None,
                strikethrough: None,
            };
            // Componer cada signo por separado impide las ligaduras.
            MOTIF
                .iter()
                .map(|&ch| {
                    w.text_system().shape_line(
                        char::from(ch).to_string().into(),
                        px(13.),
                        std::slice::from_ref(&run),
                        None,
                    )
                })
                .collect::<Vec<_>>()
        });
        let line = &glyphs[0][0];
        let cell = size(line.width, line.ascent + line.descent);
        Self {
            mesh: Mesh::new(bounds, cell),
            scale: w.scale_factor(),
            glyphs,
        }
    }

    fn paint(&self, phase: f32, w: &mut Window, cx: &mut App) {
        let cell = self.mesh.cell;
        for mark in self.mesh.frame(phase) {
            let tone = if mark.edge { 2 } else { usize::from(mark.near) };
            let origin = mark.center - point(cell.width * 0.5, cell.height * 0.5);
            let _ = self.glyphs[tone][mark.glyph].paint(
                origin,
                cell.height,
                TextAlign::Left,
                None,
                w,
                cx,
            );
        }
    }
}

pub(super) struct Ribbon {
    start: Instant,
    drawing: Rc<RefCell<Option<Drawing>>>,
}

impl Default for Ribbon {
    fn default() -> Self {
        Self {
            start: Instant::now(),
            drawing: Default::default(),
        }
    }
}

impl Render for Ribbon {
    fn render(&mut self, w: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        w.request_animation_frame();
        let drawing = self.drawing.clone();
        let start = self.start;
        canvas(
            |_, _, _| (),
            move |bounds, _, w, cx| {
                let mut cache = drawing.borrow_mut();
                if cache
                    .as_ref()
                    .is_none_or(|d| d.mesh.bounds != bounds || d.scale != w.scale_factor())
                {
                    *cache = Some(Drawing::new(bounds, w));
                }
                if let Some(drawing) = cache.as_ref() {
                    drawing.paint(phase(start.elapsed().as_secs_f32()), w, cx);
                }
            },
        )
        .absolute()
        .size_full()
    }
}

#[core::prelude::v1::test]
fn continuous_loop() {
    let bounds = Bounds::new(point(px(0.), px(0.)), size(px(1280.), px(800.)));
    let mesh = Mesh::new(bounds, size(px(8.), px(15.)));
    for side in 0..2 {
        let d = section(bounds, 1.)[side] - section(bounds, 0.)[1 - side];
        assert!(d.x.abs() + d.y.abs() < px(0.001));
        assert_eq!(mesh.sample(0.)[side], mesh.sample(STEPS as f32)[1 - side]);
    }
    let frame = |seconds| mesh.marks(phase(seconds)).collect::<Vec<_>>();
    let initial = frame(0.);
    assert_eq!(
        mesh.frame(phase(0.)).collect::<Vec<_>>(),
        mesh.frame(phase(PERIOD)).collect::<Vec<_>>()
    );
    for fraction in [0.25, 0.5] {
        let moved = frame(PERIOD * fraction);
        for (i, &sign) in MOTIF.iter().enumerate() {
            let mark = moved[i * mesh.rows];
            assert_eq!(MOTIF[mark.glyph], sign);
            let t = (i as f32 + fraction * MOTIF.len() as f32) * STEPS as f32 / mesh.columns as f32;
            assert_eq!(mark.center, mesh.sample(t)[0]);
            assert_ne!(mark.center, initial[i * mesh.rows].center);
        }
    }
    let last = (mesh.columns - 2) * mesh.rows;
    let seam = 2. * PERIOD / MOTIF.len() as f32;
    for seconds in [seam - 0.0001, seam, seam + 0.0001] {
        let mark = frame(seconds)[last];
        assert_eq!(MOTIF[mark.glyph], b'#');
        let d = mark.center - initial[mesh.rows - 1].center;
        assert!(d.x.abs() + d.y.abs() < px(0.1));
    }
    assert_eq!(initial, frame(PERIOD));
}

#[core::prelude::v1::test]
fn ascii_depth() {
    for (width, height) in [(1280., 800.), (640., 480.)] {
        let bounds = Bounds::new(point(px(0.), px(0.)), size(px(width), px(height)));
        let mesh = Mesh::new(bounds, size(px(8.), px(15.)));
        for i in 0..60 {
            let phase = i as f32 / 60.;
            let mut used = std::collections::HashSet::new();
            for mark in mesh.frame(phase) {
                let cell = mesh.index(mark.center).unwrap();
                assert!(MOTIF[mark.glyph].is_ascii_graphic());
                assert!(used.insert(cell));
                assert!(mark.near || !mesh.front[cell]);
            }
            assert!(!used.is_empty());
            // La rama lejana atraviesa el centro, incluso bajo espacios vacíos.
            let crossing = mesh
                .marks(phase)
                .filter(|m| !m.near && MOTIF[m.glyph] != b' ')
                .filter(|m| {
                    (m.center.x - px(width * 0.5)).abs() < px(0.02 * width)
                        && (m.center.y - px(height * 0.5)).abs() < px(0.025 * height)
                })
                .map(|m| mesh.index(m.center).unwrap())
                .collect::<Vec<_>>();
            assert!(!crossing.is_empty());
            assert!(crossing.iter().all(|&cell| mesh.front[cell]));
        }
    }
}
