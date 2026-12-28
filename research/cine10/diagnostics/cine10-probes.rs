use fujimod_emulator_boot::application::CatalogStartup;
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_imaging::frame::ScenePicture;
use fujimod_emulator_xpp::adc::Converter;
use serde_json::{Value,json};
use sha2::{Digest,Sha256};
fn movies(tree:&Value, paths:&mut Vec<String>){
    if let Some(path)=tree["path"].as_str(){
        if path.to_ascii_lowercase().ends_with(".mov"){ paths.push(path.to_string()); }
    }
    for key in ["entries","children"]{
        if let Some(entries)=tree[key].as_array(){
            for item in entries { movies(item,paths); }
        }
    }
}
// Debugger sinks are read-only. They never drive the peripheral models.
fn ranges(text:&str)->Result<Vec<(u64,u64)>,String>{
    text.split(',').map(|range|{
        let (addr,len)=range.split_once('+').unwrap_or((range,"4"));
        let a=u64::from_str_radix(addr,16).map_err(|e|e.to_string())?;
        let l=u64::from_str_radix(len,16).map_err(|e|e.to_string())?;
        Ok((a,a.checked_add(l).ok_or("range overflow")?))
    }).collect()
}
fn main()->Result<(),String>{
    let mut args=std::env::args().skip(1);
    let firmware=std::fs::read(args.next().ok_or("expected local update")?).map_err(|e|e.to_string())?;
    if format!("{:x}",Sha256::digest(&firmware))!="98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0"{
        return Err("unrecognized update".into())
    }
    let plan=args.next().ok_or("expected panel script")?;
    let mut opened=CatalogStartup{
        configuration_id:"xh1-215".into(),lens_mounted:None,overlays:vec![],
        settings:[("language".into(),"en".into()),("setup".into(),"done".into())].into()
    }.open(firmware,ExecutionPolicy::Exact)?;
    let c=&mut opened.camera;
    let s=&mut c.session;
    s.set_scene_picture(&ScenePicture::Bars)?;
    let adc=s.node("adc")?;
    s.board.transaction_watch_begin(vec![(0xfff5c000,0xfff5d000),(0xfffcc000,0xfffcd000),(0xfffd4000,0xfffd5000),(0xfff390c0,0xfff39100)],100000)?;
    let mut time=0u64;
    let mut prev=None;
    let mut panel=false;
    let mut last_seq=None;
    let mut watcher=None;
    let mut failure=None;
    let mut variant="stock";
    'replay: for token in plan.split_whitespace(){
        match token {
            "chart" => {
                let control=s.node("imaging")?;
                let (left,top)=if variant.starts_with("tight") {(0,0)} else {(36,53)};
                s.board.with_device_inputs::<fujimod_emulator_xpp::imaging::Control,_>(
                    control, |sensor,_| sensor.set_motion_chart(left,top))?;
                println!("{}",json!({"sensor_scene":"moving chart", "left":left, "top":top, "clock_hz":60}));
            }
            "scope60" | "tight60" | "tightpad" | "scope24" => {
                // Optional application-data experiment on the local RAM copy.
                // Only fixed, pre-checked numeric mode data. The 4K path
                // sets some dimensions as MOV/MOVW immediate operands.
                // Preserve the operation, condition and destination register.
                // No control-flow changes, injected routines, buffer writes,
                // MOV track edits or changes to the local firmware update.
                if !panel || variant!="stock" {return Err("mode data must be applied once after boot".into());}
                let mut data:Vec<(u64,Vec<u8>,Vec<u8>)>=Vec::new();
                let tight=token.starts_with("tight");
                let halfs=|values:&[u16]| values.iter().flat_map(|v|v.to_le_bytes()).collect::<Vec<_>>();
                let words=|values:&[u32]| values.iter().flat_map(|v|v.to_le_bytes()).collect::<Vec<_>>();
                data.push((0x10afbac,words(&[4096]),words(&[3824])));
                data.push((0x10af694,words(&[2160]),words(&[1600])));
                if tight {
                    // A sensor window without the margins of the DCI preset.
                    // For the motor-independent chart the raw optical origin
                    // and the window origin coincide. Keep the original
                    // colour-phase arithmetic and the buffer allocations.
                    data.push((0x1bd79f0,
                        halfs(&[6144,3016,460,0,5216,3016,460,40,5216,2976,508,88,5120,2880,16,9]),
                        halfs(&[6144,1600,1152,0,3824,1600,1152,0,3824,1600,1152,0,3824,1600,239,100])));
                    data.push((0x1bd7f08,halfs(&[48;4]),halfs(&[0;4])));
                    data.push((0x326b550,halfs(&[460,5216,0,3016]),halfs(&[1152,3824,0,1600])));
                    data.push((0x326a488,halfs(&[508,88,5120,2880]),halfs(&[1152,0,3823,1599])));
                    data.push((0x1925ce4,words(&[0xe3a03010]),words(&[0xe3a03000])));
                    data.push((0x1a50bf8,words(&[0xe3a03f73]),words(&[0xe3a03d12])));
                    data.push((0x1a50c08,words(&[0xe3a03d52]),words(&[0xe3a03eef])));
                    data.push((0x1a50c10,words(&[0xe3003bc8]),words(&[0xe3003640])));
                    if token=="tight60" {
                        // Select parameterized DMA row alignment, 2^(3+1) sites.
                        data.push((0x1a50c20,words(&[0xe3a02002]),words(&[0xe3a02001])));
                        // The sensor command descriptor also selects its own
                        // alignment. Both must agree with the DMA allocator.
                        data.push((0x1a50d68,words(&[0xe3a03002]),words(&[0xe3a03001])));
                        data.push((0x3270bcb,vec![5],vec![1]));
                    }
                    // The DCI branch adds 37 source strides then 72 bytes.
                    // Supply a zero offset and the active 7648-byte row.
                    // ADD r2,r1,#0 replaces ADD r2,r1,r2. MOVW is used for
                    // the row length which has no rotated-imm8 encoding.
                    data.push((0x1861980,words(&[0xe0812002]),words(&[0xe2812000])));
                    data.push((0x1861984,words(&[0xe2822048]),words(&[0xe2822000])));
                    data.push((0x186198c,words(&[0xe3a02c1e]),words(&[0xe3012de0])));
                    data.push((0x18619a8,words(&[0xe3a02025]),words(&[0xe3a02000])));
                    data.push((0x18619ac,words(&[0xe3a01024]),words(&[0xe3a01000])));
                } else {
                data.push((0x1bd79f0,
                    halfs(&[6144,3016,460,0,5216,3016,460,40,5216,2976,508,88,5120,2880,16,9]),
                    halfs(&[6144,1616,1152,0,3824,1616,1152,16,3824,1600,1152,16,3824,1600,239,100])));
                // The two mode rectangles used by the developer are relative
                // to its 16-line optical reference. Only the image area is
                // DMA'd. The mounted SD and the update are never edited.
                data.push((0x326b550,halfs(&[460,5216,0,3016]),halfs(&[1152,3824,0,1616])));
                data.push((0x326a488,halfs(&[508,88,5120,2880]),halfs(&[1152,16,3824,1600])));
                // Numerical overrides in the 4K readout setup. Only the
                // bottom 12 immediate bits of the MOV forms change.
                data.push((0x1a50bf8,words(&[0xe3a03f73]),words(&[0xe3a03e45])));
                data.push((0x1a50c08,words(&[0xe3a03d52]),words(&[0xe3a03ef6])));
                data.push((0x1a50c10,words(&[0xe3003bc8]),words(&[0xe3003682])));
                }
                // The 12 scaler destinations retain their allocated base
                // and capacity. Use the physical row size for this profile.
                for row in 0..12 {
                    data.push((0x1bc5054+28*row,words(&[8192,8192,2160]),words(&[7648,7648,1600])));
                }
                // Preserve the input pitch and the optical crop origin.
                // Set the declared source height and active window to 1600.
                data.push((0x1861994,words(&[0xe3a02e87]),words(&[0xe3a02e64])));
                data.push((0x18dca10,words(&[0xe3a03043]),words(&[0xe3a03000])));
                data.push((0x18dca18,words(&[0xe3a03c0f]),words(&[0xe3a03eef])));
                data.push((0x18dca20,words(&[0xe30037e9]),words(&[0xe3003640])));
                if token!="scope24" {
                    // Reuse the 60/30 picture interval parameters of the
                    // 60p row. Retain the 50 Mbps and time limit selectors.
                    data.push((0x1cf3874,words(&[0x8f3b,0x8f50]),words(&[0x8f3c,0x8f51])));
                    data.push((0x18de29c,words(&[0xe3a00018]),words(&[0xe3a0003c])));
                    data.push((0x18e03a4,words(&[0xe3a03018]),words(&[0xe3a0303c])));
                    data.push((0x1cf3862,halfs(&[2400]),halfs(&[6000])));
                    data.push((0x1cf3864,words(&[51]),words(&[52])));
                    data.push((0x1cf3880,words(&[24000,24000,1000,24]),words(&[60000,60000,1000,60])));
                }
                for (address,old,new) in &data {
                    let mut actual=vec![0u8;old.len()];
                    s.board.read_physical(*address,&mut actual)?;
                    if actual!=*old || old.len()!=new.len(){
                        return Err(format!("Unexpected mode data at {address:#x}"));
                    }
                }
                for (address,_,new) in &data {s.board.write_physical(*address,new)?;}
                variant=token;
                println!("{}",json!({"mode_data":variant,"fields":data.len(),"tick":s.board.now()}));
            }
            token if token.starts_with("reads=")=>{
                watcher=Some(s.board.memory_watch_begin(ranges(&token[6..])?,100000,s.board.mappings().to_vec())?);
            }
            token if token.starts_with("watch=")=>{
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
            "dma"=>{
                let state=s.board.device_states("pl330")?;
                std::fs::write(format!("dma-{time}.json"),serde_json::to_vec(&state).map_err(|e|e.to_string())?).map_err(|e|e.to_string())?;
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
            "snapshot"=>{
                let name = format!("state-{time}.snap");
                std::fs::write(name,s.checkpoint(None)?.export()?).map_err(|e|e.to_string())?;
            }
            "checkpoint"=>{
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
            "connect"=>{
                if let Some(ctrl)=&opened.controls{ctrl.connect(s)?;}
                panel=true;
            }
            "movie"|"ok+"|"ok-"=>{
                let (ch,v)=match token {"movie"=>(1,135),"ok+"=>(3,830),_=>(3,1016)};
                s.board.with_device_inputs::<Converter,_>(adc,|a,_|a.set_input(ch,v))?;
            }
            "M"|"C"|"S"=>s.set_position("focus_mode_selector",token)?,
            "half"|"full"|"released"=>s.set_position("shutter_button",token)?,
            "save"=>{
                if let Some(f)=s.board.display_frames().first(){
                    std::fs::write(format!("frame-{time}-{}x{}.rgba",f.width,f.height),&*f.rgba).map_err(|e|e.to_string())?;
                }
            }
            _ if token.bytes().all(|ch|ch.is_ascii_digit())=>{
                time+=token.parse::<u64>().map_err(|e|e.to_string())?;
                if let Err(error)=s.board.run_until(time*c.ticks_per_second/1000,c.quantum){
                    eprintln!("board error at {}: {error}",s.board.now());
                    failure=Some(error);
                    break 'replay;
                }
                if let Some(error)=s.board.failure()?{
                    eprintln!("board stopped at {}: {error}",s.board.now());
                    failure=Some(error);
                    break 'replay;
                }
                let mut stages=[0u8;4];
                s.board.read_physical(0x1d59254,&mut stages)?;
                let mut acknowledgement=[0u8;4];
                s.board.read_physical(0x20bdd44,&mut acknowledgement)?;
                let mut flags=[0u8;4];
                s.board.read_physical(0x1f9b80c,&mut flags)?;
                let mut resize=[0u8;2];
                s.board.read_physical(0x1f505ac,&mut resize)?;
                let seq=s.board.display_frames().first().map(|f|f.sequence);
                let enc=s.board.device_states("xpp-movie-avc")?;
                let lens=s.board.device_states("xpp-lens-port")?;
                let revision=s.card_state("sd")?.revision;
                println!("{}",json!({"ms":time,"seq":seq,"last":prev,"panel":panel,
                  "pending":u32::from_le_bytes(flags),"resize_queue":resize[1],"rec_stages":stages,"ack":u32::from_le_bytes(acknowledgement),"changed":last_seq!=seq,"frames":enc[0]["frames"],"output_bytes":enc[0]["output_bytes"],
                  "lens":lens[0]["line"]["drives"],"sd":revision}));
                last_seq=seq;
            }
            _=>{
                if !panel{return Err("control before connection".into())}
                let button=match token{"m"=>"menu_ok","b"=>"disp_back","l"=>"selector_left",
                   "u"=>"selector_up","d"=>"selector_down","r"=>"selector_right",_=>return Err(format!("unknown input {token}"))};
                let name=format!("{button}_button");
                for (pos,dt) in [("pressed",145),("released",255)]{
                    s.set_position(&name,pos)?;
                    time+=dt;
                    if let Err(error)=s.board.run_until(time*c.ticks_per_second/1000,c.quantum){
                    eprintln!("board error at {}: {error}",s.board.now());
                    failure=Some(error);
                    break 'replay;
                }
                    if let Some(error)=s.board.failure()?{
                    eprintln!("board stopped at {}: {error}",s.board.now());
                    failure=Some(error);
                    break 'replay;
                }
                }
            }
        }
        prev=Some(token);
    }
    if let Some(mut w)=watcher.take(){
        let raw=w.records.borrow().state_json(None);
        s.board.memory_watch_end(&mut w)?;
        std::fs::write(format!("writes-{time}.json"),raw).map_err(|e|e.to_string())?;
    }
    let bus=s.board.transaction_watch_end()?;
    let mut counts=std::collections::BTreeMap::new();
    for tr in &bus.transactions {
        *counts.entry(format!("{:08x}",tr.address & !4095)).or_insert(0usize)+=1;
    }
    println!("{}",json!({"pages":counts,"omitted":bus.omitted}));
    std::fs::write("bus.json",serde_json::to_vec(&bus.transactions).map_err(|e|e.to_string())?).map_err(|e|e.to_string())?;

    let clock=c.ticks_per_second;
    println!("{}",json!({"tick_hz":clock,"ticks":s.board.now(),"firmware":"X-H1 2.15","stock":variant=="stock","variant":variant}));
    let tree=json!(s.card_tree("sd",None)?);
    println!("{}",json!({"tree":tree}));
    let mut paths=vec![];
    movies(&tree,&mut paths);
    for (i,path) in paths.iter().enumerate(){
        let mov=s.card_read("sd",path.trim_start_matches('/'),None,96<<20)?;
        std::fs::write(format!("{variant}-{i}.MOV"),mov).map_err(|e|e.to_string())?;
    }
    if let Some(error)=failure{return Err(error)}
    if paths.is_empty(){return Err("no MOV on virtual card".into())}
    Ok(())
}
