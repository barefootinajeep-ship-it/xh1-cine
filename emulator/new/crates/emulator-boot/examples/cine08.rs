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
    s.board.transaction_watch_begin(vec![(0xfff5c000,0xfff5d000),(0xfffcc000,0xfffcd000)],100000)?;
    let mut time=0u64;
    let mut prev=None;
    let mut panel=false;
    let mut last_seq=None;
    for token in plan.split_whitespace(){
        match token {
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
                s.board.run_until(time*c.ticks_per_second/1000,c.quantum)?;
                if let Some(e)=s.board.failure()?{return Err(e)}
                let seq=s.board.display_frames().first().map(|f|f.sequence);
                let enc=s.board.device_states("xpp-h264-encoder")?;
                let lens=s.board.device_states("xpp-lens-port")?;
                let revision=s.card_state("sd")?.revision;
                println!("{}",json!({"ms":time,"seq":seq,"last":prev,"panel":panel,
                  "changed":last_seq!=seq,"frames":enc[0]["frames"],"output_bytes":enc[0]["output_bytes"],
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
                    s.board.run_until(time*c.ticks_per_second/1000,c.quantum)?;
                    if let Some(e)=s.board.failure()?{return Err(e)}
                }
            }
        }
        prev=Some(token);
    }
    let bus=s.board.transaction_watch_end()?;
    let mut codec_count=0;
    for tr in &bus.transactions {
        if tr.address >= 0xfffcc000 {codec_count+=1;}
    }
    println!("{}",json!({"codec_page":codec_count,"encoder_page":bus.transactions.len()-codec_count,
                         "omitted":bus.omitted}));
    let tree=json!(s.card_tree("sd",None)?);
    println!("{}",json!({"tree":tree}));
    let mut paths=vec![];
    movies(&tree,&mut paths);
    for (i,path) in paths.iter().enumerate(){
        let mov=s.card_read("sd",path.trim_start_matches('/'),None,96<<20)?;
        std::fs::write(format!("stock-{i}.MOV"),mov).map_err(|e|e.to_string())?;
    }
    if paths.is_empty(){return Err("no MOV on virtual card".into())}
    Ok(())
}
