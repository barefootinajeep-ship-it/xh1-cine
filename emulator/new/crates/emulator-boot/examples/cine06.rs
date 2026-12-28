use fujimod_emulator_boot::application::CatalogStartup;
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_session::SceneFocus;
use fujimod_emulator_imaging::frame::ScenePicture;
use fujimod_emulator_xpp::adc::Converter;
use serde_json::json;
use sha2::{Digest,Sha256};
fn main()->Result<(),String>{
 let mut args=std::env::args().skip(1);
 let update=std::fs::read(args.next().ok_or("expected DAT")?).map_err(|e|e.to_string())?;
 if format!("{:x}",Sha256::digest(&update))!="98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0"{return Err("unexpected firmware".into())}
 let mode=args.next().unwrap_or("C".into());
 let movie=args.next().as_deref()!=Some("still");
 let mut opened=CatalogStartup{configuration_id:"xh1-215".into(),lens_mounted:None,overlays:vec![],settings:[("language".into(),"en".into()),("setup".into(),"done".into())].into()}.open(update,ExecutionPolicy::Exact)?;
 let c=&mut opened.camera;
 let s=&mut c.session;
 let image=args.next().map(|p|ScenePicture::Bmp(p.into())).unwrap_or(ScenePicture::Bars); s.set_scene_picture(&image)?;
 s.set_scene_focus(Some(SceneFocus::parse("72%")?));
 println!("{}",json!({"firmware":opened.firmware_id,"mode":mode,"movie":movie,"sd":s.card_state("sd")?}));
 let id=s.node("adc")?;
 for ms in [3700u64,3930,4700,4930,6200,7100,10000,12000,12500,13000,13400,13600,13900,15000,16000,17000,18000,18200,18500,20000,22000]{
 s.pump_contacts()?;
 s.board.run_until(ms*c.ticks_per_second/1000,c.quantum)?;
 if let Some(e)=s.board.failure()?{return Err(e)}
 match ms{
 3700|3930|4700|4930|7100 if ms!=7100||movie=>{
 let (ch,v)=match ms{7100=>(1,135),3700|4700=>(3,830),_=>(3,1016)};
 s.board.with_device_inputs::<Converter,_>(id,|a,_|a.set_input(ch,v))?;
 }
 6200=>{if let Some(ctrl)=&opened.controls{ctrl.connect(s)?;} s.set_position("focus_mode_selector",&mode)?;}
 12000=>s.contact_input("af_on_button",None,false)?,
 13000=>s.contact_input("af_on_button",None,true)?,
 13400|18000=>s.contact_input("shutter_button",Some("half"),false)?,
 13600|18200=>s.contact_input("shutter_button",Some("full"),false)?,
 13900|18500=>s.contact_input("shutter_button",None,true)?,
 15000=>s.set_scene_focus(Some(SceneFocus::parse("28%")?)),
 _=>{}
 }
 let b=&s.board;
 let lens=b.device_states("xpp-lens-port")?;
 let face=b.device_states("xpp-face-detection")?;
 let enc=b.device_states("xpp-h264-encoder")?;
 println!("{}",json!({"ms":ms,"positions":serde_json::to_value(s.control_state()?).unwrap()["positions"]["focus_mode_selector"],"lens":lens.as_array().ok_or("invalid lens state")?.iter().map(|x|json!([x["line"]["drives"],x["line"]["focus"]])).collect::<Vec<_>>(),"face":face,"encoder":enc,"sd":s.card_state("sd")?.revision}));
 }
 println!("{}",json!({"tree":s.card_tree("sd",None)?}));
 Ok(())
}
