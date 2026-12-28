    #[cfg(feature = "dci-60")]
    #[test]
    fn dci_full_width_motion() {
        let mut h = TestHost::new();
        h.ram.resize(0x2000000, 0);
        let mut d = configured(&mut h);
        for (offset, value) in [
            (SIZE, 4096 << 16 | 2160),
            (OUTPUT, 0x1200000),
            (OUTPUT_END, 0x1f00000),
            (OUTPUT_NEXT, 0x1210000),
        ] {
            write(&mut d, &mut h, BASE + offset, value);
        }
        let mut decoder = h264::decode::Decoder::new_movie_bounded(&[], h264::decode::Bounds::UHD).unwrap();
        let mut pixels = vec![128; 4096 * 2160 * 2];
        for n in 0..60 {
            let left = 160 + n * 48;
            for (i, pair) in pixels.chunks_exact_mut(4).enumerate() {
                let x = (i % 2048) * 2;
                let y = i / 2048;
                let v = if x < 64 || x >= 4032 { 200 }
                    else if (left..left+128).contains(&x) { 228 }
                    else { 36 + (((x + n*2)/20 ^ (y/18)) % 7) as u8 * 14 };
                pair[0] = v;
                pair[1] = v;
            }
            h.ram_write(0x1000, &pixels).unwrap();
            let start = std::time::Instant::now();
            write(&mut d, &mut h, BASE + CONTROL, 0x10001);
            advance(&mut d, &mut h, 10 * (n as u64 + 1));
            let micros = start.elapsed().as_micros();
            let config = d.config.unwrap();
            assert_eq!((config.frames_per_second, config.bitrate, config.level_idc), (60, 50_000_000, 52));
            let frame = d.diagnostic_buffer("last-frame").unwrap();
            if n == 0 { assert_eq!(frame[7], 52); }
            let picture = decoder.decode_movie_unit(&frame).unwrap();
            assert_eq!((picture.sequence.width, picture.sequence.height), (4096, 2160));
            let row = &picture.i420[1080*4096..1081*4096];
            for (x, v) in [(32, 200), (4064, 200), (left+64, 228)] {
                assert!(row[x].abs_diff(v) < 25);
            }
            assert!(row[left-32] < 160 && row[left+160] < 160);
            println!("DCI,{n},{micros},{}",frame.len());
        }
        assert_eq!(d.save()["frames"], 60);
    }
