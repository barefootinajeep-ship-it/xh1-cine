//! Reproducible, offline X-H1 2.15 application run. No alternate guest,
//! saved state, card injection, USB, host muxing or MOV post-processing.
//! Usage in an empty output directory: cine10 FWUP0015.DAT tight60 5
//! Use "stock" instead of "tight60" for the original DCI 24p row.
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

fn main() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let path = args.next().ok_or("expected the local update file")?;
    let variant = args.next().ok_or("expected stock or tight60")?;
    let seconds: u64 = args.next().ok_or("expected seconds")?.parse().map_err(|_| "seconds")?;
    if !matches!(variant.as_str(), "stock" | "tight60") || !(1..=10).contains(&seconds)
        || args.next().is_some()
    {
        return Err("usage: cine10 FWUP0015.DAT stock|tight60 seconds(1..10)".into());
    }
    let compact = variant == "tight60";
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
    run!(8600);
    for (button, pause) in [
        ("menu_ok",1140), ("selector_left",640),
        ("selector_down",250), ("selector_down",250), ("selector_down",250),
        ("selector_down",690), ("selector_right",840), ("menu_ok",1340),
        ("selector_up",1500), ("selector_right",550), ("selector_right",550),
        ("selector_down",550), ("menu_ok",2000), ("disp_back",1600),
    ] {
        let name = format!("{button}_button");
        s.set_position(&name, "pressed")?;
        run!(145);
        s.set_position(&name, "released")?;
        run!(255);
        run!(pause);
    }
    s.board.with_device_inputs::<Converter, _>(adc, |a, _| a.set_input(1, 135))?;
    run!(4000);
    trace!("DCI 24p 50 Mbps selected");
    if compact {
        let changes = profile::window60();
        // Read and check the whole list BEFORE writing a single field.
        let mut end = 0;
        for (addr, old, new) in &changes {
            if *addr < end || old.is_empty() || old.len() != new.len() {
                return Err("overlapping or malformed movie profile".into());
            }
            let mut actual = vec![0; old.len()];
            s.board.read_physical(*addr, &mut actual)?;
            if actual != *old {
                return Err(format!("unexpected original movie field at {addr:#x}"));
            }
            end = *addr + old.len() as u64;
        }
        for (addr, _, new) in &changes {
            s.board.write_physical(*addr, new)?;
        }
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
