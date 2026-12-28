//! Standalone test adapter for the same Rust module used in the XPP patch.
#![no_std]
mod focus;
use focus::Focus;
#[panic_handler]
fn failed(_: &core::panic::PanicInfo<'_>) -> ! { loop { core::hint::spin_loop() } }

// Only called by the simulator with a private, correctly aligned Focus buffer.
#[no_mangle]
pub unsafe extern "C" fn axis_reset(state: *mut Focus) {
    state.write(Focus::default());
}
#[no_mangle]
pub unsafe extern "C" fn axis_request(state: *mut Focus, port: u64, tick: u64, id: u32, value: u16) -> i32 {
    let s = &mut *state;
    if !s.valid() || tick < s.tick { return -2; }
    s.command(port, tick, id, value).map_or(-1, i32::from)
}
#[no_mangle]
pub unsafe extern "C" fn axis_sample(state: *mut Focus, tick: u64) -> i32 {
    let s = &mut *state;
    if !s.valid() || !s.advance(tick) { return -2; }
    s.position as i32
}
#[no_mangle]
pub unsafe extern "C" fn axis_end(state: *const Focus) -> u64 {
    if (*state).valid() { (*state).end() } else { 0 }
}
#[no_mangle]
pub extern "C" fn axis_size() -> usize { core::mem::size_of::<Focus>() }
