//! Offline X-H1 native stock preset test. The host preloads the exact
//! menu resources from the card before the first application instruction.
//! This deliberately does not emulate ROM startup or apply the 60p profile.
use fujimod_emulator_boot::application::CatalogStartup;
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_imaging::frame::ScenePicture;
use fujimod_emulator_xpp::adc::Converter;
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

fn valid_script(s: &str) -> bool {
    !s.is_empty() && s.len()<=56 && s.split(',').count()<=6 && s.split(',').all(|g| {
        matches!(g.as_bytes().split_last(),Some((b'o'|b'b',rest))
            if rest.len()<=6 && rest.iter().all(|b|matches!(b,b'u'|b'd')))
    })
}

fn main() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let path = args.next().ok_or("expected the local update file")?;
    let card = std::path::PathBuf::from(args.next().ok_or("need SD test pair")?);
    let script = args.next().ok_or("expected menu keys")?;
    let seconds: u64 = args.next().ok_or("expected seconds")?.parse().map_err(|_| "seconds")?;
    let scenario = args.next().unwrap_or_else(|| "normal".into());
    if !valid_script(&script) || seconds>10 || args.next().is_some()
        || !matches!(scenario.as_str(),"normal"|"movie"|"other"|"pages"|"review"|"zh-hans"|"stills"|"highspeed"|"high-select")
        || (scenario=="high-select" && seconds!=0)
        || (matches!(scenario.as_str(), "stills"|"highspeed") && (script!="b" || seconds!=0)) {
        return Err("usage: cine11_sd FWUP0015.DAT card-dir keys seconds(0..10) [normal|movie|other|pages|review|zh-hans|stills|highspeed|high-select]".into());
    }
    let firmware = fs::read(path).map_err(|e| e.to_string())?;
    if format!("{:x}", Sha256::digest(&firmware)) != BUILD {
        return Err("expected the exact X-H1 2.15 image".into());
    }
    let language = if scenario=="zh-hans" {"zh-hans"} else {"en"};
    let mut opened = CatalogStartup {
        configuration_id: "xh1-215".into(),
        lens_mounted: None,
        overlays: vec![],
        settings: [("language".into(), language.into()), ("setup".into(), "done".into())].into(),
    }.open(firmware, ExecutionPolicy::Exact)?;
    let c = &mut opened.camera;
    let s = &mut c.session;
    // Only accept the locally audited camera and the exact SD menu build.
    let pins = [
        ("ffsys.bin",2048usize,"d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693"),
        ("ffboot.bin",51232768,"4fec99f4e660eb388eb8f1d2d729a652e086b795636a51fd294f92a739114724"),
    ];
    if !s.board.epoch_is_unexecuted() || s.board.now()!=0 {
        return Err("The application must not have started.".into());
    }
    let mut saved = Vec::new();
    let mut files = Vec::new();
    for (name,len,expected) in pins {
        let file = card.join(name);
        if !file.is_file() || file.is_symlink() {
            return Err(format!("Missing local file {name}"));
        }
        let data=fs::read(file).map_err(|e|e.to_string())?;
        if data.len()!=len || format!("{:x}",Sha256::digest(&data))!=expected {
            return Err(format!("Refusing unverified {name}"));
        }
        files.push((name.to_owned(),data));
    }
    s.install_card_files("sd",None,&files)?;
    drop(files);
    for (name,len,expected) in pins {
        let data=s.card_read("sd",name,None,len)?;
        if data.len()!=len || format!("{:x}",Sha256::digest(&data))!=expected {
            return Err(format!("FAT readback failed for {name}"));
        }
        println!("{}",json!({"virtual_file":name,"sha256":expected,"readback":true}));
        if name=="ffboot.bin" {
            for (addr,orig) in [(0x10ec800usize,vec![0u8;0x800]),(0xf746cc,vec![0xf0,0x18,0xf5,0,0xe8,0xff,0xf3,0])] {
                let mut buf=vec![0;orig.len()];
                s.board.read_physical(addr as u64,&mut buf)?;
                if buf!=orig {return Err(format!("Unexpected original resource at {addr:#x}"));}
                let bytes=&data[addr..addr+orig.len()];
                s.board.write_physical(addr as u64,bytes)?;
                saved.push((addr,bytes.to_vec()));
                s.board.read_physical(addr as u64,&mut buf)?;
                if buf!=bytes {return Err("Resource mismatch".into())}
            }
        }
    }
    println!("{}",json!({"application_startup":true,"rom_boot":false,
        "menu_preload_tick":s.board.now(),"emulator_only":true}));
    macro_rules! check_page {
        ($stage:expr) => {{
            for (addr,expected) in &saved {
                let mut actual=vec![0;expected.len()];
                s.board.read_physical(*addr as u64,&mut actual)?;
                if actual!=*expected {
                    let n=actual.iter().zip(expected).filter(|(x,y)|x!=y).count();
                    return Err(format!("{} changed data at {addr:#x}, {n} bytes differ, {} nonzero",$stage,actual.iter().filter(|b|**b!=0).count()));
                }
            }
            println!("{}",json!({"page_verified":$stage,"ticks":s.board.now()}));
        }};
    }
    let adc = s.node("adc")?;
    s.set_scene_picture(&ScenePicture::Bars)?;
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
    macro_rules! trace {
        ($stage:expr) => {{
            let encoders = s.board.device_states("xpp-movie-avc")?;
            let enc = encoders.get(0).ok_or("missing AVC device")?;
            let revision = s.card_state("sd")?.revision;
            println!("{}", json!({"stage":$stage, "ms":ms, "frames":enc["frames"],
                "output_bytes":enc["output_bytes"], "sd":revision}));
        }};
    }
    run!(3700);
    check_page!("startup");
    // Acknowledge initial dialogs using the panel resistor ladder.
    for (level, delay) in [(830,230), (1016,770), (830,230), (1016,1270)] {
        s.board.with_device_inputs::<Converter, _>(adc, |a, _| a.set_input(3, level))?;
        run!(delay);
    }
    // These ranges cover the reconfiguration, raw DMA, mosaic, scaler
    // and movie encoder. This sink never sends a transaction to the guest.
    s.board.transaction_watch_begin(vec![
        (0xfffd4000, 0xfffd5000), (0xfff390c0, 0xfff39150),
        (0xfff98000, 0xfff99000), (0xfffc3000, 0xfffc4000),
        (0xfffcc000, 0xfffcd000),
    ], 300_000)?;
    opened.controls.as_ref().ok_or("missing virtual controls")?.connect(s)?;
    s.set_position("focus_mode_selector", "M")?;
    run!(9000);
    check_page!("before menu");
    macro_rules! press {
        ($button:expr, $pause:expr) => {{
            let name = format!("{}_button",$button);
            s.set_position(&name,"pressed")?;
            run!(145);
            s.set_position(&name,"released")?;
            run!(255);
            run!($pause);
            println!("{}",json!({"button":$button,"ms":ms}));
        }};
    }
    let mut frame_index = 0usize;
    macro_rules! panel {
        ($stage:expr) => {{
            let frames = s.board.display_frames();
            let f = frames.first().ok_or("No virtual LCD frame")?;
            if f.width!=720 || f.height!=480 || f.rgba.len()!=720*480*4 {
                return Err("Unexpected LCD dimensions".into());
            }
            let stem = format!("{:02}-{}",frame_index,$stage);
            frame_index+=1;
            export(&format!("{stem}.rgba"),&f.rgba)?;
            println!("{}",json!({"panel":stem,"ms":ms,"seq":f.sequence,
              "rgba_sha256":format!("{:x}",Sha256::digest(&*f.rgba))}));
        }};
    }
    if scenario!="stills" {
        // Enter the menu with the virtual drive already set to video.
        s.board.with_device_inputs::<Converter, _>(adc, |a, _| a.set_input(1,135))?;
        run!(4200);
        press!("menu_ok",1500);
        panel!("page");
    } else {
        for (button,pause) in [
            ("menu_ok",1140), ("selector_left",640),
            ("selector_down",250), ("selector_down",250), ("selector_down",250),
            ("selector_down",690), ("selector_right",840),
        ] {press!(button,pause);}
        panel!("page");
    }
    check_page!("movie tab");
    if scenario=="other" {
        // Original three-column menu, DCI 24p / 100 instead of the
        // shortcut's DCI 24p / 50. Exercise a value outside our four.
        press!("menu_ok",1340);
        press!("selector_up",1500);
        press!("selector_right",550);
        press!("selector_right",550);
        panel!("choices");
        press!("menu_ok",3600);
        panel!("confirmed");
    }
    if scenario=="pages" {
        // With this virtual camera in manual focus the two grey AF items
        // are skipped. The remaining 27 controls take 26 contacts each
        // way. Stop at Movie Silent Control, before entering Setup.
        for (direction,pages) in [
            ("selector_down",[8,15,22,26]),
            ("selector_up",[5,12,19,26]),
        ] {
            for i in 1..=26 {
                if pages.contains(&i) {
                    press!(direction,1250);
                    panel!("page");
                } else {
                    press!(direction,500);
                }
            }
        }
    }
    press!("selector_down",525);
    panel!("page");
    if matches!(scenario.as_str(), "highspeed"|"high-select") {
        // Exercise the existing Full HD High Speed Rec switch. No recording
        // is allowed in either high-speed interaction test.
        press!("selector_down",800);
        panel!("page");
        press!("menu_ok",1750);
        press!("selector_down",1200);
        panel!("choices");
        press!("menu_ok",3900);
        panel!("confirmed");
        if scenario=="highspeed" {
            press!("menu_ok",1750);
            press!("selector_up",1200);
            panel!("choices");
            press!("menu_ok",3900);
            panel!("confirmed");
        } else {
            press!("selector_up",1200);
            panel!("page");
        }
    }
    for group in script.split(',').filter(|_| !matches!(scenario.as_str(),"stills"|"highspeed")) {
        press!("menu_ok",1500);
        panel!("choices");
        for key in group.bytes() {
            match key {
                b'u'|b'd' => {
                    let direction = if key==b'u' {"selector_up"} else {"selector_down"};
                    press!(direction,1200);
                    panel!("highlight");
                }
                b'o' => {press!("menu_ok",3600);panel!("confirmed");}
                b'b' => {press!("disp_back",2200);panel!("back");}
                _ => unreachable!(),
            }
        }
        if scenario=="review" {
            // Read the actual three-column Movie Mode display after each
            // choice. Cancel out of it without modifying the selection.
            press!("selector_up",1050);
            panel!("page");
            press!("menu_ok",2150);
            panel!("choices");
            press!("disp_back",2350);
            press!("selector_down",1050);
            panel!("page");
        }
    }
    check_page!("exit menu");
    press!("disp_back",1900);
    println!("{}",json!({"panel_count":frame_index,"ms":ms}));
    // Check the camera's actual settings with the drive dial at Movie.
    // This is independent of cursor position and the requested script.
    s.board.with_device_inputs::<Converter, _>(adc, |a, _| a.set_input(1,135))?;
    run!(4200);
    let mut banks = [[0u8;4];2];
    for (bank,base) in banks.iter_mut().zip([0x01ed_2e40u64,0x020b_b394]) {
        let mut setting = [0u8;0x59];
        s.board.read_physical(base,&mut setting)?;
        *bank=[0,2,0x49,0x58].map(|i|setting[i]);
    }
    if banks[0]!=banks[1] {return Err("Camera setting readbacks disagree".into());}
    check_page!("movie drive");
    println!("{}",json!({"active_banks":banks,"ms":ms,"keys":script,"native_presets":true,"scenario":scenario}));
    trace!("drive ready");
    if seconds==0 {
        println!("{}",json!({"menu_only":true,"cold_boot":true,"update_sha256":BUILD}));
        return Ok(());
    }
    let variant="native";
    // No debugger or guest-memory accesses from here to the closed card.
    s.set_position("shutter_button", "half")?;
    run!(200);
    s.set_position("shutter_button", "full")?;
    run!(50);
    run!(50);
    run!(200);
    s.set_position("shutter_button", "released")?;
    run!(100);
    run!(50);
    run!(150);
    trace!("capturing");
    run!(350 + (seconds - 1) * 1000);
    trace!("stop requested");
    s.set_position("shutter_button", "half")?;
    run!(150);
    s.set_position("shutter_button", "full")?;
    run!(240);
    s.set_position("shutter_button", "released")?;
    run!(750);
    trace!("drain");
    run!(2350);
    trace!("card");

    let bus = s.board.transaction_watch_end()?;
    println!("{}", json!({"transactions":bus.transactions.len(), "omitted":bus.omitted}));
    export("bus.json", &serde_json::to_vec(&bus.transactions).map_err(|e| e.to_string())?)?;
    println!("{}", json!({"tick_hz":clock, "ticks":s.board.now(), "firmware":"X-H1 2.15",
        "variant":variant, "stock":true, "update_sha256":BUILD, "cold_boot":true,
        "commanded_seconds":seconds}));
    let tree = json!(s.card_tree("sd", None)?);
    println!("{}", json!({"tree":tree}));
    let mut paths = Vec::new();
    movies(&tree, &mut paths);
    if paths.len()!=1 || tree["busy"]!=false {
        return Err("expected one closed movie on the virtual SD".into());
    }
    check_page!("after recording");
    for (name,len,expected) in pins {
        let data = s.card_read("sd",name,None,len)?;
        if data.len()!=len || format!("{:x}",Sha256::digest(&data))!=expected {
            return Err(format!("FAT contents changed for {name}"));
        }
        println!("{}",json!({"unchanged_after_recording":name,"sha256":expected}));
    }
    let card_path = &paths[0];
    let bytes = s.card_read("sd", card_path.trim_start_matches('/'), None, 96 << 20)?;
    println!("{}", json!({"card_path":card_path, "card_sha256":format!("{:x}",Sha256::digest(&bytes)),
        "bytes":bytes.len()}));
    // The only host MOV operation is the byte-for-byte export.
    export("DSCF0001.MOV", &bytes)
}
