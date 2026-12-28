from pathlib import Path
p=Path('../v6/source/crates/emulator-xpp/src/blocks.rs')
s=p.read_text().replace('''                if word(DEVELOP_MODE) == DEVELOP_RAW_OUTPUT''','''                // The movie preprocessing pass enables only port 2. Its
                // destination is independent of port 0 and the input area.
                // Preserve the sites; optical corrections remain unmodeled.
                if word(DEVELOP_CONTROL) & 7 == 4
                    && word(DEVELOP_MODE) == 0x0160_6000
                    && word(DEVELOP_DESTINATION) == 0
                    && word(DEVELOP_DESTINATION_STRIDE) == 0
                {
                    let (lines, width) = crate::development::size(word(DEVELOP_SIZE));
                    let input = address(DEVELOP_SOURCE);
                    let pitch = stride(DEVELOP_SOURCE_STRIDE);
                    let output = address(DEVELOP_RAW_DESTINATION);
                    let out_pitch = stride(DEVELOP_RAW_DESTINATION_STRIDE);
                    if input == 0 || output == 0 || !input.is_multiple_of(8)
                        || !output.is_multiple_of(8) || lines > 8192 || width > 8192
                        || pitch < 2 * width || pitch > 32768 || out_pitch != pitch
                    {
                        return Err("Unsupported movie mosaic transfer".into());
                    }
                    let length = pitch * (lines - 1) + width * 2;
                    if input.abs_diff(output) < length as u64 || length > 128 << 20 {
                        return Err("Overlapping or oversized movie mosaic transfer".into());
                    }
                    let src = cx.ram_bytes(input, length)?;
                    for (y, row) in src.chunks(pitch).enumerate() {
                        cx.ram_write(output + (y * out_pitch) as u64, &row[..2 * width])?;
                    }
                    return Ok(());
                }
                if word(DEVELOP_MODE) == DEVELOP_RAW_OUTPUT''',1)
p.write_text(s)
