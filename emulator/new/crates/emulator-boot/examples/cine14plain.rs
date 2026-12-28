//! Local X-H1 2.15 scope format test, application startup only.
//! Host memory supplies the application at tick 0. A blank virtual card isolates file presence.
//! The firmware controls all movie parameter initialization and recording.
use fujimod_emulator_boot::application::CatalogStartup;
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_imaging::frame::ScenePicture;
use fujimod_emulator_xpp::{adc::Converter, imaging::Control};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::fs;
use std::io::Write;

const BUILD: &str = "98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0";

fn export(name: &str, bytes: &[u8]) -> Result<(), String> {
    fs::File::create_new(name).and_then(|mut f| f.write_all(bytes)).map_err(|e| e.to_string())
}

fn movies(tree: &Value, paths: &mut Vec<String>) {
    if let Some(path) = tree["path"].as_str()
        && path.to_ascii_lowercase().ends_with(".mov")
    {
        paths.push(path.to_string());
    }
    for key in ["entries", "children"] {
        if let Some(entries) = tree[key].as_array() {
            for entry in entries {
                movies(entry, paths);
            }
        }
    }
}

fn ranges(text:&str)->Result<Vec<(u64,u64)>,String>{
    text.split(',').map(|range|{
        let (addr,len)=range.split_once('+').unwrap_or((range,"4"));
        let a=u64::from_str_radix(addr,16).map_err(|e|e.to_string())?;
        let l=u64::from_str_radix(len,16).map_err(|e|e.to_string())?;
        Ok((a,a.checked_add(l).ok_or("range overflow")?))
    }).collect()
}
fn packed(name:&str, bytes:&[u8])->Result<(),String>{
    export(&format!("{name}.zst"), &zstd::encode_all(bytes,3).map_err(|e|e.to_string())?)
}

fn main() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let path = args.next().ok_or("expected the local update file")?;
    let original = std::path::PathBuf::from(args.next().ok_or("need original SD application")?);
    let overlay=args.next().ok_or("expected stock, R4 or application delta")?;
    let plan=args.next().ok_or("expected panel plan")?;
    let period:u64=args.next().unwrap_or_else(||"0".into()).parse().map_err(|_|"sensor")?;
    let cost:u64=args.next().unwrap_or_else(||"0".into()).parse().map_err(|_|"latency")?;
    let language=args.next().unwrap_or_else(||"en".into());
    if args.next().is_some(){return Err("unexpected parameter".into());}
    let firmware = fs::read(path).map_err(|e| e.to_string())?;
    if format!("{:x}", Sha256::digest(&firmware)) != BUILD {
        return Err("expected the exact X-H1 2.15 image".into());
    }
    let mut opened = CatalogStartup {
        configuration_id: "xh1-215".into(),
        lens_mounted: None,
        overlays: vec![],
        settings: [("language".into(), language.clone().into()), ("setup".into(), "done".into())].into(),
    }.open(firmware, ExecutionPolicy::Exact)?;
    let c = &mut opened.camera;
    let s = &mut c.session;
    let mut input=fs::read(original.join("ffboot.bin")).map_err(|e|e.to_string())?;
    if format!("{:x}",Sha256::digest(&input))!="fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0"{
        return Err("Missing original application".into())
    }
    if overlay!="stock" {
        let delta=fs::read(overlay).map_err(|e|e.to_string())?;
        let changes:Vec<(usize,Vec<u8>,Vec<u8>)>=serde_json::from_slice(&delta).map_err(|e|e.to_string())?;
        let mut prior=0usize;
        for (a,initial,new) in changes {
            if initial.len()!=new.len() || a<prior || initial.is_empty() ||
              input.get(a..a+new.len())!=Some(initial.as_slice()) {
                return Err(format!("Invalid change to application at {a:#x}"))
            }
            input[a..a+new.len()].copy_from_slice(&new);
            prior=a+new.len();
        }
    }
    let image_hash=format!("{:x}",Sha256::digest(&input));
    let pins = [
        ("ffsys.bin",2048usize,"d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693"),
        ("ffboot.bin",51232768,image_hash.as_str()),
    ];
    if !s.board.epoch_is_unexecuted() || s.board.now()!=0 {
        return Err("The application must not have started.".into());
    }
    let mut saved = Vec::new();
    let mut files = Vec::new();
    for (name,len,expected) in pins {
        let data=if name=="ffboot.bin" {std::mem::take(&mut input)}
            else {fs::read(original.join(name)).map_err(|e|e.to_string())?};
        if data.len()!=len || format!("{:x}",Sha256::digest(&data))!=expected {
            return Err(format!("Refusing unverified {name}"));
        }
        files.push((name.to_owned(),data));
    }
    let tree=json!(s.card_tree("sd",None)?);
    if tree["entries"].as_array().is_none_or(|e| !e.is_empty()) {return Err("Expected a blank virtual recording card".into());}
    println!("{}",json!({"initial_media":tree,"source":"local-application-memory"}));
    for (name,len,expected) in pins {
        let data=files.iter().find(|(x,_)|x==name).ok_or("input")?.1.as_slice();
        if data.len()!=len || format!("{:x}",Sha256::digest(&data))!=expected {
            return Err(format!("Control input failed for {name}"));
        }
        println!("{}",json!({"application_input":name,"sha256":expected,"sd_source":false}));
        if name=="ffboot.bin" {
            let before = fs::read(original.join(name)).map_err(|e|e.to_string())?;
            if format!("{:x}",Sha256::digest(&before))!="fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0" || before.len()!=data.len() {
                return Err("Need exact original SD application".into());
            }
            // Compare the complete image and transfer every difference. The
            // SDK's system header, ROM and recovery components are untouched.
            let mut total=0;
            let mut pos=0;
            while pos<data.len() {
                if before[pos]==data[pos] {pos+=1; continue;}
                let start=pos;
                while pos<data.len() && before[pos]!=data[pos] {pos+=1;}
                let allowed=[(0x613b00,0x614000),(0x9005c0,0x10ed000),
                    (0x156d000,0x1d03000),(0x26581d0,0x26795fc),
                    (0x29f9550,0x2a28000),(0x30db280,0x30dc000)];
                if !allowed.iter().any(|&(a,b)| a<=start && pos<=b) {
                    return Err(format!("Change outside the authorized application regions: {start:#x}"));
                }
                saved.push((start,data[start..pos].to_vec()));
                total+=pos-start;
            }
            if total>16384{return Err("Not a local movie candidate".into());}
            // Give the simulator the whole application file from the matching
            // project input. The catalog supplies CPU state and the separate
            // 1472-byte X-H1 handoff at 0x900000. Keep that block verbatim.
            // No ROM or first-stage execution. No per-field overlays.
            for (begin,end) in [(0x40000usize,0x900000usize),(0x9005c0,data.len())] {
                let slice=&data[begin..end];
                s.board.write_physical(begin as u64,slice)?;
                let mut back=vec![0;slice.len()];
                s.board.read_physical(begin as u64,&mut back)?;
                if back!=slice {return Err("Application image readback failed".into());}
                println!("{}",json!({"from_control_input":name,"start":begin,"end":end,
                    "bytes":slice.len(),"sha256":format!("{:x}",Sha256::digest(slice)),"tick":s.board.now()}));
            }
            for (start,bytes) in &saved {
                let mut buf=vec![0;bytes.len()];
                s.board.read_physical(*start as u64,&mut buf)?;
                if buf!=*bytes {return Err("Startup readback failed".into())}
            }
            println!("{}",json!({"full_image_comparison":true,"modified_bytes":total,"runs":saved.len(),"tick":s.board.now()}));
        }
    }
    println!("{}",json!({"application_startup":true,"rom_boot":false,
        "menu_preload_tick":s.board.now(),"emulator_only":true}));
    let adc=s.node("adc")?;
    s.set_scene_picture(&ScenePicture::Bars)?;
    let sensor=s.node("imaging")?;
    let sd_time:u64=plan.split_whitespace().find_map(|t|t.strip_prefix("sdus=")).unwrap_or("0").parse().map_err(|_|"sdus")?;
    if sd_time>0 {
        let sd=s.node("sd")?;
        s.board.with_device_inputs::<fujimod_emulator_xpp::sd::Controller,_>(sd,|unit,_|unit.lab_write_us(sd_time))?;
    }
    if plan.contains("info=xpp-imaging-control"){
        s.board.with_device_inputs::<Control,_>(sensor,|unit,_|unit.lab_log_sensor_bus())?;
    }
    if period != 0 {
        return Err("This test takes timing only from the programmed scan registers".into());
    }
    s.board.with_device_inputs::<Control,_>(sensor,|unit,_|unit.lab_counter_timing())?;
    if cost>0 {
        use fujimod_emulator_xpp::h264::Encoder;
        let encoders=s.nodes.iter().filter(|(name,id)|name.starts_with("block") &&
             s.board.inspect_device::<Encoder,_>(**id,|_|Ok(())).is_ok()).collect::<Vec<_>>();
        if encoders.len()!=1{return Err(format!("expected one movie encoder: {encoders:?}"));}
        s.board.with_device_inputs::<Encoder,_>(*encoders[0].1,|unit,_|unit.lab_movie_latency(cost))?;
    }
    if plan.split_whitespace().any(|t|t=="chart"){
        s.board.with_device_inputs::<Control,_>(sensor,|unit,_|unit.set_motion_chart(0,0))?;
    }
    println!("{}",json!({"scope_period_override":period,"sensor_clock":"paired-registers", "movie_ticks_override":cost, "tick_hz":c.ticks_per_second,"plan":plan,"language":language}));
    let mut ms = 0u64;
    let clock = c.ticks_per_second;
    let quantum = c.quantum;
    if clock != 54_000_000 {
        return Err("unexpected board clock".into());
    }

    // All inputs run at fixed board times. Observations never decide when
    // to release a shutter, acknowledge an interrupt or change a register.
    macro_rules! run {
        ($delay:expr) => {{
            ms += $delay;
            s.board.run_until(ms * clock / 1000, quantum)?;
            if let Some(error) = s.board.failure()? {
                return Err(format!("stopped at {ms} ms: {error}"));
            }
        }};
    }

    macro_rules! status {
        ($stage:expr) => {{
            let mut banks=Vec::new();
            for addr in [0x1ed2e40u64,0x20bb394]{
                let mut bank=[0;0x59];
                s.board.read_physical(addr,&mut bank)?;
                banks.push([0,2,0x49,0x52,0x58].map(|n|bank[n]));
            }
            let mut stage=[0;4];
            s.board.read_physical(0x1d59254,&mut stage)?;
            let mut ui=[0;32];
            s.board.read_physical(0x10ecf40,&mut ui)?;
            let encoder=s.board.device_states("xpp-movie-avc")?;
            let enc=&encoder[0];
            let sd=s.card_state("sd")?.revision;
            let seq=s.board.display_frames().first().map(|f|f.sequence);
            println!("{}",json!({"at":$stage,"ms":ms,"banks":banks,"ui":ui,"stage":stage,"seq":seq,
                "frames":enc["frames"],"output_bytes":enc["output_bytes"],"sd":sd}));
        }};
    }
    let mut watch=None;
    let mut bus=false;
    let mut pi=0usize;
    for token in plan.split_whitespace(){
        match token {
          "chart"=>{},
          t if t.starts_with("sdus=")=>{},
          "boot"=>{
    run!(3700);

    // Acknowledge initial dialogs using the panel resistor ladder.
    for (level, delay) in [(830,230), (1016,770), (830,230), (1016,1270)] {
        s.board.with_device_inputs::<Converter, _>(adc, |a, _| a.set_input(3, level))?;
        run!(delay);
    }
    opened.controls.as_ref().ok_or("missing virtual controls")?.connect(s)?;
    s.set_position("focus_mode_selector", "M")?;

          }
          "movie"=>s.board.with_device_inputs::<Converter,_>(adc,|a,_|a.set_input(1,135))?,
          "M"|"C"|"S"=>s.set_position("focus_mode_selector",token)?,
          "half"|"full"|"released"=>s.set_position("shutter_button",token)?,
          "p"=>{
              let name=format!("{pi:02}-{ms}");
              let frames=s.board.display_frames();
              let f=frames.first().ok_or("missing LCD")?;
              if (f.width,f.height)!=(720,480){return Err("unexpected LCD".into())}
              packed(&format!("{name}.rgba"),&f.rgba)?;
              println!("{}",json!({"panel":name,"ms":ms,"rgba_sha256":format!("{:x}",Sha256::digest(&*f.rgba))}));
              pi+=1;
              status!("panel");
          }
          "q"=>status!("probe"),
          "bus"|"sensor"| "allbus"=>{
            let mut targets=vec![(0xfff390c0,0xfff391f0),(0xfff39200,0xfff393c0),(0xfffcc000,0xfffcd000)];
            if token=="sensor"{targets=vec![(0xfff39000,0xfff391f0)];}
            if token=="allbus" {targets.extend([(0xfffd4000,0xfffd5000),(0xfff98000,0xfff99000),(0xfffc3000,0xfffc4000),(0xfffc4000,0xfffc5000)]);}
            s.board.transaction_watch_begin(targets,400000)?;
            bus=true;
          }
          t if t.starts_with("bus=")=>{
            s.board.transaction_watch_begin(ranges(&t[4..])?,400000)?;
            bus=true;
          }
          "endbus"=>{
            let result=s.board.transaction_watch_end()?;
            println!("{}",json!({"ms":ms,"transactions":result.transactions.len(),"omitted":result.omitted}));
            packed(&format!("bus-{ms}.json"),&serde_json::to_vec(&result.transactions).map_err(|e|e.to_string())?)?;
            bus=false;
          }
          t if t.starts_with("read=") || t.starts_with("write=")=>{
            let (kind,spec)=t.split_once('=').unwrap();
            if watch.is_some(){return Err("watch already active".into())}
            watch=Some(if kind=="read" {s.board.memory_watch_begin(ranges(spec)?,150000,s.board.mappings().to_vec())?}
            else {s.board.memory_write_watch_begin(ranges(spec)?,150000,s.board.mappings().to_vec())?});
          }
          "end"=>{
            let mut w=watch.take().ok_or("no watch")?;
            let raw=w.records.borrow().state_json(None);
            s.board.memory_watch_end(&mut w)?;
            packed(&format!("watch-{ms}.json"),raw.as_bytes())?;
          }
          t if t.starts_with("dump=")=>{
            for (a,b) in ranges(&t[5..])?{
                if b-a>0x3200000{return Err("sample too large".into())}
                let mut data=vec![0;(b-a)as usize];
                s.board.read_physical(a,&mut data)?;
                packed(&format!("mem-{ms}-{a:x}.bin"),&data)?;
            }
          }
          t if t.starts_with("info=")=>{
            let dev=&t[5..];
            if !dev.chars().all(|v| v.is_ascii_alphanumeric()||v=='-'){return Err("name".into())}
            let state=s.board.device_states(dev)?;
            packed(&format!("info-{ms}-{dev}.json"),&serde_json::to_vec(&state).map_err(|e|e.to_string())?)?;
          }
          "tree"|"mov"=>{
            let tree=json!(s.card_tree("sd",None)?);
            println!("{}",json!({"tree":tree,"ms":ms}));
            let mut paths=Vec::new(); movies(&tree,&mut paths);
            if tree["busy"]==false{
                for path in paths {
                    let file=s.card_read("sd",path.trim_start_matches('/'),None,96<<20)?;
                    let hash=format!("{:x}",Sha256::digest(&file));
                    println!("{}",json!({"card_path":path,"sha256":hash,"bytes":file.len(),"ms":ms}));
                    if token=="mov"{packed(&format!("movie-{ms}-{}.MOV",&hash[..12]),&file)?;}
                }
            }
          }
          t if t.bytes().all(|v|v.is_ascii_digit())=>{run!(t.parse::<u64>().map_err(|_|"ms")?);},
          _=>{
             for k in token.chars(){
                let button=match k {'m'=>"menu_ok",'b'=>"disp_back",'u'=>"selector_up",'d'=>"selector_down",
                  'l'=>"selector_left",'r'=>"selector_right",_=>return Err(format!("unknown button {k}"))};
                let name=format!("{button}_button");
                s.set_position(&name,"pressed")?; run!(145);
                s.set_position(&name,"released")?; run!(255);
             }
          }
        }
    }
    if watch.is_some() || bus {return Err("unfinished watch".into())}
    let tree=json!(s.card_tree("sd",None)?);
    let report=tree.to_string().to_ascii_uppercase();
    if report.contains("FFBOOT.BIN") || report.contains("FFSYS.BIN") {return Err("Unexpected startup files".into());}
    println!("{}",json!({"blank_control":true,"no_startup_pair":true}));
    status!("done");
    println!("{}",json!({"inputs_read_only":true,"ms":ms}));
    Ok(())
}
