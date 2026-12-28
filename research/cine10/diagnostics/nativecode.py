from pathlib import Path
source=Path('../v6/source')
root=source/'crates/emulator-xpp/src'
p=source/'catalog/bodies/xh1/body.json'
s=p.read_text().replace('''            "idle_bits": [],
            "basis": "X-H1 2.15 movie codec. Observe the control, DMA and status words on the movie library interface independently of the H.264 input engine.",''','''            "idle_bits": [],
            "job": {
              "start": { "offset": 3072, "mask": 32768 },
              "status": { "offset": 3112, "mask": 4096 },
              "ticks": 800000
            },
            "basis": "X-H1 2.15 movie codec. Start +0xc00, masked completion +0xc28, ack +0xc30, GIC 137. The programmed input and output windows are distinct from the separate 0xfff5c000 H.264 unit. Virtual latency is an assumption.",''')
p.write_text(s)
p=root/'board.rs'
s=p.read_text()
mark='''            Model::RegisterBlock {
                base,
                size,
                idle,
                frames,
                job,
                work,'''
assert mark in s
s=s.replace(mark,'''            Model::RegisterBlock {
                base: h264::MOVIE_BASE,
                size,
                job: Some(job),
                ..
            } => {
                if size != h264::WINDOW || job.start != (0xc00, 0x8000)
                    || job.status != Some((0xc28, 0x1000)) || job.stop.is_some()
                {
                    return Err("Invalid XPP movie encoder register layout".into());
                }
                devices.register(h264::MOVIE_BASE, size, Box::new(
                    h264::Encoder::new(h264::MOVIE_BASE, job.irq, job.ticks)?
                ))?
            }
'''+mark,1)
p.write_text(s)
p=root/'h264.rs'
s=p.read_text().replace('pub const WINDOW: u64 = 0x1000;', '''pub const WINDOW: u64 = 0x1000;
pub const MOVIE_BASE: u64 = 0xfffc_c000;
#[path = "native_movie.rs"]
mod native_movie;''')
s=s.replace('!Self::valid(offset)','!self.accepts(offset)')
s=s.replace('''    fn valid(offset: u64) -> bool {''','''    fn accepts(&self, offset: u64) -> bool {
        if self.base == MOVIE_BASE {
            native_movie::register(offset)
        } else {
            Self::valid(offset)
        }
    }
    fn valid(offset: u64) -> bool {''')
s=s.replace('''        "xpp-h264-encoder"
    }
    fn read''','''        if self.base == MOVIE_BASE { "xpp-movie-avc" } else { "xpp-h264-encoder" }
    }
    fn read''')
s=s.replace('''        u64::from(match offset {
            RESET =>''','''        if self.base == MOVIE_BASE {
            return u64::from(self.word(offset));
        }
        u64::from(match offset {
            RESET =>''')
s=s.replace('''        match offset {
            RESET => {''','''        if self.base == MOVIE_BASE {
            if let Err(error) = self.write_movie(cx, offset, value) {
                cx.fail(error);
            }
            return;
        }
        match offset {
            RESET => {''',1)
s=s.replace('''        if let Some(control) = self.words.get_mut(&CONTROL) {''','''        if self.base == MOVIE_BASE {
            self.finish_movie(cx);
            return;
        }
        if let Some(control) = self.words.get_mut(&CONTROL) {''')
s=s.replace('''                || pending.output.is_some_and(|output| output & 7 != 0)''','''                || (self.base != MOVIE_BASE && pending.output.is_some_and(|output| output & 7 != 0))''')
p.write_text(s)
p=source/'crates/emulator-boot/examples/cine10.rs'
s=p.read_text().replace('''                let enc=s.board.device_states("xpp-h264-encoder")?;''','''                let enc=s.board.device_states("xpp-movie-avc")?;''')
p.write_text(s)
