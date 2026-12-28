//! X-H1 2.15 English Movie Setting page. Resource data only.
//! This module never generates machine code, updates or startup files.
use super::profile::Change;
use sha2::{Digest, Sha256};

pub const KEYS: u64 = 0x00f5_18f0;
pub const TEXT: u64 = 0x00f3_ffe8;
pub const KEY_BYTES: usize = 29 * 8;
pub const TEXT_BYTES: usize = 29 * 48;
const KEY_HASH: &str = "cae95995ae50e8ff989183fa097eb08384004c5d3305b29a0c557c3a69a359df";
const TEXT_HASH: &str = "57c08d207cccabd22df749dcd2267854fbf0aae0bd2216d9e5d0ace0d98743dd";

// Temporary data in this English virtual session. Use only after checking
// the whole destination. Never assume these bytes are free on a real body.
pub const START: u32 = 0x0067_2000;
const LABELS: u32 = START + 0x100;
const ROW: u32 = START + 0x700;
const VALUES: u32 = START + 0x740;
const BINDINGS: u32 = START + 0x8c0;
const STRINGS: u32 = START + 0x900;
const CAPACITY: usize = 0xc00;
const MSG: u64 = 0x0064_47a0;
const PARENT: u32 = 0x00f7_46b8;
const PROPERTY: u32 = 0x21a; // UI_SETP_MOVIE_PIXEL_MODE
const BASE: u32 = 0x7dd;
const TITLE: u32 = 0x7e2;

// Each line has a compact status and a full-width popup label. The firmware
// uses the same language bank throughout the UI, so the runner restores the
// temporary legacy movie message references on leaving this page.
const LABEL: [(u32,u32,u32,&str); 8] = [
    (BASE, 0x635fa0,0x10154,"BASE MOVIE MODE"),
    (TITLE,0x65e9cc,0x10154,"CINE FORMAT"),
    (0x7de,0x65370c,0x10154,"FHD 59.94"),
    (0x7df,0x63f8e0,0x10154,"DCI 24P"),
    (0x7e4,0x64c840,0x10154,"2.39:1 60P"),
    (0x7e5,0x63ada8,0x10154,"FHD 59.94P  100M"),
    (0x7e6,0x65812c,0x10190,"DCI  24P  100M"),
    (0x7e3,0x658aac,0x10154,"2.39:1  60P  50M"),
];
const PRESETS: [(u32, u32, u32); 3] = [
    (18, 0x7de, 0x7e5), (13, 0x7df, 0x7e6), (14, 0x7e4, 0x7e3),
];

fn le(words: &[u32]) -> Vec<u8> {
    words.iter().flat_map(|v| v.to_le_bytes()).collect()
}

fn put(bytes: &mut [u8], addr: u32, data: &[u8]) {
    let i = (addr - START) as usize;
    bytes[i..i+data.len()].copy_from_slice(data);
}

pub fn build(keys: &[u8], labels: &[u8]) -> Result<Vec<Change>, String> {
    if keys.len()!=KEY_BYTES || labels.len()!=TEXT_BYTES
        || format!("{:x}",Sha256::digest(keys)) != KEY_HASH
        || format!("{:x}",Sha256::digest(labels)) != TEXT_HASH {
        return Err("Unexpected 2.15 movie page. No menu changes made.".into());
    }
    let mut page = vec![0u8; CAPACITY];
    // Insert after Movie Mode. The original 28 controls, their order and
    // their end markers stay intact. Each row needs its own cursor key.
    let key = 7u32;
    if keys.chunks_exact(8).any(|entry| entry[..4] == key.to_le_bytes()) {
        return Err("Movie shortcut key collision".into());
    }
    put(&mut page, START, &keys[..8]);
    put(&mut page, START+8, &le(&[key, ROW]));
    put(&mut page, START+16, &keys[8..]);
    put(&mut page, LABELS, &labels[..48]);
    put(&mut page, LABELS+4, &le(&[BASE]));
    put(&mut page, LABELS+48, &le(&[0x5cd,TITLE]));
    put(&mut page, LABELS+96, &labels[48..]);
    put(&mut page, ROW, &le(&[0x46,PROPERTY,8,0,PARENT,BINDINGS,VALUES,0x78]));
    for (i,(id,short,long)) in PRESETS.into_iter().enumerate() {
        put(&mut page, BINDINGS + 8*i as u32, &le(&[id,0]));
        put(&mut page, VALUES + 48*i as u32, &le(&[0,short,long]));
    }
    put(&mut page, BINDINGS+24, &le(&[0x7fff_fffe,0]));
    put(&mut page, VALUES+144, &[0xff;48]);
    let mut changes = Vec::new();
    for (i,(id,expected,style,text)) in LABEL.into_iter().enumerate() {
        let entry = STRINGS + 80*i as u32;
        let utf16: Vec<u8> = text.encode_utf16().flat_map(u16::to_le_bytes).collect();
        if utf16.len()+14>80 { return Err("Overlong menu label".into()); }
        put(&mut page, entry, &le(&[entry+12,0x640064,0]));
        put(&mut page, entry+12, &utf16);
        changes.push((MSG+8*id as u64,le(&[expected,style]),le(&[entry,0x10154])));
    }
    changes.push((START as u64,vec![0;CAPACITY],page));
    changes.push((PARENT as u64+20,le(&[KEYS as u32,TEXT as u32]),le(&[START,LABELS])));
    changes.sort_by_key(|c| c.0);
    Ok(changes)
}

// Only sample these once the panel has closed and the movie drive is active.
// The highlighted item alone can be stale even after Back. Require agreement
// of two independent readbacks of the active format, frame rate and bitrate.
pub const BANKS: [u64;2] = [0x01ed_2e40, 0x020b_b394];
pub const OFFSETS: [usize;4] = [0,2,0x49,0x58];
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Format { Fhd, Dci, Scope }

pub fn active(banks: [[u8;4];2]) -> Result<Format,String> {
    if banks[0]!=banks[1] { return Err(format!("Movie settings disagree: {banks:?}")); }
    match banks[0] {
        [2,5,1,0] => Ok(Format::Fhd),
        [1,1,1,1] => Ok(Format::Dci),
        [1,1,2,1] => Ok(Format::Scope),
        other => Err(format!("Unsupported active movie settings: {other:?}")),
    }
}
