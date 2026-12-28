# Contributing to X-H1 Cine

The most useful reports pair a single change with a matched control. Start with the [offline build](docs/build.md) and [existing results](docs/findings.md). No camera is required. Please avoid hardware retries with R4 or R6.

## Where help is useful

* Compare the stock DCI and UHD sensor, encoder and buffer schedules to the custom mode. Identify assumptions that the emulator fails to enforce.
* Measure the time between sensor-ready events, encoder submission, completion and SD writes. Change one timing assumption at a time.
* Explain why a controlled overload returns to idle in the model while the physical camera stopped responding. A WRITE ERROR by itself cannot identify the failing device.
* Check the independent moving chart, audio sample tables and timecode for skipped, repeated or mislabeled frames. Keep negative tests in the suite.
* For autofocus research, separate synthetic lock times from measured lens motion. Note whether tether priority or capture state changed.

## Submitting work

1. Open an issue or pull request with the source commit, emulator revision, input hashes, scenario name, expected result and observed result.
2. Include a small deterministic test and a failing control when possible. Explain any assumption about hardware.
3. Keep emulation independent of the guest program. Model devices from register traffic, DMA, peers, time and external inputs. Diagnostics can inspect results without manipulating the guest to force a result.
4. Run the verification and unit tests in the [build guide](docs/build.md). Owner-supplied firmware is optional for these two checks.
5. Review every staged file. Share only source and sanitized derived measurements. Exclude firmware, compiled startup files, updater bundles, camera identifiers, memory dumps, personal photographs and credentials.

Contributions to project code are under GPL-2.0-only. Keep third-party notices intact.
