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
                0x2000 => {
                    // Drain. This encoder has no B frames or delayed output.
                    if self.pending.is_some() {
                        return Err("Movie AVC drained during an active picture".into());
                    }
                    self.set(RAW, self.word(RAW) | (1 << 15));
                    self.movie_irq(cx);
                }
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
        let fps = self.word(0xe0c)
            .checked_add(u32::from(self.word(0xe78) == 1001))
            .ok_or("Movie AVC frame rate overflow")?;
        let src = u64::from(self.word(SRC));
        let bank = (self.word(SELECT) >> 5) & 1;
        let channel = u64::from(bank) * 8;
        let base = u64::from(self.word(OUT + channel));
        let cap = u64::from(self.word(CAP + channel));
        let offset = u64::from(self.word(CURSOR));
        let output = base + offset;
        let end = base + cap;
        let config = Config {
            width, height, frames_per_second: fps, gop: self.word(RATE) as usize, max_qp: MAX_QP,
            level_idc: (self.word(0xe34) & 255) as u8,
            // The 50 and 100 Mbps menu options program paired 16-bit
            // rate words 0xc200 and 0x18400. Model nominal video targets.
            bitrate: match (self.word(0xa84) << 16) | self.word(0xa80) {
                0xc200 => 50_000_000,
                0x18400 => 100_000_000,
                other => return Err(format!("Unknown movie AVC rate {other:#x}")),
            },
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
        let (payload, parameters) = match self.encode(cx, config, &planar, Some(output), end) {
            Ok(frame) => frame,
            Err(error) => {
                // An encoder may have accepted a picture before a span
                // check fails. Do not preserve that uncommitted reference.
                self.codec = None;
                return Err(error);
            }
        };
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

#[cfg(test)]
mod tests {
    use super::*;
    use fujimod_emulator_devices::test_host::{TestHost, advance, read, write};

    const BANK0: usize = 0x20000;
    const BANK1: usize = 0x30000;
    const LINE: u32 = 137;

    fn configured(host: &mut TestHost) -> Encoder {
        let mut enc = Encoder::new(MOVIE_BASE, LINE, 250).unwrap();
        host.ram[0x1000..0x1200].copy_from_slice(&[64, 200, 80, 144].repeat(128));
        for (offset, value) in [
            (COMMAND, 0x800), (WIDTH, 16), (HEIGHT, 16), (0xe0c, 60),
            (RATE, 60), (0xe78, 1000), (0xe34, 52), (0xa80, 0xc200),
            (SRC, 0x1000), (OUT, BANK0 as u32), (CAP, 0x10000),
            (OUT + 8, BANK1 as u32), (CAP + 8, 0x10000), (COMMAND, 0x400),
        ] {
            write(&mut enc, host, MOVIE_BASE + offset, value);
        }
        enc
    }

    #[test]
    fn output_is_timed_masked_acknowledged_and_drained() {
        let mut host = TestHost::new();
        let mut enc = configured(&mut host);
        let irq = |h: &TestHost| h.levels.get(&(0, LINE)).copied().unwrap_or(false);
        write(&mut enc, &mut host, MOVIE_BASE + COMMAND, 0x8000);
        assert_eq!(read(&mut enc, &mut host, MOVIE_BASE + BUSY), 1);
        assert!(enc.begin_movie(&mut host.cx()).is_err());
        let pending = enc.checkpoint().unwrap();
        advance(&mut enc, &mut host, 249);
        assert!(host.ram[BANK0..BANK1].iter().all(|&b| b==0));
        assert_eq!(enc.word(RAW), 0);
        enc.restore_checkpoint(&pending).unwrap();
        advance(&mut enc, &mut host, 250);
        let size = (enc.word(SIZE_LOW) | (enc.word(SIZE_HIGH)<<16)) as usize / 8;
        assert!(size > 4);
        assert_eq!(enc.word(BUSY), 0);
        assert_eq!(enc.word(CURSOR), size as u32);
        assert_eq!(&host.ram[BANK0..BANK0 + size], enc.last_frame.as_ref());
        assert_eq!(enc.word(RAW), DONE);
        assert!(!irq(&host));
        assert!(enc.begin_movie(&mut host.cx()).is_err());
        write(&mut enc, &mut host, MOVIE_BASE + MASK, DONE | 0x8000);
        assert!(irq(&host));
        write(&mut enc, &mut host, MOVIE_BASE + ACK, 0x8000);
        assert!(irq(&host));
        write(&mut enc, &mut host, MOVIE_BASE + ACK, DONE);
        assert!(!irq(&host));
        write(&mut enc, &mut host, MOVIE_BASE + COMMAND, 0x2000);
        assert_eq!(enc.word(IRQ), 0x8000);
        assert_eq!(enc.frames, 1);
        write(&mut enc, &mut host, MOVIE_BASE + ACK, 0x8000);
        assert!(!irq(&host));
    }

    #[test]
    fn selected_dma_bank_is_bounded_and_reset_cancels_work() {
        let mut host = TestHost::new();
        let mut enc = configured(&mut host);
        enc.set(SELECT, 1 << 5);
        enc.set(CAP + 8, 1);
        assert!(enc.begin_movie(&mut host.cx()).is_err());
        assert!(enc.pending.is_none());
        enc.set(CAP + 8, 0x10000);
        enc.begin_movie(&mut host.cx()).unwrap();
        assert_eq!(enc.pending.as_ref().unwrap().output, Some(BANK1 as u64));
        assert!(enc.write_movie(&mut host.cx(),COMMAND,0x2000).is_err());
        write(&mut enc, &mut host, MOVIE_BASE + COMMAND, 0x800);
        advance(&mut enc, &mut host, 251);
        assert!(host.ram[BANK0..BANK1+0x10000].iter().all(|&v| v==0));
        assert_eq!((enc.frames,enc.word(BUSY),enc.word(RAW)),(0,0,0));
        assert!(enc.next_deadline(251).is_none());
    }

    #[test]
    fn unknown_rates_unaligned_and_aliasing_buffers_are_rejected() {
        for (offset, value) in [
            (0xa80, 17), (0xe0c, 61), (SRC, 0), (SRC, 0x1001),
            (OUT, 0x1000), (OUT, 0x1002), (CAP, 0), (CAP, 0xffff_ffff),
        ] {
            let mut host = TestHost::new();
            let mut enc = configured(&mut host);
            enc.set(offset, value);
            assert!(enc.begin_movie(&mut host.cx()).is_err(), "{offset:x} {value:x}");
            assert!(enc.pending.is_none());
            assert_eq!(enc.word(BUSY), 0);
        }
    }
}
