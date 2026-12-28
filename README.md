# X-H1 Cine

Independent research into a **2.39:1 Movie Mode on the Fujifilm X-H1**, based on body firmware 2.15. The goal is an in-camera H.264 MOV at 3824 × 1600, 60000/1001 fps and a 50 Mb/s video target. The project also tracks earlier autofocus and USB experiments.

> **Hardware warning**  
> On one X-H1, two different SD builds (R4 and R6) booted and then locked up with the recording timer around **00:02**. The owner later placed the freeze at **1.43 s** and reported normal operation again with stock 2.15. The cause is unresolved. Keep these experiments off your camera. There is no supported hardware release or permanent firmware update here.

[Build and replay](docs/build.md) · [Investigate the freeze](docs/findings.md) · [Measured results](evidence/runs/) · [Synthetic MOV samples](https://github.com/barefootinajeep-ship-it/xh1-cine/releases/tag/emulator-fixtures-v1) · [Contribute](CONTRIBUTING.md)

![Emulated X-H1 Movie Mode with the 2.39:1, 59.94P, 50Mbps row selected](evidence/screens/r6-mode.png)

## What works so far

| Experiment | Result | Where |
| --- | --- | --- |
| R6 movie menu | One 4K 2.39:1 row with 59.94P and 50Mbps | Camera owner reported reaching recording. Menu details checked in emulation |
| R6 recording | 480 distinct frames in 8.008 s with continuous timecode and 384,384 silent stereo PCM samples per channel | Virtual camera only |
| R6 under load | 31 missed frames, 54 completions, a write error and a return to idle | Virtual camera only |
| [R7 at 24.000p](evidence/runs/r7stress.json) | 120 distinct frames in 5 s with the same slow encoder setting. Zero counted losses and continuous timecode | Virtual camera only |
| AF-C and eye tracking | Early modeling and tether observations. No verified improvement to the camera's autofocus | Separate experiments |

The simulated write error is different from the complete hardware lockup. Our virtual camera starts the 2.15 application with prepared state. It skips the physical boot ROM, uses a modeled sensor and a software H.264 encoder, and writes to a virtual FAT volume. A passing movie test cannot prove that a physical sensor, processor, card or thermal system will keep up.

## Start here

Run both checks from a clone with Python 3.10 or later. They use only the standard library and the published measurements.

```sh
python3 -B tools/verify.py
python3 -B -m unittest discover -s tests
```

* [R6 application source](firmware/r6/) contains the fractional-rate experiment. It is withdrawn from hardware use.
* [24p control](firmware/r7/) keeps the original DCI sensor timing. [Smaller 59.94p control](firmware/compact/) tests a lower pixel rate. Both are for offline investigation.
* [Emulator](emulator/) contains the patch, board runners, exact source revision and repeatable input scenarios. [Tools](tools/) contains the recorder and MOV checks.
* [Earlier research](research/) preserves the AF, USB and movie prototypes. Some archived probes can control hardware. They are outside the verification workflow.

No Fujifilm firmware, ready-to-boot files or updater is distributed. Keep camera inputs local. See [source attribution](NOTICE.md).

## Help investigate

Start with a reproducible offline test. Report the exact source revision, input hashes, timing assumptions, first missed frame, encoder completions, SD activity and recorder state. Please keep discussions and pull requests free of camera firmware, personal media, serial numbers, raw memory dumps and credentials.

## License, warranty and liability

The project code is licensed under [GPL-2.0-only](LICENSE). The emulator changes build on [OpenFugaku](https://github.com/openfugaku/openfugaku-tools/tree/fb35338ecb8aa9d6ea5106d33bc183d1ba3c6cca). Fujifilm retains its rights in its firmware and trademarks. This is an independent project with no affiliation with or endorsement by Fujifilm.

This experimental software and documentation are provided **as is, without warranty of any kind**, including merchantability or fitness for a particular purpose. Use is entirely at your own risk. Experiments can freeze or damage a camera, corrupt storage and destroy recordings or other data. To the fullest extent permitted by applicable law, the authors, maintainers and contributors disclaim liability for any damages or losses arising from use of, or inability to use, this project. See sections 11 and 12 of the [license](LICENSE).
