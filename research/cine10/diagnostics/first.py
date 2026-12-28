import shutil,json
from pathlib import Path
root=Path('../v6/source')
x=Path('crates/emulator-xpp')
board=Path('catalog/bodies/xh1/body.json')
unit=Path('catalog/soc/xpp/blocks/block-fffd4000.json')
example=Path('crates/emulator-boot/examples')
for file in [board,unit,x/'Cargo.toml',*[x/f'src/{name}.rs' for name in ('blocks','board','imaging','development','h264','lib')],example/'cine08.rs']:
 p=Path('before')/file
 if not p.exists():
  p.parent.mkdir(parents=True,exist_ok=True)
  shutil.copy2(root/file,p)
def rewrite(file,a,b,n=1):
 f=root/file
 s=f.read_text()
 assert a in s,a
 f.write_text(s.replace(a,b,n))
rewrite(unit,'  "device": {','  "interrupts": [\n    {\n      "output": "interrupt",\n      "line": 142\n    }\n  ],\n  "device": {')
rewrite(board,'          "block_id": "h264-encoder",','''          "block_id": "block-fffd4000",
          "device": {
            "model": "register_block",
            "idle_bits": [
              { "mask": 1, "offset": 0 },
              { "mask": 65537, "offset": 136 }
            ],
            "job": {
              "start": { "mask": 1, "offset": 4 },
              "status": { "mask": 1, "offset": 144 },
              "ticks": 162000
            },
            "basis": "X-H1 movie preview scaler. The bus shows a start at +4 and a six-bit interrupt enable mask at +0x98. Status +0x90, write-one acknowledge +0x94. GIC line 142. Bit zero and a 3 ms transfer time are model assumptions, not measured hardware behavior.",
            "order": 33
          }
        },
        {
          "block_id": "h264-encoder",''')
rewrite(x/'Cargo.toml','cine-scope = []','cine-scope = []\nscope-60 = []')
rewrite(x/'src/h264.rs','        let scope = !dci60','''        // Direct window DMA only. A post-cropped UHD buffer must never
        // qualify for the reduced-readout timing and rate profile.
        let window60 = cfg!(feature = "scope-60") && (source_width, source_height) == (3824, 1600);
        let fast = dci60 || window60;
        let scope = !dci60''')
for a,b in [('large && !dci60','large && !fast'),('bitrate: if dci60','bitrate: if fast'),('level_idc: if dci60','level_idc: if fast')]:rewrite(x/'src/h264.rs',a,b)
bl=x/'src/blocks.rs'
rewrite(bl,'    fn read_word(&self, offset: u64) -> u32 {','''    fn read_word(&self, offset: u64) -> u32 {
        if self.movie_scaler() {
            match offset {
                0x94 => return 0, // write-one-to-clear, independent of raw status
                0x88 if self.state.due.is_some() => return 0,
                _ => {}
            }
        }''')
rewrite(bl,'    /// The four-byte word at a four-byte-aligned offset,','''    // The movie scaler has distinct raw status, clear and enable words.
    // Only the profile with an explicit job and this register layout uses it.
    fn movie_scaler(&self) -> bool {
        self.base == 0xfffd_4000 && self.job.is_some_and(|j| j.status == Some((0x90, 1)))
    }
    /// The four-byte word at a four-byte-aligned offset,''')
rewrite(bl,'''            if job
                .stop''','''            if self.movie_scaler() {
                match offset {
                    0x90 => return,
                    0x94 => {
                        self.state.status &= !value;
                        cx.set_irq(job.irq, self.state.status & self.read_word(0x98) != 0);
                        return;
                    }
                    0x98 => cx.set_irq(job.irq, self.state.status & value != 0),
                    _ => {}
                }
            }
            if job
                .stop''')
rewrite(bl,'''                self.state.status |= job.status.map_or(1, |(_, mask)| mask);
                cx.set_irq(job.irq, true);''','''                self.state.status |= job.status.map_or(1, |(_, mask)| mask);
                if self.movie_scaler() {
                    self.clear_start(job.start);
                    cx.set_irq(job.irq, self.state.status & self.read_word(0x98) != 0);
                } else {
                    cx.set_irq(job.irq, true);
                }''')
f=example/'cine10.rs'
shutil.copy2(root/example/'cine08.rs',root/f)
rewrite(f,'(0xfffcc000,0xfffcd000)','(0xfffcc000,0xfffcd000),(0xfffd4000,0xfffd5000),(0xfff390c0,0xfff39100)')
rewrite(f,'    let mut codec_count=0;', '''    let mut counts=std::collections::BTreeMap::new();
    for tr in &bus.transactions {
        *counts.entry(format!("{:08x}",tr.address & !4095)).or_insert(0usize)+=1;
    }
    println!("{}",json!({"pages":counts,"omitted":bus.omitted}));
    std::fs::write("bus.json",serde_json::to_vec(&bus.transactions).map_err(|e|e.to_string())?).map_err(|e|e.to_string())?;
    let mut codec_count=0;''')
rewrite(f,'''    let mut codec_count=0;
    for tr in &bus.transactions {
        if tr.address >= 0xfffcc000 {codec_count+=1;}
    }
    println!("{}",json!({"codec_page":codec_count,"encoder_page":bus.transactions.len()-codec_count,
                         "omitted":bus.omitted}));''','')
