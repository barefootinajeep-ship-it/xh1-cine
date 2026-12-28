//! Movie AVC port. Register semantics are inferred from X-H1 2.15 transfers
//! and the controller's interrupt and buffer management. The emulated codec
//! supplies Annex B bytes only. The guest owns file creation, framing,
//! timing tables and filesystem updates.
use super::*;

const SRC: u64 = 0x400;
const OUT: u64 = 0x490;
const CAP: u64 = 0x494;
const SELECT: u64 = 0x4a4;
const CURSOR: u64 = 0x4ac;
const COMMAND: u64 = 0xc00;
const BUSY: u64 = 0xc20;
const MASK: u64 = 0xc24;
const IRQ: u64 = 0xc28;
const RAW: u64 = 0xc2c;
const ACK: u64 = 0xc30;
const SIZE_LOW: u64 = 0xd88;
const SIZE_HIGH: u64 = 0xd8c;
const WIDTH: u64 = 0xe00;
const HEIGHT: u64 = 0xe04;
const RATE: u64 = 0xe14;
const DONE: u32 = 1 << 12;

pub(super) fn register(offset: u64) -> bool {
    matches!(offset,
        0x400..=0x4fc | 0xa40..=0xa8c | 0xb90 | 0xbd0..=0xbe0 |
        0xc00 | 0xc20..=0xc30 | 0xc40..=0xc88 | 0xcc4 |
        0xd88 | 0xd8c | 0xde8 | 0xe00..=0xea0 | 0xf14..=0xf1c | 0xfc0)
}

impl Encoder {
    fn movie_irq(&mut self, cx: &mut Cx<'_>) {
        let active = self.word(RAW) & self.word(MASK);
        self.set(IRQ, active);
        self.set_line(cx, active != 0);
    }

    pub(super) fn write_movie(&mut self, cx: &mut Cx<'_>, offset: u64, value: u32)
        -> Result<(), String>
    {
        match offset {
            COMMAND => match value {
                0x800 => self.reset(cx),
                0x400 => {} // load parameter table, no data path
                0x8000 => self.begin_movie(cx)?,
                0 => {}
                other => return Err(format!("Unmodeled movie AVC command {other:#x}")),
            },
            MASK => {
                self.set(MASK, value);
                self.movie_irq(cx);
            }
            ACK => {
                self.set(RAW, self.word(RAW) & !value);
                self.movie_irq(cx);
            }
            BUSY | IRQ | RAW | SIZE_LOW | SIZE_HIGH | CURSOR =>
                return Err(format!("Movie AVC write to read-only register +{offset:#x}")),
            _ => self.set(offset,value),
        }
        Ok(())
    }

    fn begin_movie(&mut self, cx: &mut Cx<'_>) -> Result<(), String> {
        if self.pending.is_some() || self.word(RAW) & DONE != 0 {
            return Err("Movie AVC started before previous completion was acknowledged".into());
        }
        let width = (self.word(WIDTH) & 0x1fff) as usize;
        let height = (self.word(HEIGHT) & 0x1fff) as usize;
        let fps = self.word(RATE);
        let src = u64::from(self.word(SRC));
        let bank = (self.word(SELECT) >> 5) & 1;
        let channel = u64::from(bank) * 8;
        let base = u64::from(self.word(OUT + channel));
        let cap = u64::from(self.word(CAP + channel));
        let offset = u64::from(self.word(CURSOR));
        let output = base + offset;
        let end = base + cap;
        let config = Config {
            width, height, frames_per_second: fps, gop: GOP, max_qp: MAX_QP,
            level_idc: (self.word(0xe34) & 255) as u8,
            bitrate: if width >= 3840 { 100_000_000 } else { BITRATE },
        };
        config.validate()?;
        if self.config.is_some_and(|old| old != config) {
            return Err("Movie AVC raster changed between starts without reset".into());
        }
        let length = width * height * 2;
        if src == 0 || src & 7 != 0 || base == 0 || base & 7 != 0 || cap == 0
            || cap > 128 << 20 || offset >= cap || end > 1 << 32
            || (src < end && base < src + length as u64) {
            return Err(format!("Invalid movie AVC DMA input {src:#x}, output {base:#x}+{offset:#x}/{cap:#x}"));
        }
        let packed = cx.ram_bytes(src,length)?;
        let planar = h264::planar_420(width, height, &packed)?;
        let (payload, parameters) = self.encode(cx, config, &planar, Some(output), end)?;
        let deadline = cx.now().checked_add(self.ticks).ok_or("Movie deadline overflow")?;
        self.pending = Some(Pending {
            deadline, output: Some(output),
            payload: payload.into(), parameters: parameters.into(),
        });
        self.config = Some(config);
        self.record_history(planar);
        self.set(BUSY, 1);
        Ok(())
    }

    pub(super) fn finish_movie(&mut self, cx: &mut Cx<'_>) {
        let bytes = self.last_frame.len() as u32;
        let bits = bytes * 8;
        self.set(BUSY, 0);
        self.set(SIZE_LOW, bits & 0xffff);
        self.set(SIZE_HIGH, bits >> 16);
        self.set(CURSOR, self.word(CURSOR) + bytes);
        self.set(RAW, self.word(RAW) | DONE);
        self.movie_irq(cx);
    }
}
