from pathlib import Path
f=Path('../v6/source/crates/emulator-boot/examples/cine10.rs')
s=f.read_text()
s=s.replace('            "connect"=>{','''            "checkpoint"=>{
                std::fs::write("prepared.snap",s.checkpoint(None)?.export()?).map_err(|e|e.to_string())?;
            }
            token if token.starts_with("restore=")=>{
                let bytes=std::fs::read(&token[8..]).map_err(|e|e.to_string())?;
                let snapshot=s.import_snapshot(&bytes)?;
                s.restore_across_boots(&snapshot)?;
                time=s.board.now()*1000/c.ticks_per_second;
                panel=true;
            }
            "ram"=>{
                let mut ram=vec![0;0x3000000];
                s.board.read_physical(0,&mut ram)?;
                std::fs::write(format!("{time}.ram"),ram).map_err(|e|e.to_string())?;
            }
            "connect"=>{''')
s=s.replace('                let seq=s.board.display_frames()', '''                let mut flags=[0u8;4];
                s.board.read_physical(0x1f9b80c,&mut flags)?;
                let mut resize=[0u8;2];
                s.board.read_physical(0x1f505ac,&mut resize)?;
                let seq=s.board.display_frames()''')
s=s.replace('"changed":last_seq','"pending":u32::from_le_bytes(flags),"resize_queue":resize[1],"changed":last_seq')
s=s.replace('    let bus=s.board.transaction_watch_end()?;', '    let bus=s.board.transaction_watch_end()?;')
assert '"checkpoint"=>' in s
f.write_text(s)
