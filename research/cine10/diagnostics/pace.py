from pathlib import Path
root=Path('../v6/source/crates/emulator-xpp/src')
p=root/'blocks.rs'
s=p.read_text()
s=s.replace('    writable: bool,\n}', '    writable: bool,\n    audio_hz: Option<u64>,\n}',1)
s=s.replace('''            writable,
        })
    }
}''','''            writable,
            audio_hz: None,
        })
    }
    /// The sample port transfers one 32-bit slot per channel at 48 kHz.
    /// The frame contains packed samples in memory, but bytes are accounted
    /// at the FIFO by the DMA engine, before its address adjustments.
    pub(crate) fn stereo_48k(mut self, clock: u64) -> Self {
        self.audio_hz = Some(clock);
        self
    }
}''',1)
s=s.replace('''    fn writable(&self) -> bool {
        self.writable''','''    fn transfer_ticks(&self, bytes: u64) -> Option<u64> {
        self.audio_hz.map(|hz| {
            (u128::from(bytes) * u128::from(hz))
                .div_ceil(48_000 * 2 * 4)
                .min(u128::from(u64::MAX)) as u64
        })
    }
    fn writable(&self) -> bool {
        self.writable''',1)
p.write_text(s)
p=root/'board.rs'
s=p.read_text()
s=s.replace('''                    sources.push(Arc::new(blocks::SourceWindow::new_writable(
                        AUDIO_SOURCE.0,
                        AUDIO_SOURCE.1,
                        words.clone(),
                    )?));''','''                    let fifo = blocks::SourceWindow::new_writable(
                        AUDIO_SOURCE.0,
                        AUDIO_SOURCE.1,
                        words.clone(),
                    )?;
                    sources.push(Arc::new(if cfg!(feature = "scope-60") {
                        fifo.stereo_48k(54_000_000)
                    } else {
                        fifo
                    }));''',1)
p.write_text(s)
p=root/'scope_motion.rs'
p.write_text(p.read_text()+'''
#[test]
fn audio_dma_waits_for_the_sample_clock() {
    use fujimod_emulator_ip_arm::pl330::Source;
    let fifo = crate::blocks::SourceWindow::new_writable(0xfff1_b000, 256, Default::default()).unwrap();
    assert_eq!(fifo.transfer_ticks(1920), None);
    let fifo = fifo.stereo_48k(54_000_000);
    assert_eq!(fifo.transfer_ticks(0), Some(0));
    assert_eq!(fifo.transfer_ticks(8), Some(1125));
    assert_eq!(fifo.transfer_ticks(1920), Some(270_000));
    assert_eq!(fifo.transfer_ticks(384_000), Some(54_000_000));
}
''')
p=root/'../../emulator-boot/examples/cine10.rs'
s=p.read_text().replace('            "gic"=>{','''            "dma"=>{
                let state=s.board.device_states("pl330")?;
                std::fs::write(format!("dma-{time}.json"),serde_json::to_vec(&state).map_err(|e|e.to_string())?).map_err(|e|e.to_string())?;
            }
            "gic"=>{''')
p.write_text(s)
