# The freeze near 00:02

## What the operator observed

The X-H1 was on stock BODY 2.15 for the confirmed tests. The experimental card used separate startup files. R4 reached its custom menu after about 45 seconds of darkness. The movie timer reached roughly 00:02, the controls froze and the activity light stayed on. The operator removed power. R6 also reached custom recording and then froze near 00:02. Normal startup on stock 2.15 worked afterward.

The owner later placed the freeze at **1.43 seconds into recording**. In the [instrumented overload](../evidence/runs/sdhostload.json), the last encoder acknowledgement came 1.431858 seconds after the first virtual sensor-ready event. Readout stopped at 1.442703 seconds. The model uses an assumed encoder latency. The operator’s start time and the simulated sensor event may differ, and the camera supplied no hardware timestamps. The timing match makes overload worth investigating but cannot establish the cause.

The timer alone cannot distinguish sensor, encoder or storage faults. No physical clip was analyzed. There is no verified record of how many pictures the sensor delivered, whether an encoder interrupt was missing, which data reached the card or where execution stopped. Both physical trials failed. A permanent update would make recovery harder and is outside this project.

## Why 59.94 did not settle it

The original cinema attempt mixed a nominal movie rate and a slower sensor schedule. R6 requests 60000/1001 with a reduced readout window, changes the associated exposure schedule, requests a 1001-tick video step, and uses 48,048 samples per 60-frame group at 48 kHz. In the model, the programmed 1820 × 660 counters give a 900,900-tick interval on a 54 MHz board. The underlying 72 MHz scan-clock interpretation is inferred from the stock modes. Actual chip timing has not been measured on the camera.

At 60/1, 120 pictures span exactly 2 seconds. At 60000/1001 they span 2.002 seconds. Rate consistency matters for muxing and audio synchronization. Correcting those values did not prevent the second hardware failure.

## Controlled tests

| Run | Input changed | Measured outcome |
| --- | --- | --- |
| [R6, moving chart](../evidence/runs/rc6moving.json) | 800,000 encoder ticks, 51 µs per 512-byte write block | 180 distinct pictures in 3.003 s |
| [R6, longer chart](../evidence/runs/rc6long.json) | Default model latency, no scan-period override | 480 distinct pictures in 8.008 s at 50.19 Mb/s average video payload |
| [R6, moderate load](../evidence/runs/rc6moderate.json) | 1,000,000 ticks, about 18.52 ms | Early stop produced 60 frames. Twelve missing timecodes matched twelve skipped optical markers. Rejected |
| [R6, heavier load](../evidence/runs/rc6load.json) | 1,327,500 ticks, about 24.58 ms | 87 readouts, 54 encoder completions, 31 counted losses. WRITE ERROR, no usable movie, then idle |
| [24p control](../evidence/runs/chart24.json) | Same 24.58 ms service setting, 3824 × 1600, 50 Mb/s target, original DCI 24 sensor timing | 120 distinct frames over 5.000 s. Zero missed frames and continuous timecode |
| [24p corrected labels](../evidence/runs/native24.json) | Same geometry and native 24p timing using default model latency | 96 distinct pictures in 4.000 s |
| [R7 under load](../evidence/runs/r7stress.json) | Final R7 application, 24p, 1,327,500 ticks, 51 µs per block | 120 distinct frames in 5 s. Zero counted losses. The MOV matched the earlier 24p control byte for byte. The 50 Mb/s target yielded 51.50 Mb/s average video payload |
| [Smaller 59.94p](../evidence/runs/smallrate.json) | 3136 × 1312 with 892,702 ticks, proportional to image area | The recorder stopped early. The scripted second press started a second take. Five then six timecode counts were skipped. Both rejected |

The simulated service time is an assumption. R6's 59.94p frame budget is 16.683 ms including handoff. The guest tracks losses and has a native abort after more than 30. R6 asks for a group-boundary stop on the second counted loss, while retaining the original cutoff. Under heavy load, the abort can occur before the first 60-frame group finishes. A block of accepted frames can also contain timecode gaps. Successful file creation alone is insufficient.

![The simulator displayed WRITE ERROR in the overloaded run](../evidence/screens/r6-error.png)

This error cleared in the emulator. The physical camera stayed frozen. That difference is important. The virtual failure identifies one overloaded path. The cause of the hardware lockup remains open.

## Does SD startup matter?

The standard harness reads the startup pair from virtual FAT and places the verified application in memory before execution. The [control runner](../emulator/new/crates/emulator-boot/examples/cine14plain.rs) initializes the same application from local memory and starts with an empty recording card. Both use the same prepared CPU state. Neither executes the boot ROM.

* With sufficient simulated throughput, the [blank-card MOV](../evidence/runs/plain6moving.json) and [startup-file MOV](../evidence/runs/rc6moving.json) have identical SHA-256 digests.
* With the slower encoder, the [blank-card run](../evidence/runs/plain6load.json) and [startup-file run](../evidence/runs/rc6load.json) show identical readout and encoder timing summaries, 54 completions and 31 losses.

The presence of the two files on the recording medium is unnecessary to produce this modeled error. Differences in physical initialization, memory state, card behavior and real interrupt handling are still open.

## What reached the virtual card?

In the [working trace](../evidence/runs/sdhost6.json) the first large transfer after the sensor became ready wrote 8,163 blocks about 1.04 seconds later. In the [overload trace](../evidence/runs/sdhostload.json), the only writes after that sensor event were four 16-block transfers around shutdown. Neither trace reported a card data fault. The virtual recorder can therefore report WRITE ERROR before a large video write even starts. Real card latency remains unmeasured.

## Returning to stock DCI

After confirming the custom row and switching back to a stock format, the guest selected 4096 × 2160 at 24p and the 100 Mb/s setting. A first comparison at [a different start time](../evidence/runs/dciref.json) recorded a different moving marker phase. With the start of the optical scene aligned, the complete 48-frame [post-selection MOV](../evidence/runs/dciback.json) matched the [unmodified 2.15 MOV](../evidence/runs/alignedref.json) byte for byte. The digest is `2c141f3a26316bc3d292127718b8fb5f913de81f5be72c7ce387ef08da3c1c7b`. The 24-panel [menu test](../evidence/menu.json) also restored the previous DCI 200 Mb/s preference after cancellation.

This comparison covers the exercised stock path. Other frame rates, high-speed modes, temperature, real card behavior, lens motion and long recordings remain separate tests.

## Output and memory budgets

A 50 Mb/s video target is about 6.25 MB/s. Two channels of 24-bit 48 kHz PCM add 0.288 MB/s before container and filesystem traffic. Encoded bytes per second do not describe sensor readout, memory traffic, per-frame encoder work or write bursts.

| Raster and rate | Output MP/s | 16 × 16 blocks/s | Packed bytes per frame |
| --- | ---: | ---: | ---: |
| 4096 × 2160 at 24p | 212.34 | 829,440 | 17,694,720 |
| 3840 × 2160 at 29.97p | 248.58 | 971,029 | 16,588,800 |
| 3824 × 1600 at 59.94p | 366.74 | 1,432,567 | 12,236,800 |
| 3824 × 1600 at 24p | 146.84 | 573,600 | 12,236,800 |
| 3136 × 1312 at 59.94p | 246.62 | 963,357 | 8,228,864 |

All 117 entries in the inspected 2.15 stream table use AVC Level 5.1 or below. Level 5.1 permits 983,040 macroblocks per second. The 59.94p scope target exceeds that by 45.73%. R6 requests Level 5.2. A level field specifies a bitstream constraint. It does not confer encoding throughput. Values follow the level table in [the pinned OpenH264 source](https://github.com/openfugaku/openh264-rs/blob/d88b8d9612d5f445691378535b672180280b2fda/openh264-sys2/upstream/codec/common/src/common_tables.cpp#L344-L366).

### The 3:2 open-gate question

At 3840 × 2560 and 24p the total output rate is about 235.93 MP/s, but one packed frame needs 19,660,800 bytes. That exceeds each of the twelve inspected 17,694,720-byte buffers by 1,966,080 bytes. A 38,400-macroblock frame also exceeds the 36,864-frame-size limit at AVC Levels 5.1 and 5.2. Reducing the bitrate does not change those numbers.

At 3600 × 2400 the frame fits both limits with a tight row stride, but exceeds the current emulator codec's 2160-line cap. A 3216 × 2144 test fits that software cap. Neither establishes open-gate readout. We would have to demonstrate use of the full 3:2 sensor field. The still-image table describes 6000 × 4000, while the six examined full-resolution movie timing rows use 2976 or 3456 active rows. No open-gate recording has been demonstrated.

The [budget calculator](../tools/budget.py) reproduces these values. Its optional `--stock` flag verifies the stock descriptor tables and writes only derived counts to standard output. [Saved calculations](../evidence/budget.json) are available without firmware.
