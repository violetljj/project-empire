use empire_contracts::generated::SeasonId;

use crate::math::StateHasher;

const SEASON_TICKS: u32 = 4 * 60 * 20;
const FREEZE_START: u32 = SEASON_TICKS * 15 / 100;
const FREEZE_END: u32 = SEASON_TICKS * 90 / 100;
const SEASON_ORDER: [SeasonId; 4] = [
    SeasonId::Spring,
    SeasonId::Summer,
    SeasonId::Autumn,
    SeasonId::Winter,
];

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Deserialize, serde::Serialize)]
pub struct SeasonClock {
    index: usize,
    elapsed: u32,
    frozen: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SeasonTransition {
    pub season_changed: bool,
    pub freeze_changed: bool,
    pub regrow_berries: bool,
}

impl SeasonClock {
    pub fn season(&self) -> SeasonId {
        SEASON_ORDER[self.index]
    }

    pub fn progress(&self) -> (u32, u32) {
        (self.elapsed, SEASON_TICKS)
    }

    pub fn frozen(&self) -> bool {
        self.frozen
    }

    pub fn farm_bonus_pct(&self) -> i32 {
        if self.season() == SeasonId::Autumn {
            20
        } else {
            0
        }
    }

    pub fn advance(&mut self, tick: u32) -> SeasonTransition {
        let index = (tick / SEASON_TICKS) as usize % SEASON_ORDER.len();
        let season_changed = index != self.index;
        self.index = index;
        self.elapsed = tick % SEASON_TICKS;
        let season = self.season();
        let frozen =
            season == SeasonId::Winter && (FREEZE_START..=FREEZE_END).contains(&self.elapsed);
        let freeze_changed = frozen != self.frozen;
        self.frozen = frozen;
        SeasonTransition {
            season_changed,
            freeze_changed,
            regrow_berries: season == SeasonId::Spring && tick > 0 && tick.is_multiple_of(200),
        }
    }

    pub fn write_hash(&self, hasher: &mut StateHasher) {
        hasher.write_int(self.index as i32);
        hasher.write_int(self.elapsed as i32);
        hasher.write_int(i32::from(self.frozen));
    }
}
