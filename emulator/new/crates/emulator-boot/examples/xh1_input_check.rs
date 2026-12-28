//! X-H1 2.15 post-handoff display comparison with and without two held controls.
//! Starts the application only, never reads a device, never records or updates.
use fujimod_emulator_boot::application::CatalogStartup;
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_devices::{capability::GpioInputs, parts::pins::Pin};
use fujimod_emulator_imaging::frame::ScenePicture;
use serde_json::json;
use sha2::{Sha256,Digest};
use std::path::{Path,PathBuf};

fn verified(path:&Path, size:usize, hash:&str) -> Result<Vec<u8>, String> {
    if !path.is_file() || path.is_symlink() {return Err(format!("Invalid {}",path.display()));}
    let data=std::fs::read(path).map_err(|e|e.to_string())?;
    if data.len()!=size || format!("{:x}",Sha256::digest(&data))!=hash {
        return Err(format!("Unexpected {}",path.display()));
    }
    Ok(data)
}

fn main() -> Result<(), String> {
    let mut args=std::env::args().skip(1);
    let dat=PathBuf::from(args.next().ok_or("2.15 DAT")?);
    let root=PathBuf::from(args.next().ok_or("workspace")?);
    let version=args.next().ok_or("choose base or r4")?;
    let hold_ms:u64=args.next().ok_or("hold duration in ms")?.parse().map_err(|_|"duration")?;
    if !matches!(hold_ms,0|500|2000|5000) || args.next().is_some() {return Err("test scenario".into());}
    let (card,hash)=match version.as_str() {
        "base" => (root.join("work/fw-base"),"fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0"),
        "r4" => (root.join("outputs/XH1-Cine12-R4/SD-card"),"f4657265137e0c1ae8e0a1123870655411ec2251b25d4a9187d1fd3f8759920b"),
        _=>return Err("invalid application".into()),
    };
    let dat=verified(&dat,54407600,"98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0")?;
    let mut opened=CatalogStartup {
        configuration_id:"xh1-215".into(), lens_mounted:None, overlays:vec![],
        settings:[("language".into(),"en".into()),("setup".into(),"done".into())].into(),
    }.open(dat,ExecutionPolicy::Exact)?;
    let camera=&mut opened.camera;
    let clock=camera.ticks_per_second;
    let quantum=camera.quantum;
    let s=&mut camera.session;
    if !s.board.epoch_is_unexecuted() || s.board.now()!=0 || clock!=54_000_000 {
        return Err("Expected initial state".into());
    }
    let files=vec![
        ("ffsys.bin".to_string(),verified(&card.join("ffsys.bin"),2048,"d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693")?),
        ("ffboot.bin".to_string(),verified(&card.join("ffboot.bin"),51232768,hash)?),
    ];
    s.install_card_files("sd",None,&files)?;
    for (file,data) in files {
        let bytes=s.card_read("sd",&file,None,data.len())?;
        if data!=bytes {return Err("FAT readback".into());}
        if file=="ffboot.bin" {
            // Match the previous *application* test including the catalog handoff.
            for (a,z) in [(0x40000,0x900000),(0x9005c0,bytes.len())] {
                s.board.write_physical(a as u64,&bytes[a..z])?;
            }
        }
    }
    s.set_scene_picture(&ScenePicture::Bars)?;
    // Before the application loads its control calibration, the abstraction
    // for named controls is unavailable. Simulate only its two input pins.
    // xh1/2.15/control-ids.generated.json, scanner rows 5 and 25, active low.
    let controls=["rear_command_dial.press","secondary_monitor_backlight_button"];
    let gpio=s.node("gpio")?;
    macro_rules! drive {
        ($high:expr) => {{
            let change=[(Pin{port:0,pin:13},$high),(Pin{port:0,pin:14},$high)];
            s.board.edit_capability::<dyn GpioInputs,_>(gpio,|unit|unit.request_inputs(&change))?;
        }}
    }
    macro_rules! levels {
        () => {{
            let devices=s.board.device_states("masked-gpio")?;
            let device=devices.get(0).ok_or("no simulated GPIO device")?;
            let v=device.get("pins").unwrap_or(device)["inputs"][0]
                .as_u64().ok_or("no simulated bank zero")?;
            [v & 8192 != 0, v & 16384 != 0]
        }}
    }
    let original=levels!();
    drive!(hold_ms==0);
    s.board.transaction_watch_begin(vec![(0xfff0c014u64,0xfff0c018u64)],100_000)?;
    println!("{}",json!({"image":version,"hold_ms":hold_ms,"rom_boot":false,"card_from_virtual_fat":true,
        "no_dialog_acknowledgment":true,"driver":"virtual buttons only","controls":controls,
        "initial_pin_levels":original}));
    for ms in [250u64,500,1000,1500,2000,3000,4000,5000,7500,10000,15000] {
        s.board.run_until(ms*clock/1000,quantum)?;
        if let Some(message)=s.board.failure()? {return Err(message);}
        let samples=levels!();
        if samples != [ms>hold_ms;2] {return Err(format!("virtual control changed at {ms} ms"));}
        if ms==hold_ms {drive!(true);}
        let mut word=[0;4];
        s.board.read_physical(0x10ecf44,&mut word)?;
        if version=="r4" && word!=[0;4] {return Err("unexpected cinema status".into());}
        let frames=s.board.display_frames();
        if hold_ms==2000 && ms==5000 && version=="r4" {
            if let Some(f)=frames.first() {
                use std::io::Write;
                let path=root.join("work/xh1-startup-evidence/observed/first-screen.rgba");
                std::fs::File::create_new(path).and_then(|mut out|out.write_all(&f.rgba)).map_err(|e|e.to_string())?;
            }
        }
        let frame=frames.first().map(|f|json!({
            "size":[f.width,f.height],"seq":f.sequence,"digest":format!("{:x}",Sha256::digest(&*f.rgba)),
            "nonblack":f.rgba.chunks_exact(4).filter(|p|p[0]>15 || p[1]>15 || p[2]>15).count()
        }));
        println!("{}",json!({"ms":ms,"frame":frame,"caption":u32::from_le_bytes(word),"levels":samples}));
    }
    let bus=s.board.transaction_watch_end()?;
    let mut expected=[0u64;2];
    let mut other=0;
    for row in &bus.transactions {
        let down=row.tick<=hold_ms*clock/1000 && hold_ms>0;
        if !row.accepted || row.address!=0xfff0c014 || row.size!=4 ||
            row.value & 0x6000 != (if down {0} else {0x6000}) {
            other+=1;
        } else {
            expected[usize::from(down)]+=1;
        }
    }
    println!("{}",json!({"sampled_released":expected[0],"sampled_pressed":expected[1],
        "unexpected_reads":other,"omitted":bus.omitted}));
    Ok(())
}
