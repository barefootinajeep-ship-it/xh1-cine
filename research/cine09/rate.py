from pathlib import Path
p=Path('../v6/source/crates')
def edit(name,ops):
 f=p/name
 s=f.read_text()
 Path(name.replace('/','_')+'.before').write_text(s)
 for a,b in ops:
  assert s.count(a)==1,a
  s=s.replace(a,b)
 f.write_text(s)
edit('emulator-xpp/Cargo.toml',[('cine-scope = []','cine-scope = []\ndci-60 = []\ndci-5994 = ["dci-60"]')])
edit('emulator-image-codecs/src/h264.rs',[('        config.validate()?;\n        validate_backend(backend)?;', '''        Self::new_with_rate(backend, config, history, false)
    }
    /// Keep the nominal integer rate for compatibility. Apply 1000/1001
    /// to software rate control when the source uses fractional cadence.
    pub fn new_with_rate(backend: Backend, config: Config, history: &[Arc<[u8]>], fractional: bool) -> Result<Self, String> {
        config.validate()?;
        validate_backend(backend)?;
        if fractional && !matches!(backend, Backend::Software) {
            return Err("fractional rate requires the software encoder".into());
        }'''),('settings.framerate = config.frames_per_second as f32;', 'settings.framerate = config.frames_per_second as f32\n                    * if fractional { 1000.0 / 1001.0 } else { 1.0 };')])
edit('emulator-xpp/src/h264.rs',[
('const FRAMES_PER_SECOND: u32 = 60;', '''const FRAMES_PER_SECOND: u32 = 60;

// Opt-in characterization of the modeled peripheral. No sensor clock,
// firmware UI, recording cadence or card metadata is changed here.
fn software_codec(config: Config, history: &[Arc<[u8]>]) -> Result<Codec, String> {
    let fractional = cfg!(feature = "dci-5994")
        && (config.width, config.height, config.frames_per_second) == (4096, 2160, 60);
    Codec::new_with_rate(h264::Backend::Software, config, history, fractional)
}'''),
('let scope = cfg!(feature = "cine-scope")','''let dci60 = cfg!(feature = "dci-60") && (source_width, source_height) == (4096, 2160);
        let scope = !dci60 && cfg!(feature = "cine-scope")'''),
('frames_per_second: if large { 24 } else { FRAMES_PER_SECOND },\n            bitrate: BITRATE,','''frames_per_second: if large && !dci60 { 24 } else { FRAMES_PER_SECOND },
            bitrate: if dci60 { 50_000_000 } else { BITRATE },'''),
('level_idc: if large { 51 } else { LEVEL_IDC },','level_idc: if dci60 { 52 } else if large { 51 } else { LEVEL_IDC },'),
('Codec::new(h264::Backend::Software, config, &self.history)?','software_codec(config, &self.history)?'),
('Codec::new(h264::Backend::Software, config, &history)?','software_codec(config, &history)?'),
('        for width in [3840usize, 4096] {','''        for width in [3840usize, 4096] {
            if cfg!(feature = "dci-60") && width == 4096 { continue; }'''),
('    #[test]\n    fn encodes_one_16x16',Path('rate_test.rs').read_text()+'\n    #[test]\n    fn encodes_one_16x16')])
