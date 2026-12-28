# Reproduce the virtual experiments

**Use a scratch directory on your computer. Keep the camera disconnected.** Both tested SD builds froze a real X-H1. Nothing in the current test workflow needs a physical card, a tether connection or an update operation.

## 1. Review results without firmware

From the project root, use Python 3.10 or later. The evidence checks need only its standard library. A separate [synthetic AF check](../research/README.md) needs a C compiler.

```sh
python3 -B tools/verify.py
python3 -B -m unittest discover -s tests
```

These commands check the published observations. They do not start a board or prove hardware behavior.

## 2. Prepare the simulator

Use a clean, separate checkout of [OpenFugaku at fb35338](https://github.com/openfugaku/openfugaku-tools/tree/fb35338ecb8aa9d6ea5106d33bc183d1ba3c6cca). Bring its submodules, the pinned OpenH264 dependency and the locked Cargo dependencies into your local cache before running offline. The original development machine used macOS on Apple silicon. You need a compatible Rust toolchain, Clang with an ARMv7 assembler, rust-lld, C/C++ build tools including CMake and pkg-config, and zstd. Swift with AVFoundation is optional for local decoding on macOS. The Python ARM tests use the Unicorn Python bindings.

The preparation tool validates every target by digest, checks the patch, refuses to replace existing additions and verifies the final source. It edits the external checkout. Use a disposable, unmodified copy.

```sh
LAB="$PWD"
BOARD="$LAB/../openfugaku-tools"
python3 -B tools/prepare_emulator.py "$BOARD" --check
python3 -B tools/prepare_emulator.py "$BOARD"
python3 -B tools/prepare_emulator.py "$BOARD" --verify
(
  cd "$BOARD" || exit 1
  export CARGO_PROFILE_DEV_OPT_LEVEL=1 CARGO_PROFILE_DEV_DEBUG=0
  cargo build --locked --offline -p fujimod-emulator-boot \
    --features application-startup,fujimod-emulator-xpp/xh1-focus-lab,fujimod-emulator-xpp/cine-scope,fujimod-emulator-xpp/scope-60 \
    --example cine14 --example cine14plain
  cargo test --locked --offline -p fujimod-emulator-xpp \
    --features xh1-focus-lab,cine-scope,scope-60 --lib -- --test-threads=1
)
```

The source index includes the modified lockfile. It keeps the pinned OpenH264 git source in place of the lab machine's local mirror. If you set `CARGO_TARGET_DIR`, adjust the examples directory in step 4.

## 3. Rebuild an application overlay

Provide your legally obtained **X-H1 2.15** inputs in a local directory outside this checkout. These are the original update and its matching stock recovery pair. The project does not supply or download those inputs. The emulator requires all three. The application builder needs only the unmodified `ffboot.bin`.

| Input | Bytes | Expected SHA-256 |
| --- | ---: | --- |
| FWUP0015.DAT | 54,407,600 | `98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0` |
| ffboot.bin | 51,232,768 | `fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0` |
| ffsys.bin | 2,048 | `d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693` |

Choose an unused local scratch directory. The dotted versions describe the camera baseline. R6 and R7 are project revisions. No 2.16 updater is provided.

```sh
INPUT="$LAB/../xh1-original-input"
SCRATCH="$(mktemp -d)"
export RUST_LLD="$(rustc --print sysroot)/lib/rustlib/$(rustc -Vv | sed -n 's/^host: //p')/bin/rust-lld"
python3 -B firmware/r6/application.py "$INPUT/ffboot.bin" "$SCRATCH/rc6.json"
python3 -B firmware/r7/application.py "$INPUT/ffboot.bin" "$SCRATCH/cine24.json"
python3 -B firmware/compact/application.py "$INPUT/ffboot.bin" "$SCRATCH/narrow.json"
python3 -B firmware/r6/check_arm.py "$INPUT/ffboot.bin" "$SCRATCH/rc6.json"
python3 -B firmware/r6/test_sensor.py "$INPUT/ffboot.bin" "$SCRATCH/rc6.json"
python3 -B firmware/r6/test_limit.py "$INPUT/ffboot.bin" "$SCRATCH/rc6.json"
python3 -B firmware/r7/check_arm.py "$INPUT/ffboot.bin" "$SCRATCH/cine24.json"
```

The build outputs sparse JSON for the emulator. Do not commit generated overlays. The published assembler inputs and format tables are source. The historical R6 packager is retained for provenance. It is unnecessary for simulation. Do not use its output on hardware.

## 4. Run a board and inspect the movie

```sh
EXAMPLES="$BOARD/target/debug/examples"
python3 -B tools/replay.py rc6moving "$INPUT" "$EXAMPLES" "$SCRATCH/r6" --overlay "$SCRATCH/rc6.json" --check
python3 -B tools/replay.py rc6moving "$INPUT" "$EXAMPLES" "$SCRATCH/r6" --overlay "$SCRATCH/rc6.json"
python3 -B tools/audit.py "$SCRATCH/r6"
python3 -B tools/replay.py native24 "$INPUT" "$EXAMPLES" "$SCRATCH/r7" --overlay "$SCRATCH/cine24.json"
python3 -B tools/audit.py "$SCRATCH/r7"
```

Each scenario takes a fresh output path. Keep all settings equal when comparing runs. The emulator writes a guest log, compressed register traces and virtual LCD captures. The native recorder can create a MOV on the virtual FAT volume. The runner exports its unmodified bytes as a zstd file. Some negative tests produce no file. The script never accesses the physical camera.

On macOS, the extra decode pass reads every picture, checks time stamps and verifies two independent markers for chart scenarios. The 24p and fractional-rate checks have different expected timestamps.

```sh
swiftc -O tools/decode.swift -o "$SCRATCH/read5994"
swiftc -O tools/decode24.swift -o "$SCRATCH/read24"
python3 -B tools/audit.py --decode "$SCRATCH/read5994" "$SCRATCH/r6"
python3 -B tools/audit.py --decode "$SCRATCH/read24" "$SCRATCH/r7"
```

The audit writes `analysis.json` in the run directory. For `rc6moderate`, a strict timecode rejection is expected. Run `python3 -B tools/reject.py RUN_DIRECTORY` for the separate gap report. The script leaves the movie and strict audit unchanged. The `rc6photo` scenario checks menus and has no recording trace. The historical `chart24` build predates a label correction. Use `native24` for the corrected version. Full scenario inputs are in [emulator/scenarios](../emulator/scenarios/).
