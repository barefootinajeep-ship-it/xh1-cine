// XPP experiment. The 54 MHz application report clock is a model choice.
// X-mount command meanings and travel limits are hypotheses for this port.
// No optical input, distance, target identity or tracking result enters here.
pub const TICKS_MS: u64 = 54_000;
pub const PORT: u64 = 0xfff2_8000;

#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "xh1-focus-lab", derive(serde::Serialize, serde::Deserialize))]
pub struct Focus {
    pub tick: u64,
    pub start: u64,
    pub origin: u64,
    pub position: u64,
    pub target: u64,
    pub speed: u64,
    pub moving_speed: u64,
    pub targets: u64,
    pub reads: u64,
    pub stops: u64,
}
impl Default for Focus {
    fn default() -> Self {
        Self { tick: 0, start: 0, origin: 2000, position: 2000, target: 2000,
            speed: 40, moving_speed: 40, targets: 0, reads: 0, stops: 0 }
    }
}
impl Focus {
    pub(super) fn at(&self, now: u64) -> u64 {
        let step = now.saturating_sub(self.start).saturating_mul(self.moving_speed) / TICKS_MS;
        if self.target >= self.origin {
            self.origin.saturating_add(step).min(self.target)
        } else {
            self.origin.saturating_sub(step).max(self.target)
        }
    }
    pub fn valid(&self) -> bool {
        self.start <= self.tick && self.origin <= 4000 && self.target <= 4000
            && (1..=40).contains(&self.speed) && (1..=40).contains(&self.moving_speed)
            && self.position == self.at(self.tick)
    }
    pub fn advance(&mut self, now: u64) -> bool {
        if now < self.tick { return false; }
        self.tick = now;
        self.position = self.at(now);
        true
    }
    pub fn end(&self) -> u64 {
        let distance = self.target.abs_diff(self.origin);
        self.start.saturating_add((distance * TICKS_MS).div_ceil(self.moving_speed))
    }
    pub fn command(&mut self, port: u64, now: u64, id: u32, data: u16) -> Option<u16> {
        if port != PORT || !self.advance(now) { return None; }
        match id {
            0x21 | 0x23 => {
                self.reads = self.reads.saturating_add(1);
                return Some(self.position as u16);
            }
            0x54 => {
                self.speed = if data == 0 || data == 0x7fff { 40 }
                    else { (u64::from(data) / 1000).clamp(1,40) };
            }
            0x56 | 0x58 => {
                self.start = now;
                self.origin = self.position;
                self.moving_speed = self.speed;
                if id == 0x56 {
                    self.targets = self.targets.saturating_add(1);
                    self.target = (data as i16).clamp(0,4000) as u64;
                } else {
                    self.stops = self.stops.saturating_add(1);
                    self.target = self.position;
                }
            }
            _ => return None,
        }
        Some(data)
    }
}
