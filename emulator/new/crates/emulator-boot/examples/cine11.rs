//! Offline demonstration of the X-H1 2.15 native Cine Format page.
//! Input is a path, a panel script (u/d then o for OK or b for Back)
//! and a duration in seconds. A duration of zero only checks the menu.
//! Neither the update file nor any real card is changed.
use fujimod_emulator_boot::application::CatalogStartup;
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_imaging::frame::ScenePicture;
use fujimod_emulator_xpp::{adc::Converter, imaging::Control};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::fs;
use std::io::Write;

#[path = "cine10/profile.rs"]
mod profile;
#[path = "cine11/menu.rs"]
mod menu;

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
    let script = args.next().ok_or("expected menu keys")?;
    let seconds: u64 = args.next().ok_or("expected seconds")?.parse().map_err(|_| "seconds")?;
    if !valid_script(&script) || seconds>10 || args.next().is_some() {
        return Err("usage: cine11 FWUP0015.DAT uo|do|ub|do,db seconds(0..10)".into());
    }
    let firmware = fs::read(path).map_err(|e| e.to_string())?;
    if format!("{:x}", Sha256::digest(&firmware)) != BUILD {
        return Err("expected the exact X-H1 2.15 image".into());
    }
    let mut opened = CatalogStartup {
        configuration_id: "xh1-215".into(),
        lens_mounted: None,
        overlays: vec![],
        settings: [("language".into(), "en".into()), ("setup".into(), "done".into())].into(),
    }.open(firmware, ExecutionPolicy::Exact)?;
    let c = &mut opened.camera;
    let s = &mut c.session;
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
    // As on the SD menu test, enter with the drive dial already at Movie.
    s.board.with_device_inputs::<Converter, _>(adc, |a, _| a.set_input(1,135))?;
    run!(4200);
    // All registration is confined to this running copy of the application.
    // Preflight the whole change set before writing. Verify each readback.
    macro_rules! temporary {
        ($data:expr, $restore:expr) => {{
            let mut end = 0;
            for (addr, before, after) in $data {
                if *addr<end || before.is_empty() || before.len()!=after.len() {
                    return Err("Malformed resource plan".into());
                }
                end = *addr + before.len() as u64;
                let mut actual = vec![0;before.len()];
                s.board.read_physical(*addr,&mut actual)?;
                let expected = if $restore {after} else {before};
                if actual!=*expected {return Err(format!("Resource changed at {addr:#x}"));}
            }
            for (addr,before,after) in $data {
                let dst = if $restore {before} else {after};
                s.board.write_physical(*addr,dst)?;
                let mut actual = vec![0;dst.len()];
                s.board.read_physical(*addr,&mut actual)?;
                if actual!=*dst {return Err(format!("Readback failed at {addr:#x}"));}
            }
        }};
    }
    let mut keys = vec![0u8;menu::KEY_BYTES];
    let mut labels = vec![0u8;menu::TEXT_BYTES];
    s.board.read_physical(menu::KEYS,&mut keys)?;
    s.board.read_physical(menu::TEXT,&mut labels)?;
    let changes = menu::build(&keys,&labels)?;
    temporary!(&changes,false);
    println!("{}",json!({"registered":true,"stock_rows":28,"extra_rows":1,
       "temporary_bytes":changes.iter().map(|c|c.2.len()).sum::<usize>(),"ms":ms}));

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
    press!("menu_ok",1500);
    press!("selector_down",525);
    panel!("page");
    for group in script.split(',') {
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
    }
    press!("disp_back",1900);
    temporary!(&changes,true);
    println!("{}",json!({"menu_restored":true,"ms":ms,"panel_count":frame_index}));

    // Read the actual active mode, independently of the menu script.
    run!(4200);
    let mut banks = [[0u8;4];2];
    for (bank,base) in banks.iter_mut().zip(menu::BANKS) {
        let mut setting = [0u8;0x59];
        s.board.read_physical(base,&mut setting)?;
        *bank=menu::OFFSETS.map(|i|setting[i]);
    }
    let selected = menu::active(banks)?;
    let compact = selected==menu::Format::Scope;
    let variant = match selected {
        menu::Format::Scope => "tight60",
        menu::Format::Dci => "stock",
        menu::Format::Fhd => "fhd",
    };
    println!("{}",json!({"active_banks":banks,"selected":variant,"ms":ms,"keys":script}));
    trace!("drive ready");
    if seconds==0 {
        println!("{}",json!({"menu_only":true,"cold_boot":true,"update_sha256":BUILD}));
        return Ok(());
    }
    if compact {
        let changes = profile::window60();
        temporary!(&changes,false);
        let sensor = s.node("imaging")?;
        s.board.with_device_inputs::<Control, _>(sensor, |sensor, _| sensor.set_motion_chart(0, 0))?;
        println!("{}", json!({"mode_data":variant, "tick":s.board.now(), "fields":changes.len(),
            "sensor_scene":"moving chart", "clock_hz":60, "left":0, "top":0}));
    }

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
        "variant":variant, "stock":!compact, "update_sha256":BUILD, "cold_boot":true,
        "commanded_seconds":seconds}));
    let tree = json!(s.card_tree("sd", None)?);
    println!("{}", json!({"tree":tree}));
    let mut paths = Vec::new();
    movies(&tree, &mut paths);
    if paths.len()!=1 || tree["busy"]!=false {
        return Err("expected one closed movie on the virtual SD".into());
    }
    let card_path = &paths[0];
    let bytes = s.card_read("sd", card_path.trim_start_matches('/'), None, 96 << 20)?;
    println!("{}", json!({"card_path":card_path, "card_sha256":format!("{:x}",Sha256::digest(&bytes)),
        "bytes":bytes.len()}));
    // The only host MOV operation is the byte-for-byte export.
    export("DSCF0001.MOV", &bytes)
}
