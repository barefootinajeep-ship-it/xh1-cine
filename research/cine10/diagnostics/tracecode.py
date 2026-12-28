from pathlib import Path
p=Path('../v6/source/crates/emulator-boot/examples/cine10.rs')
s=p.read_text().replace('fn main()->Result<(),String>{','''// Debugger sinks are read-only. They never drive the peripheral models.
fn ranges(text:&str)->Result<Vec<(u64,u64)>,String>{
    text.split(',').map(|range|{
        let (addr,len)=range.split_once('+').unwrap_or((range,"4"));
        let a=u64::from_str_radix(addr,16).map_err(|e|e.to_string())?;
        let l=u64::from_str_radix(len,16).map_err(|e|e.to_string())?;
        Ok((a,a.checked_add(l).ok_or("range overflow")?))
    }).collect()
}
fn main()->Result<(),String>{''')
s=s.replace('    for token in plan.split_whitespace(){','''    let mut watcher=None;
    for token in plan.split_whitespace(){''')
s=s.replace('            "checkpoint"=>{','''            token if token.starts_with("watch=")=>{
                watcher=Some(s.board.memory_write_watch_begin(ranges(&token[6..])?,100000,s.board.mappings().to_vec())?);
            }
            "endwatch"=>{
                if let Some(mut w)=watcher.take(){
                    let raw=w.records.borrow().state_json(None);
                    s.board.memory_watch_end(&mut w)?;
                    std::fs::write(format!("writes-{time}.json"),raw).map_err(|e|e.to_string())?;
                }
            }
            token if token.starts_with("bus=")=>{
                s.board.transaction_watch_end()?;
                s.board.transaction_watch_begin(ranges(&token[4..])?,300000)?;
            }
            "gic"=>{
                std::fs::write(format!("gic-{time}.json"),serde_json::to_vec(&s.board.gic_state()?).map_err(|e|e.to_string())?).map_err(|e|e.to_string())?;
            }
            token if token.starts_with("sample=")=>{
                for (a,end) in ranges(&token[7..])?{
                    if end-a>0x4000000{return Err("sample too large".into())}
                    let mut bytes=vec![0;(end-a)as usize];
                    s.board.read_physical(a,&mut bytes)?;
                    std::fs::write(format!("sample-{time}-{a:x}.bin"),bytes).map_err(|e|e.to_string())?;
                }
            }
            "checkpoint"=>{''')
p.write_text(s)
