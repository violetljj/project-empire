use std::time::{Duration, Instant};

use empire_contracts::generated::SIM_TICK_MS;

const BASE_TICK: Duration = Duration::from_millis(SIM_TICK_MS as u64);
pub(super) const MAX_CATCH_UP_TICKS: u8 = 4;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum SimSpeed {
    Half,
    #[default]
    Normal,
    Double,
    Quadruple,
    Octuple,
}

impl SimSpeed {
    const LEVELS: [Self; 5] = [
        Self::Half,
        Self::Normal,
        Self::Double,
        Self::Quadruple,
        Self::Octuple,
    ];

    pub fn multiplier(self) -> f32 {
        BASE_TICK.as_secs_f32() / self.period().as_secs_f32()
    }

    pub fn faster(self) -> Self {
        Self::LEVELS
            .iter()
            .copied()
            .find(|s| s.period() < self.period())
            .unwrap_or(self)
    }

    pub fn slower(self) -> Self {
        Self::LEVELS
            .iter()
            .rev()
            .copied()
            .find(|s| s.period() > self.period())
            .unwrap_or(self)
    }

    pub fn parse_multiplier(text: &str) -> Option<Self> {
        let value = text.parse::<f32>().ok()?;
        Self::LEVELS
            .into_iter()
            .find(|level| level.multiplier() == value)
    }

    pub(super) fn period(self) -> Duration {
        match self {
            Self::Half => BASE_TICK * 2,
            Self::Normal => BASE_TICK,
            Self::Double => BASE_TICK / 2,
            Self::Quadruple => BASE_TICK / 4,
            Self::Octuple => BASE_TICK / 8,
        }
    }
}

pub(super) struct TickClock {
    speed: SimSpeed,
    paused: bool,
    deadline: Instant,
}

impl TickClock {
    pub(super) fn new(now: Instant, speed: SimSpeed, paused: bool) -> Self {
        Self {
            speed,
            paused,
            deadline: now + speed.period(),
        }
    }

    pub(super) fn set_speed(&mut self, now: Instant, speed: SimSpeed) -> bool {
        if self.speed == speed {
            return false;
        }
        self.speed = speed;
        self.deadline = now + speed.period();
        true
    }

    pub(super) fn set_paused(&mut self, now: Instant, paused: bool) -> bool {
        if self.paused == paused {
            return false;
        }
        self.paused = paused;
        self.deadline = now + self.speed.period();
        true
    }

    pub(super) fn is_paused(&self) -> bool {
        self.paused
    }

    pub(super) fn speed(&self) -> SimSpeed {
        self.speed
    }

    pub(super) fn claim_tick(&mut self, now: Instant, ticks_in_burst: u8) -> bool {
        if self.paused || now < self.deadline {
            return false;
        }
        if ticks_in_burst >= MAX_CATCH_UP_TICKS {
            let period = self.speed.period();
            let debt = now.duration_since(self.deadline);
            if self.speed == SimSpeed::Octuple && debt <= period * u32::from(MAX_CATCH_UP_TICKS) {
                // Yield between bursts without sleeping a full extra tick for a small overrun.
                // Keep at most one period of debt; a longer stall still starts a fresh clock.
                self.deadline += debt.saturating_sub(period);
                std::thread::yield_now();
            } else {
                self.deadline = now + period;
            }
            return false;
        }
        self.deadline += self.speed.period();
        true
    }

    pub(super) fn wait(&self, now: Instant) -> Option<Duration> {
        (!self.paused).then(|| self.deadline.saturating_duration_since(now))
    }

    pub(super) fn interpolation_period(&self) -> Option<Duration> {
        (!self.paused).then(|| self.speed.period())
    }
}
