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

struct Mesh {
    bounds: Bounds<Pixels>,
    sections: Vec<Section>,
}

impl Mesh {
    fn new(bounds: Bounds<Pixels>) -> Self {
        let mut sections: Vec<_> = (0..STEPS)
            .map(|i| section(bounds, i as f32 / STEPS as f32))
            .collect();
        let [a, b] = sections[0];
        sections.push([b, a]);
        Self { bounds, sections }
    }

    fn sample(&self, t: f32) -> Section {
        let i = (t as usize).min(STEPS - 1);
        [0, 1].map(|j| between([self.sections[i][j], self.sections[i + 1][j]], t - i as f32))
    }

    fn paint(&self, phase: f32, w: &mut Window) {
        // Pintar primero la mitad lejana para ocultar su trama en el cruce.
        for start in [STEPS / 2, 0] {
            let end = start + STEPS / 2;
            let surface = &self.sections[start..=end];
            let mut fill = PathBuilder::fill();
            fill.move_to(surface[0][0]);
            for p in &surface[1..] {
                fill.line_to(p[0]);
            }
            for p in surface.iter().rev() {
                fill.line_to(p[1]);
            }
            fill.close();
            if let Ok(path) = fill.build() {
                w.paint_path(
                    path,
                    linear_gradient(
                        125.,
                        linear_color_stop(rgb(0x134d8a), 0.),
                        linear_color_stop(rgb(0x72d9ff), 1.),
                    ),
                );
            }
            let mut grid = PathBuilder::stroke(px(1.));
            for j in 1..10 {
                let v = j as f32 / 10.;
                grid.move_to(between(surface[0], v));
                for p in &surface[1..] {
                    grid.line_to(between(*p, v));
                }
            }
            let mut edge = PathBuilder::stroke(px(2.4));
            // Cinco pasos por celda. Recortar trazos en cada mitad, incluida la unión.
            let mut t = start as f32 - 5. + phase * 5.;
            while t < end as f32 {
                if t >= start as f32 {
                    let [a, b] = self.sample(t);
                    grid.move_to(a);
                    grid.line_to(b);
                }
                let left = t.max(start as f32);
                let right = (t + 3.).min(end as f32);
                if right > left {
                    for side in 0..2 {
                        edge.move_to(self.sample(left)[side]);
                        for i in (left as usize + 1)..right.ceil() as usize {
                            edge.line_to(self.sections[i][side]);
                        }
                        edge.line_to(self.sample(right)[side]);
                    }
                }
                t += 5.;
            }
            if let Ok(path) = grid.build() {
                w.paint_path(path, rgba(0xcbf6ff99));
            }
            if let Ok(path) = edge.build() {
                w.paint_path(path, rgb(0xe4fdff));
            }
        }
    }
}

pub(super) struct Ribbon {
    start: Instant,
    mesh: Rc<RefCell<Option<Mesh>>>,
}

impl Default for Ribbon {
    fn default() -> Self {
        Self {
            start: Instant::now(),
            mesh: Default::default(),
        }
    }
}

impl Render for Ribbon {
    fn render(&mut self, w: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        w.request_animation_frame();
        let mesh = self.mesh.clone();
        let start = self.start;
        canvas(
            |_, _, _| (),
            move |bounds, _, w, _| {
                let mut cache = mesh.borrow_mut();
                if cache.as_ref().is_none_or(|m| m.bounds != bounds) {
                    *cache = Some(Mesh::new(bounds));
                }
                if let Some(m) = cache.as_ref() {
                    m.paint(phase(start.elapsed().as_secs_f32()), w);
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
    let mesh = Mesh::new(bounds);
    for side in 0..2 {
        let d = section(bounds, 1.)[side] - section(bounds, 0.)[1 - side];
        assert!(d.x.abs() + d.y.abs() < px(0.001));
        assert_eq!(mesh.sample(0.)[side], mesh.sample(STEPS as f32)[1 - side]);
    }
    let frame = |seconds| {
        (0..48)
            .map(|i| mesh.sample(i as f32 * 5. + phase(seconds) * 5.))
            .collect::<Vec<_>>()
    };
    assert_ne!(frame(0.), frame(PERIOD * 0.5));
    assert_eq!(frame(0.), frame(PERIOD));
}
