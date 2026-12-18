//! Cada pestaña del navegador instancia su propia máquina de estados.
//! El adaptador de DOM mantiene los textos y los secretos fuera de memoria compartida.
use std::cell::Cell;

#[derive(Clone, Copy, Default)]
struct View {
    authenticated: bool,
    width: u32,
    height: u32,
}
thread_local!(static VIEW: Cell<View> = Cell::default());

#[link(wasm_import_module = "dom")]
unsafe extern "C" {
    fn resize(width: u32, height: u32);
    fn cells(row: u32) -> u32;
    fn draw(row: u32, index: u32);
    fn cursor(x: u32, y: u32);
}

#[unsafe(no_mangle)]
pub extern "C" fn start(ticket: bool, resume: bool) -> u32 {
    VIEW.set(View::default());
    if ticket {
        1
    } else if resume {
        2
    } else {
        0
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn authorize() {
    VIEW.set(View {
        authenticated: true,
        ..Default::default()
    });
}

#[unsafe(no_mangle)]
pub extern "C" fn frame(width: u32, height: u32, x: u32, y: u32) -> bool {
    let old = VIEW.get();
    if !old.authenticated || width == 0 || height == 0 || width.saturating_mul(height) > 4_194_304 {
        return false;
    }
    VIEW.set(View {
        width,
        height,
        ..old
    });
    // Las importaciones solo reciben índices y coordenadas del marco actual.
    unsafe {
        if old.width != width || old.height != height {
            resize(width, height)
        }
        for row in 0..height {
            for index in 0..cells(row).min(width) {
                draw(row, index);
            }
        }
        cursor(x.min(width - 1), y.min(height));
    }
    true
}

#[unsafe(no_mangle)]
pub extern "C" fn position(offset: f64, extent: f64, vertical: bool) -> i32 {
    let v = VIEW.get();
    let size = if vertical { v.height } else { v.width };
    if size == 0 || !extent.is_finite() || !(0.0..extent).contains(&offset) {
        return -1;
    }
    (offset / extent * f64::from(size)) as i32
}

#[unsafe(no_mangle)]
pub extern "C" fn accept_key(ch: u32, ctrl: bool, meta: bool, modifier: bool) -> bool {
    VIEW.get().width > 0
        && !meta
        && !modifier
        && !(ctrl && matches!(char::from_u32(ch), Some('r' | 'w' | 't' | 'l')))
}
