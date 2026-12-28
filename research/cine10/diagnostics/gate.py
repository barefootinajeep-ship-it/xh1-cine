from pathlib import Path
import shutil
root=Path('../v6/source/crates')
p=root/'emulator-xpp/src/resets.rs'
shutil.copy2(p,'before/crates/emulator-xpp/src/resets.rs')
s=p.read_text().replace('const WORDS: [u64; 26]', '''// X-H1 movie mode performs a bit 9 clear/set pair at +0x2c0.
// Retain the gate word; connected effects have not been established.
const WORDS: [u64; 27]''').replace('0x228, 0x2c4,','0x228, 0x2c0, 0x2c4,')
p.write_text(s)
p=root/'emulator-boot/examples/cine10.rs'
s=p.read_text().replace('s.board.run_until(time*c.ticks_per_second/1000,c.quantum)?;', '''if let Err(error)=s.board.run_until(time*c.ticks_per_second/1000,c.quantum){
                    eprintln!("board error at {}: {error}",s.board.now());
                    failure=Some(error);
                    break 'replay;
                }''')
p.write_text(s)
