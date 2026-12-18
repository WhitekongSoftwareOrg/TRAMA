use serde_json::Value;
use std::io::{self, Read, Write};

pub const MAX_FRAME: usize = 16 * 1024 * 1024;

#[repr(u8)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Control = 1,
    Data = 2,
    Resize = 3,
    Input = 4,
    Exit = 5,
}

impl Kind {
    fn from_byte(b: u8) -> io::Result<Self> {
        match b {
            1 => Ok(Self::Control),
            2 => Ok(Self::Data),
            3 => Ok(Self::Resize),
            4 => Ok(Self::Input),
            5 => Ok(Self::Exit),
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidData,
                format!("unknown mux frame kind {b}"),
            )),
        }
    }
}

pub fn write_frame<W: Write>(w: &mut W, kind: Kind, payload: &[u8]) -> io::Result<()> {
    let len = u32::try_from(payload.len())
        .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "frame too large"))?;
    let mut header = [0u8; 5];
    header[0] = kind as u8;
    header[1..5].copy_from_slice(&len.to_be_bytes());
    w.write_all(&header)?;
    if !payload.is_empty() {
        w.write_all(payload)?;
    }
    w.flush()
}

pub fn read_frame<R: Read>(r: &mut R) -> io::Result<(Kind, Vec<u8>)> {
    let mut header = [0u8; 5];
    r.read_exact(&mut header)?;
    let kind = Kind::from_byte(header[0])?;
    let len = u32::from_be_bytes([header[1], header[2], header[3], header[4]]) as usize;
    if len > MAX_FRAME {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "mux frame exceeds limit",
        ));
    }
    let mut payload = vec![0u8; len];
    if len > 0 {
        r.read_exact(&mut payload)?;
    }
    Ok((kind, payload))
}

pub fn write_json<W: Write>(w: &mut W, value: &Value) -> io::Result<()> {
    let bytes = serde_json::to_vec(value)
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
    write_frame(w, Kind::Control, &bytes)
}

pub fn read_json<R: Read>(r: &mut R) -> io::Result<Value> {
    let (kind, payload) = read_frame(r)?;
    if kind != Kind::Control {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "expected control frame",
        ));
    }
    serde_json::from_slice(&payload).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))
}

pub fn write_resize<W: Write>(w: &mut W, rows: u16, cols: u16) -> io::Result<()> {
    let mut buf = [0u8; 4];
    buf[0..2].copy_from_slice(&rows.to_be_bytes());
    buf[2..4].copy_from_slice(&cols.to_be_bytes());
    write_frame(w, Kind::Resize, &buf)
}

pub fn parse_resize(payload: &[u8]) -> io::Result<(u16, u16)> {
    if payload.len() != 4 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid resize frame",
        ));
    }
    Ok((
        u16::from_be_bytes([payload[0], payload[1]]),
        u16::from_be_bytes([payload[2], payload[3]]),
    ))
}

pub fn write_input<W: Write>(w: &mut W, data: &[u8], paste: bool) -> io::Result<()> {
    let mut buf = Vec::with_capacity(1 + data.len());
    buf.push(u8::from(paste));
    buf.extend_from_slice(data);
    write_frame(w, Kind::Input, &buf)
}

pub fn parse_input(payload: &[u8]) -> io::Result<(bool, &[u8])> {
    let (&flag, rest) = payload
        .split_first()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "empty input frame"))?;
    Ok((flag != 0, rest))
}

pub fn write_exit<W: Write>(w: &mut W, code: i32) -> io::Result<()> {
    write_frame(w, Kind::Exit, &code.to_be_bytes())
}

pub fn parse_exit(payload: &[u8]) -> io::Result<i32> {
    if payload.len() != 4 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid exit frame",
        ));
    }
    Ok(i32::from_be_bytes([
        payload[0], payload[1], payload[2], payload[3],
    ]))
}
