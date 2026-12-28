from pathlib import Path
root=Path('../v6/source/crates/emulator-xpp/src')
def change(file,a,b):
 p=root/file
 s=p.read_text()
 assert a in s,a
 p.write_text(s.replace(a,b,1))
change("imaging.rs","impl Control {",'''/// Opt-in experimental centered window, in sites of a declared 4096x2160
/// active area. The timing law scales the existing model by active samples,
/// without row blanking or sensor overhead. No physical sensor limit is implied.
pub(crate) fn scope_origin(width: u64, lines: u64) -> Option<(u64, u64)> {
    (cfg!(feature = "scope-60") && (width, lines) == (3824, 1600))
        .then_some(((4096 - 3824) / 2, (2160 - 1600) / 2))
}

impl Control {
    fn scope_window(&self, r: Readout) -> bool {
        let bytes = u64::from(self.word(r.offset + READOUT_STRIDE));
        bytes.is_multiple_of(2) && scope_origin(bytes / 2, self.readout_lines(r)).is_some()
    }
    fn schedule(&self, r: Readout) -> (Option<u64>, u64) {
        if self.scope_window(r) {
            // Application clock 54 MHz. Keep the original transfer time
            // per native raster site, rounding the result up to a whole tick.
            let transfer = (u128::from(r.ticks) * 3824 * 1600).div_ceil(6160 * 4072);
            (Some(54_000_000 / 60), transfer as u64)
        } else {
            (r.frame_period, r.ticks)
        }
    }
''')
change("imaging.rs","        let width = stride / 2;","""        let width = stride / 2;
        let (left, top) = scope_origin(width, lines).unwrap_or((0, 0));
        let full_width = width + 2 * left;
        let full_height = lines + 2 * top;
        let tile_phase = ((tile_phase.0 + top) % 6, (tile_phase.1 + left) % 6);""")
change("imaging.rs",'''                width as usize,
                lines as usize,
                |y, row| {
                    let y = y as u64;''','''                full_width as usize,
                full_height as usize,
                |y, row| {
                    let y = y as u64;
                    if !(top..top + lines).contains(&y) {
                        return Ok(());
                    }
                    let y = y - top;
                    let row = &row[3 * left as usize..3 * (left + width) as usize];''')
change("imaging.rs",'''            width,
            height: lines,
            frame: 0,''','''            width: full_width,
            height: full_height,
            frame: 0,''')
change("imaging.rs",'''                Some((w, h, image)) => bilinear(image, *w, *h, x, y, width, lines),
                None => fujimod_virtual_scene::rgb(scene, x, y),''','''                Some((w, h, image)) if (*w, *h) == (full_width, full_height) => {
                    let index = (3 * ((y + top) * full_width + x + left)) as usize;
                    [image[index], image[index + 1], image[index + 2]]
                }
                Some((w, h, image)) =>
                    bilinear(image, *w, *h, x + left, y + top, full_width, full_height),
                None => fujimod_virtual_scene::rgb(scene, x + left, y + top),''')
change("imaging.rs","                let begin = match r.frame_period {","                let (frame_period, ticks) = self.schedule(r);\n                let begin = match frame_period {")
change("imaging.rs","at.checked_add(r.ticks)","at.checked_add(ticks)")
change("imaging.rs","""            if let Some(tile_phase) = self.sensor_frame {
                self.write_frame(cx, r, tile_phase);
            }""","""            if let Some(tile_phase) = self.sensor_frame {
                self.write_frame(cx, r, tile_phase);
            } else if self.scope_window(r) {
                // An otherwise timing-only device uses a declared origin
                // for this experimental geometry only.
                self.write_frame(cx, r, (0, 0));
            }""")
change("blocks.rs","""                    let phase = (usize::from(phase.0), usize::from(phase.1));""","""                    // Media imports have their own origin. Offset the mosaic
                    // only for a frame received from the sensor port.
                    let sensor = self.readout_port.as_ref().is_none_or(|port| {
                        port.lock().unwrap().contains(source, source_stride as u64)
                    });
                    let (left, top) = if sensor && source_stride == width * 2 {
                        crate::imaging::scope_origin(width as u64, lines as u64).unwrap_or_default()
                    } else {
                        (0, 0)
                    };
                    let phase = (
                        (usize::from(phase.0) + top as usize) % 6,
                        (usize::from(phase.1) + left as usize) % 6,
                    );""")
