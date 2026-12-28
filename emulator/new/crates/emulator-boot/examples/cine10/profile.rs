//! Numeric movie profile for the application running on the virtual X-H1.
//!
//! The option is applied once to a local, already initialized 2.15 session.
//! The application has already selected the DCI 24p 50 Mb/s row by menu input.
//! No additional program is installed. No changes are made to the updater,
//! boot path, instructions that control execution, or file and card buffers.
//! This is a RAM experiment, not a distributable camera update.

pub type Change = (u64, Vec<u8>, Vec<u8>);

fn words<const N: usize>(address: u64, old: [u32; N], new: [u32; N]) -> Change {
    let le = |a: [u32; N]| a.into_iter().flat_map(u32::to_le_bytes).collect();
    (address, le(old), le(new))
}

fn halves<const N: usize>(address: u64, old: [u16; N], new: [u16; N]) -> Change {
    let le = |a: [u16; N]| a.into_iter().flat_map(u16::to_le_bytes).collect();
    (address, le(old), le(new))
}

/// Return the complete list for preflight. Only constants specific to the
/// recording experiment are changed. Several are embedded in ARM MOV, MOVW
/// and ADD instructions. All operands below are for the same known build.
pub fn window60() -> Vec<Change> {
    let mut changes = vec![
        words(0x010a_fbac, [4096], [3824]),
        words(0x010a_f694, [2160], [1600]),
        // Sensor coordinate table, border sizes and active image extent.
        halves(0x01bd_79f0,
            [6144,3016,460,0,5216,3016,460,40,5216,2976,508,88,5120,2880,16,9],
            [6144,1600,1152,0,3824,1600,1152,0,3824,1600,1152,0,3824,1600,239,100]),
        halves(0x01bd_7f08, [48; 4], [0; 4]),
        halves(0x0326_b550, [460,5216,0,3016], [1152,3824,0,1600]),
        // The raw development unit encodes the last site and last line.
        halves(0x0326_a488, [508,88,5120,2880], [1152,0,3823,1599]),
        // No extra optical-reference rows. Sensor start and raster size.
        words(0x0192_5ce4, [0xe3a03010], [0xe3a03000]),
        words(0x01a5_0bf8, [0xe3a03f73], [0xe3a03d12]),
        words(0x01a5_0c08, [0xe3a03d52], [0xe3a03eef]),
        words(0x01a5_0c10, [0xe3003bc8], [0xe3003640]),
        // The allocator and sensor descriptor both select programmable
        // 2^(3+1) site row alignment. Allocated buffers retain their bases.
        words(0x01a5_0c20, [0xe3a02002], [0xe3a02001]),
        words(0x01a5_0d68, [0xe3a03002], [0xe3a03001]),
        (0x0327_0bcb, vec![5], vec![1]),
        // With no margins, use ADD r2,r1,#0 in place of ADD r2,r1,r2
        // (the 37-row offset), and an immediate of 0 instead of 72 bytes.
        // 7648 cannot be encoded as an ARM rotated imm8. Use MOVW for it.
        words(0x0186_1980, [0xe0812002], [0xe2812000]),
        words(0x0186_1984, [0xe2822048], [0xe2822000]),
        words(0x0186_198c, [0xe3a02c1e], [0xe3012de0]),
        words(0x0186_1994, [0xe3a02e87], [0xe3a02e64]),
        words(0x0186_19a8, [0xe3a02025], [0xe3a02000]),
        words(0x0186_19ac, [0xe3a01024], [0xe3a01000]),
        // 1:1 square-pixel scaler window, with no letterbox or zoom.
        words(0x018d_ca10, [0xe3a03043], [0xe3a03000]),
        words(0x018d_ca18, [0xe3a03c0f], [0xe3a03eef]),
        words(0x018d_ca20, [0xe30037e9], [0xe3003640]),
        // Frame and timecode periods. Select existing 60/30 intervals.
        // The 50 Mb/s selection is unchanged. Use AVC level 5.2.
        words(0x01cf_3874, [0x8f3b,0x8f50], [0x8f3c,0x8f51]),
        words(0x018d_e29c, [0xe3a00018], [0xe3a0003c]),
        words(0x018e_03a4, [0xe3a03018], [0xe3a0303c]),
        halves(0x01cf_3862, [2400], [6000]),
        words(0x01cf_3864, [51], [52]),
        words(0x01cf_3880, [24000,24000,1000,24], [60000,60000,1000,60]),
    ];
    // Each of the 12 scaler destination descriptors keeps its capacity
    // and address. Only the pitch, row byte count and height change.
    for row in 0..12 {
        changes.push(words(0x01bc_5054 + 28*row, [8192,8192,2160], [7648,7648,1600]));
    }
    changes.sort_unstable_by_key(|&(addr, _, _)| addr);
    changes
}
