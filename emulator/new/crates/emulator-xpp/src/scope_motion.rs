//! Offline peripheral tests. No executable guest, filesystem or movie writer.
use super::*;
use crate::blocks::{Block, Job, Work};
use crate::imaging::{Control as Sensor, Readout, SENSOR_PROFILE};
use fujimod_emulator_devices::test_host::{TestHost, advance, read, write};

#[test]
fn scaler_latches_completion_until_acknowledged() {
    let base = 0xfffd_4000;
    let mut host = TestHost::new();
    let mut scaler = Block::new(base, 4096, vec![(0,1),(0x88,0x10001)], None).unwrap()
        .with_job(Job{start:(4,1),status:Some((0x90,1)),stop:None,irq:142,ticks:162_000}).unwrap();
    let line = |h: &TestHost| h.levels.get(&(0,142)).copied().unwrap_or(false);
    write(&mut scaler, &mut host, base + 4, 1);
    assert_eq!(read(&mut scaler,&mut host,base + 0x88),0);
    advance(&mut scaler, &mut host, 161_999);
    assert_eq!(read(&mut scaler,&mut host,base + 0x90),0);
    let saved = scaler.checkpoint().unwrap();
    advance(&mut scaler, &mut host, 162_000);
    assert_eq!(read(&mut scaler,&mut host,base + 0x90),1);
    assert!(!line(&host));
    write(&mut scaler,&mut host,base + 0x98,0x1331);
    assert!(line(&host));
    write(&mut scaler,&mut host,base + 0x94,0x10);
    assert!(line(&host));
    write(&mut scaler,&mut host,base + 0x90,1);
    assert!(line(&host));
    write(&mut scaler,&mut host,base + 0x94,1);
    assert!(!line(&host));
    assert_eq!(read(&mut scaler,&mut host,base + 0x88),0x10001);
    assert_eq!(read(&mut scaler,&mut host,base + 4),0);
    scaler.restore_checkpoint(&saved).unwrap();
    write(&mut scaler,&mut host,base + 0x98,1);
    advance(&mut scaler, &mut host, 162_000);
    assert!(line(&host));
    write(&mut scaler,&mut host,base + 0x98,0);
    assert!(!line(&host));
    assert_eq!(read(&mut scaler,&mut host,base + 0x90),1);
}

const W:usize=3824;
const H:usize=1600;
const S:u64=0xfff3_90c0;
const D:u64=0xfff9_8000;
const E:u64=0xfff5_c000;
const RAW:u32=0x1000;
const YUV:u32=0xc00000;
const OUT:u32=0x1800000;
const INTERVAL:u64=900_000;
const DEVELOP:u64=144_000;
const ENCODE:u64=800_000;
const READOUT:u64=(2_605_440u64 * W as u64 * H as u64).div_ceil(6160 * 4072);

fn source(frame: usize)->Vec<u8> {
    // Magenta outside the window. Color fiducials at all four borders and
    // a moving white marker on a moving grey field inside it.
    let mut input=vec![0u8;4096*2160*3];
    for v in input.chunks_exact_mut(3) { v[0]=255; v[2]=255; }
    let left=192+frame*52;
    for y in 0..H {
        let start=((y+280)*4096+136)*3;
        for (x,pixel) in input[start..start+3*W].chunks_exact_mut(3).enumerate() {
            let rgb= if x<96 { [255,0,0] }
            else if x>=W-96 { [0,0,255] }
            else if y<64 { [0,255,0] }
            else if y>=H-64 { [255,255,0] }
            else if (left..left+112).contains(&x) { [228;3] }
            else { [32+(((x+frame*2)/20 ^ (y/18))%7) as u8 * 14;3] };
            pixel.copy_from_slice(&rgb);
        }
    }
    input
}

#[test]
fn scope_motion_through_sensor_development_and_avc() {
    let mut h=TestHost::new();
    h.ram.resize(0x2000000,0xa5);
    h.ram[..0x100000].fill(0xa5);
    let port=crate::imaging::ReadoutPort::default();
    let mut sensor=Sensor::new(S-0xc0).unwrap()
        .with_readout(Readout{offset:0xc0,irq:98,ticks:2_605_440,frame_period:Some(880_000)}).unwrap()
        .with_sensor_frame(SENSOR_PROFILE,(2,0)).unwrap().with_readout_port(port.clone());
    let mut dev=Block::new(D,4096,vec![],None).unwrap()
        .with_job(Job{start:(4,5),status:None,stop:Some((0,1)),irq:130,ticks:DEVELOP}).unwrap()
        .with_work(Work::Develop{phase:(2,0)}).unwrap().with_readout_port(port);
    let mut enc=Encoder::new(E,110,ENCODE).unwrap();
    let mut decoder=h264::decode::Decoder::new_movie_bounded(&[],h264::decode::Bounds::UHD).unwrap();
    for (offset,value) in [(8,H as u32),(12,RAW),(16,2*W as u32),(28,1)] {
        write(&mut sensor,&mut h,S+offset,value);
    }
    for (offset,value) in [(8,RAW),(12,W as u32),(20,(((H-1)<<16)|(W-1)) as u32),
        (24,0x0166_6602),(28,YUV),(32,W as u32)] {
        write(&mut dev,&mut h,D+offset,value);
    }
    for (offset,value) in [(RESET,0),(FORMAT,0x21),(SIZE,((W<<16)|H) as u32),(MODE,MOVIE_FORMAT),
            (INPUT_MAIN,YUV),(OUTPUT,OUT),(OUTPUT_END,0x1f00000),(OUTPUT_NEXT,OUT+65536)] {
        write(&mut enc,&mut h,E+offset,value);
    }
    let mut finish=|n:usize,enc:&mut Encoder,h:&mut TestHost|{
        let due=(n as u64+1)*INTERVAL+READOUT+DEVELOP+ENCODE;
        assert_eq!(enc.next_deadline(h.now),Some(due));
        assert!(h.now<=due);
        advance(enc,h,due);
        let frame=enc.diagnostic_buffer("last-frame").unwrap();
        assert_eq!(frame,&h.ram[OUT as usize..OUT as usize+frame.len()]);
        if n==0 { assert_eq!(frame[7],52); }
        let decoded=decoder.decode_movie_unit(frame).unwrap();
        assert_eq!((decoded.sequence.width,decoded.sequence.height),(W,H));
        let row=&decoded.i420[800*W..801*W];
        let left=192+n*52;
        assert!(row[left+56]>200 && row[left-32]<160 && row[left+144]<160);
        for (x,y,v) in [(32,800,76u8),(W-32,800,29),(128,32,150),(128,H-32,226)] {
            let got=decoded.i420[y*W+x];
            assert!(got.abs_diff(v)<22,"frame {n} {x},{y} expected {v} got {got}");
        }
        println!("SCOPE,{n},{due},{},{}",frame.len(),row[left+56]);
    };
    write(&mut sensor,&mut h,S,1);
    for frame in 0..60 {
        sensor=sensor.with_sensor_image(4096,2160,source(frame)).unwrap();
        let t0=std::time::Instant::now();
        let ready=(frame as u64+1)*INTERVAL+READOUT;
        assert_eq!(sensor.next_deadline(h.now),Some(ready));
        assert!(h.now<ready);
        advance(&mut sensor,&mut h,ready-1);
        assert_eq!(read(&mut sensor,&mut h,S+32),0);
        advance(&mut sensor,&mut h,ready);
        assert_eq!(h.levels.get(&(0,98)),Some(&true));
        write(&mut sensor,&mut h,S+32,1);
        if frame<59 { write(&mut sensor,&mut h,S,1); }
        let t1=t0.elapsed().as_micros();
        write(&mut dev,&mut h,D+4,7);
        if frame>0 { finish(frame-1,&mut enc,&mut h); }
        assert!(h.now<ready+DEVELOP);
        let t2=std::time::Instant::now();
        advance(&mut dev,&mut h,ready+DEVELOP);
        write(&mut dev,&mut h,D,0);
        let t3=t2.elapsed().as_micros();
        for addr in [RAW as usize,YUV as usize] {
            assert_eq!(h.ram[addr-1],0xa5);
            assert_eq!(h.ram[addr+W*H*2],0xa5);
        }
        let t4=std::time::Instant::now();
        write(&mut enc,&mut h,E+CONTROL,0x10001);
        let micros=t4.elapsed().as_micros();
        let cfg=enc.config.unwrap();
        assert_eq!((cfg.width,cfg.height,cfg.frames_per_second,cfg.bitrate,cfg.level_idc),(W,H,60,50_000_000,52));
        println!("TIMING,{frame},{t1},{t3},{micros}");
    }
    finish(59,&mut enc,&mut h);
    assert_eq!(enc.save()["frames"],60);
}

#[test]
fn audio_dma_waits_for_the_sample_clock() {
    use fujimod_emulator_ip_arm::pl330::Source;
    let fifo = crate::blocks::SourceWindow::new_writable(0xfff1_b000, 256, Default::default()).unwrap();
    assert_eq!(fifo.transfer_ticks(1920), None);
    let fifo = fifo.stereo_48k(54_000_000);
    assert_eq!(fifo.transfer_ticks(0), Some(0));
    assert_eq!(fifo.transfer_ticks(8), Some(1125));
    assert_eq!(fifo.transfer_ticks(1920), Some(270_000));
    assert_eq!(fifo.transfer_ticks(384_000), Some(54_000_000));
}

#[test]
fn movie_output_does_not_pulse_before_the_first_valid_sensor_edge() {
    use crate::blocks::Frames;
    let mut host = TestHost::new();
    host.now = 881_000;
    let signal = crate::imaging::ReadoutPort::default();
    let mut sensor = Sensor::new(S - 0xc0).unwrap()
        .with_readout(Readout {
            offset: 0xc0, irq: 98, ticks: 2_605_440, frame_period: Some(880_000),
        }).unwrap().with_readout_port(signal.clone());
    for (offset, value) in [
        (4, 0x0480_0ef0), (8, 1600), (12, RAW), (16, 7648),
        (20, 0x0102_0100), (28, 0x1101), (0, 1),
    ] {
        write(&mut sensor, &mut host, S + offset, value);
    }
    let first = 1_800_000;
    assert_eq!(signal.lock().unwrap().valid_from, first);
    assert_eq!(sensor.next_deadline(host.now), Some(first + READOUT));
    let saved = sensor.checkpoint().unwrap();
    write(&mut sensor, &mut host, S, 0);
    assert!(sensor.next_deadline(host.now).is_none());
    assert_eq!(signal.lock().unwrap().period, None);
    sensor.restore_checkpoint(&saved).unwrap();
    assert_eq!(signal.lock().unwrap().valid_from, first);
    let base = 0xfff5_6000;
    let frames = Frames {
        start: (0xc8, 1 << 28), stopped: (0xd8, 0x100), irq: 107, period: 880_000,
    };
    let mut output = Block::new(base, 0x200, vec![], Some(frames)).unwrap()
        .with_readout_port(signal);
    write(&mut output, &mut host, base + 0xc8, 1 << 28);
    advance(&mut output, &mut host, 900_000);
    assert_eq!(output.save()["frames"].as_u64().unwrap_or(0), 0);
    assert!(!host.levels.contains_key(&(0,107)));
    assert_eq!(output.next_deadline(host.now), Some(first));
    advance(&mut output, &mut host, first);
    // TestHost records a board line's last level rather than edge counts.
    // The peripheral's own counter records both high/low pulses.
    assert_eq!(output.save()["frames"], 1);
    assert_eq!(host.levels.get(&(0,107)), Some(&false));
    advance(&mut output, &mut host, first + INTERVAL);
    assert_eq!(output.save()["frames"], 2);
}

#[test]
fn a_sensor_transfer_cannot_exceed_its_dma_pitch() {
    let mut host = TestHost::new();
    let mut sensor = Sensor::new(S - 0xc0).unwrap()
        .with_readout(Readout {
            offset: 0xc0, irq: 98, ticks: 2_605_440, frame_period: Some(880_000),
        }).unwrap();
    for (offset, value) in [
        (4, 0x0480_0f00), (8, 1600), (12, RAW), (16, 7648), (20, 0x0202_0400),
    ] {
        write(&mut sensor, &mut host, S + offset, value);
    }
    let mut cx = host.cx();
    sensor.write(&mut cx, S, 4, 1);
    assert!(cx.refusal().is_some());
    assert!(sensor.next_deadline(0).is_none());
}
