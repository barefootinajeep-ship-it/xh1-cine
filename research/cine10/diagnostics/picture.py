from pathlib import Path
p=Path('../v6/source/crates/emulator-xpp/src/blocks.rs')
s=p.read_text().replace('''                // Preserve the sites; optical corrections remain unmodeled.''','''                // Its next consumer is a packed Y0 Y1 Cb Cr resizer. Use the
                // declared demosaic, with no optical corrections or film LUT.''')
s=s.replace('''                    for (y, row) in src.chunks(pitch).enumerate() {
                        cx.ram_write(output + (y * out_pitch) as u64, &row[..2 * width])?;
                    }''','''                    let rows = crate::development::develop(
                        &src, pitch, lines, width,
                        (usize::from(phase.0), usize::from(phase.1)), None,
                    )?;
                    for (y, row) in rows.iter().enumerate() {
                        if row.len() > out_pitch {
                            return Err("Movie development needs an even pair pitch".into());
                        }
                        cx.ram_write(output + (y * out_pitch) as u64, row)?;
                    }''')
s=s.replace('''        let Some((lines, picture)) = &self.image else {
            return;
        };''','''        let Some((lines, picture)) = &self.image else {
            if self.base == 0xfff5_5000 && cfg!(feature = "scope-60") {
                if let Err(error) = self.movie_output_422(cx) {
                    cx.fail(error);
                }
            }
            return;
        };''')
s=s.replace('''    fn write_image(&self, cx: &mut Cx<'_>) {''','''    /// Primary video port, distinct from the panel preview port. The
    /// programmed extent is zero-based. Only active lines are DMA written.
    fn movie_output_422(&self, cx: &mut Cx<'_>) -> Result<(), String> {
        use fujimod_emulator_imaging::frame::{self, Scene};
        let Some(scene) = frame::scene_of(cx) else { return Ok(()) };
        let address = u64::from(self.read_word(BUFFER));
        let pitch = self.read_word(WIDTH) as usize;
        let (height, width) = crate::development::size(self.read_word(0x18));
        if address == 0 || pitch == 0 || self.read_word(0x18) == 0 {
            return Ok(());
        }
        if width != pitch || width & 1 != 0 || width > 4096 || height > 2160 {
            return Err(format!("Unsupported video DMA {width}x{height} pitch {pitch}"));
        }
        if matches!(scene.as_ref(), Scene::Bars) {
            // The test pattern has two distinct lines and a vertical marker.
            let marker = (self.state.frames * 31 % width as u64) as usize;
            let mut row = vec![0; width * 2];
            for y in 0..height {
                if y == 0 || y == 3 * height / 4 + 1 {
                    frame::render_422_row(&scene, y, width, height, Some(marker), &mut row);
                }
                cx.ram_write(address + (y * width * 2) as u64, &row)?;
            }
        } else {
            let packed = frame::render_422(&scene, width, height).ok_or("Invalid movie source")?;
            cx.ram_write(address, &packed)?;
        }
        Ok(())
    }
    fn write_image(&self, cx: &mut Cx<'_>) {''',1)
p.write_text(s)
