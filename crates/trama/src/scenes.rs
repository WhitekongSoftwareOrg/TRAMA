//! Escenas locales de bas3line/ascii. Licencia en panel/scenes/LICENSE.
use flate2::read::GzDecoder;
use ratatui::prelude::*;
use std::io::{BufRead, BufReader, Read};
use trama_storage::Result;

const ASSETS: &[(&str, &[u8])] = include!(concat!(env!("OUT_DIR"), "/scenes.rs"));
const DOTS: [u8; 8] = [1, 8, 2, 16, 4, 32, 64, 128];
const SHADES: [u8; 9] = [0, 1, 33, 161, 165, 181, 189, 253, 255];

pub struct Scene {
    index: usize,
    width: usize,
    height: usize,
    pixels: Vec<u16>,
    colors: Vec<(u16, Color, Color)>,
    frame: usize,
}

impl Scene {
    pub fn first() -> Result<Self> {
        Self::load(
            ASSETS
                .iter()
                .position(|(name, _)| *name == "night coast")
                .ok_or("night coast")?,
        )
    }
    pub fn load(index: usize) -> Result<Self> {
        if index >= ASSETS.len() {
            return Err("Invalid scene".into());
        }
        let mut reader = BufReader::new(GzDecoder::new(ASSETS[index].1));
        let mut header = String::new();
        reader.read_line(&mut header)?;
        let data: serde_json::Value = serde_json::from_str(&header)?;
        let width = serde_json::from_value::<usize>(data["w"].clone())?;
        let height = serde_json::from_value::<usize>(data["h"].clone())?;
        let palette = serde_json::from_value::<Vec<[u8; 3]>>(data["colors"].clone())?;
        let colors = palette
            .into_iter()
            .map(|rgb| {
                let [r, g, b] = rgb.map(u16::from);
                let level = (2 * r + 4 * g + b + 3 * r.max(g).max(b)) / 10;
                let [ir, ig, ib] = rgb.map(|c| (c as f32 * 1.02 + 3.).round() as u8);
                (
                    level,
                    Color::Rgb(ir, ig, ib),
                    Color::Rgb(rgb[0] / 2, rgb[1] / 2, rgb[2] / 2),
                )
            })
            .collect::<Vec<_>>();
        let mut bytes = Vec::new();
        reader.read_to_end(&mut bytes)?;
        let pixels = bytes
            .as_chunks::<2>()
            .0
            .iter()
            .map(|p| u16::from_le_bytes(*p))
            .collect::<Vec<_>>();
        if width < 2
            || height < 4
            || pixels.is_empty()
            || !pixels.len().is_multiple_of(width * height)
            || pixels.iter().any(|&p| p as usize >= colors.len())
        {
            return Err("Escena dañada".into());
        }
        Ok(Self {
            index,
            width,
            height,
            pixels,
            colors,
            frame: 0,
        })
    }

    pub fn advance(&mut self) -> Result<()> {
        self.frame += 1;
        if self.frame * self.width * self.height >= self.pixels.len() {
            *self = Self::load((self.index + 1) % ASSETS.len())?;
        }
        Ok(())
    }

    pub fn credit(&self) -> String {
        format!("{}  ·  github.com/bas3line/ascii", ASSETS[self.index].0)
    }
}

fn sample(i: usize, size: usize, source: usize, step: usize) -> usize {
    if size * step > source {
        let denom = (size - 1).max(1);
        (i / step * (source - step) + denom / 2) / denom + i % step
    } else {
        (2 * i + 1) * source / (2 * size * step)
    }
}

impl Widget for &Scene {
    fn render(self, area: Rect, buf: &mut Buffer) {
        for y in 0..area.height {
            let rows: [usize; 4] = std::array::from_fn(|i| {
                (self.frame * self.height
                    + sample(y as usize * 4 + i, area.height as usize, self.height, 4))
                    * self.width
            });
            for x in 0..area.width {
                let col: [usize; 2] = std::array::from_fn(|i| {
                    sample(x as usize * 2 + i, area.width as usize, self.width, 2)
                });
                let dots: [_; 8] = std::array::from_fn(|i| {
                    self.colors[self.pixels[rows[i / 2] + col[i % 2]] as usize]
                });
                let mut ordered = dots;
                ordered.sort_unstable_by_key(|dot| dot.0);
                let (lo, hi) = (ordered[0].0, ordered[7].0);
                let mask = if hi - lo < 14 {
                    SHADES[((hi + lo) / 34).min(8) as usize]
                } else {
                    dots.iter()
                        .zip(DOTS)
                        .filter(|(dot, _)| dot.0 > (hi + lo) / 2)
                        .map(|(_, bit)| bit)
                        .sum()
                };
                let symbol = if mask == 0 {
                    ' '
                } else {
                    char::from_u32(0x2800 + mask as u32).unwrap()
                };
                buf[(area.x + x, area.y + y)]
                    .set_char(symbol)
                    .set_fg(ordered[7].1)
                    .set_bg(ordered[2].2);
            }
        }
    }
}

#[cfg(feature = "gtk-reference")]
pub fn banner(title: &gtk::Label) -> gtk::Widget {
    use gtk::{cairo, glib, prelude::*};
    use std::{cell::RefCell, rc::Rc, time::Duration};
    let Ok(scene) = Scene::first() else {
        return title.clone().upcast();
    };
    let surface = Rc::new(RefCell::new(scene));
    let overlay = gtk::Overlay::new();
    let area = gtk::DrawingArea::new();
    area.set_content_height(82);
    area.set_hexpand(true);
    overlay.set_child(Some(&area));
    title.set_halign(gtk::Align::Start);
    title.set_margin_start(18);
    title.add_css_class("landscape");
    overlay.add_overlay(title);
    let credit = gtk::Label::new(Some(&surface.borrow().credit()));
    credit.set_ellipsize(gtk::pango::EllipsizeMode::Middle);
    credit.set_halign(gtk::Align::End);
    credit.set_valign(gtk::Align::End);
    credit.set_margin_end(10);
    credit.set_margin_bottom(4);
    credit.add_css_class("landscape");
    credit.add_css_class("caption");
    overlay.add_overlay(&credit);
    area.set_draw_func({
        let surface = surface.clone();
        move |_, ctx, w, h| {
            if w <= 0 || h <= 0 {
                return;
            }
            let scene = surface.borrow();
            let (width, height) = (scene.width, scene.height);
            let start = width * height * scene.frame;
            let mut data = Vec::with_capacity(width * height * 4);
            for &index in &scene.pixels[start..start + width * height] {
                if let Color::Rgb(r, g, b) = scene.colors[index as usize].1 {
                    data.extend(u32::from_be_bytes([255, r, g, b]).to_ne_bytes())
                }
            }
            let Ok(image) = cairo::ImageSurface::create_for_data(
                data,
                cairo::Format::Rgb24,
                width as i32,
                height as i32,
                4 * width as i32,
            ) else {
                return;
            };
            let scale = (w as f64 / width as f64).max(h as f64 / height as f64);
            let _ = ctx.save();
            ctx.scale(scale, scale);
            let _ = ctx.set_source_surface(&image, 0., (h as f64 / scale - height as f64) * 0.5);
            ctx.source().set_filter(cairo::Filter::Nearest);
            let _ = ctx.paint();
            let _ = ctx.restore();
            let shade = cairo::LinearGradient::new(0., 0., w.into(), 0.);
            shade.add_color_stop_rgba(0., 0., 0., 0., 0.82);
            shade.add_color_stop_rgba(0.65, 0., 0., 0., 0.08);
            shade.add_color_stop_rgba(1., 0., 0., 0., 0.65);
            let _ = ctx.set_source(&shade);
            let _ = ctx.paint();
        }
    });
    let weak = area.downgrade();
    let credit = credit.downgrade();
    glib::timeout_add_local(Duration::from_millis(250), move || {
        let (Some(area), Some(credit)) = (weak.upgrade(), credit.upgrade()) else {
            return glib::ControlFlow::Break;
        };
        if area.is_mapped() {
            let mut scene = surface.borrow_mut();
            if scene.advance().is_err() {
                return glib::ControlFlow::Break;
            }
            credit.set_text(&scene.credit());
            area.queue_draw();
        }
        glib::ControlFlow::Continue
    });
    overlay.upcast()
}

#[cfg(feature = "gpui")]
impl Scene {
    pub fn next_landscape(&mut self) -> Result<()> {
        *self = Self::load((self.index + 1) % ASSETS.len())?;
        Ok(())
    }
    pub fn image(&self) -> std::sync::Arc<gpui_kit::RenderImage> {
        let data = image::RgbaImage::from_fn(self.width as u32, self.height as u32, |x, y| {
            let index = self.pixels[y as usize * self.width + x as usize];
            let Color::Rgb(r, g, b) = self.colors[index as usize].1 else {
                unreachable!()
            };
            image::Rgba([b, g, r, 255])
        });
        std::sync::Arc::new(gpui_kit::RenderImage::new([image::Frame::new(data)]))
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn text_and_rotation() -> Result<()> {
        let mut scene = Scene::first()?;
        let start = scene.credit();
        for _ in 0..40 {
            scene.advance()?
        }
        assert_ne!(scene.credit(), start);
        for size in [(1, 1), (22, 7), (116, 32)] {
            let area = Rect::new(0, 0, size.0, size.1);
            let mut buffer = Buffer::empty(area);
            (&scene).render(area, &mut buffer);
            assert!(buffer.content.iter().any(|c| c.symbol() != " "));
        }
        for i in 0..ASSETS.len() {
            Scene::load(i)?;
        }
        Ok(())
    }
}
