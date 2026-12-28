# USB development archive

**Do not run these probes as part of the emulator workflow.** They can open sessions with a real camera. Preview and drive variants can change tether priority, start a live session, issue a capture-class command or temporarily lock camera controls. They may leave the device in a changed state if interrupted. The experimental drive probe was never verified on the camera. No hardware access is needed for the public verification steps.

On an earlier tethered X-H1 session, sequential property reads returned changing AF status and signed focus readings during some half-presses. The units and relation to lens position are unverified. A later stills AF-C check returned 110 constant samples while the operator observed pulsing. Movie-mode controls locked while tethered. The measurements did not establish continuous in-movie lens position, stable phase detection or physical acquisition time.

No preview image, device serial number, USB session log or camera-owner file is included here.

The archived [synchronized preview experiment](synchronized/) exercised transient-image acknowledgement, using a PTP DeleteObject request constrained to the reserved preview handle. This is a state-changing operation. Avoid using these historical sources on a camera. With BODY 2.10, the host observed around 11.22 fresh previews per second over 49.986 seconds. That measurement describes preview delivery and polling only. Logs are excluded.
