# Research archive

The maintained offline workflow is in [the build guide](../docs/build.md). This folder preserves earlier source experiments for comparison. Some scripts expect the historical working tree, external models, local logs or build outputs. They are archived source, and some refer to older register or timing assumptions. The original firmware, boot pairs, card contents, diagnostic sessions and personal files are excluded.

| Directory | What it explored |
| --- | --- |
| [sd-startup](sd-startup) | Early recovery-pair and virtual-bus tests. Observing an application screen did not establish ROM boot |
| [autofocus/early](autofocus/early), [arm](autofocus/arm) | Synthetic contrast, phase, subject selection and tracking experiments. The optional cascade inputs are external. Their expected hashes are in the source |
| [autofocus/continuous](autofocus/continuous) | Temporal controller, subject retention, rejected samples and manual override |
| [usb](usb) | macOS ImageCaptureCore experiments. See the [hardware cautions](usb/README.md) |
| [cine02](cine02), [cine03](cine03), [cine04](cine04), [cine05](cine05) | Earlier test programs, virtual media and software codec experiments. These used auxiliary programs or host-side components |
| [cine07](cine07), [cine08](cine08), [cine09](cine09) | Comparisons against native recording, peripheral traces and bandwidth estimates |
| [cine10](cine10), [cine11](cine11) | Virtual recording verification, scope framing and early menu work |
| [cine12-r4](cine12-r4) | Historical two-menu implementation. Withdrawn after a physical recording lockup |
| [cine13-r5](cine13-r5) | Integrated movie row with a nominal 60/1 timing experiment. The simulator supplied cadence in this revision |

Cine06 includes the continuous autofocus controller and [the virtual X-H1 runner](../emulator/new/crates/emulator-boot/examples/cine06.rs). The [emulator additions](../emulator/new/crates/emulator-boot/examples/) also contain runners for later revisions.

## Synthetic autofocus check

From the repository root, compile the independent C test and run it in a local build directory.

```sh
mkdir -p build
cc -std=c11 -O2 research/autofocus/continuous/check.c -o build/check-af
build/check-af
```

The test uses 81 synthetic focus planes, tracking jitter, loss of an eye candidate, a competing track, stale input and manual override. The controller relies on supplied target IDs and synthetic optical data. Its timing numbers do not measure the X-H1 or the XF35mmF1.4 lens. There is no demonstrated physical eye tracking, phase-detect movie AF or reduced focus pulsing in the movie build.
