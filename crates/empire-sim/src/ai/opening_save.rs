use std::sync::Arc;

use empire_contracts::generated::AIDifficulty;

use crate::ai::AiCatalog;

use super::{OpeningController, OpeningSeat, SightGrid};

#[doc(hidden)]
#[derive(serde::Deserialize, serde::Serialize)]
pub struct OpeningSave {
    difficulty: AIDifficulty,
    seat: Option<OpeningSeat>,
}

impl OpeningSave {
    pub(super) fn capture(controller: &OpeningController) -> Self {
        Self {
            difficulty: controller.difficulty,
            seat: controller.seat.as_ref().map(|seat| OpeningSeat {
                player_id: seat.player_id,
                civ_id: seat.civ_id.clone(),
                last_tick: seat.last_tick,
                cadence: seat.cadence.clone(),
                sight: SightGrid::default(),
                memory: seat.memory.capture_save(),
                resources: seat.resources.capture_save(),
                history: seat.history.clone(),
                campaign: seat.campaign.clone(),
                briefs: seat.briefs.clone(),
                strategy: seat.strategy.clone(),
                dip: seat.dip.clone(),
                economy: seat.economy.capture_save(),
                base: seat.base.capture_save(),
                herd: seat.herd.clone(),
                monks: seat.monks.clone(),
                market: seat.market.clone(),
                trade: seat.trade.clone(),
                harbor: seat.harbor.clone(),
                field_defenses: seat.field_defenses.clone(),
                wildlife: seat.wildlife.clone(),
                micro: seat.micro.clone(),
                defense: seat.defense.clone(),
                muster: seat.muster.clone(),
                shelter: seat.shelter.clone(),
                treaty: seat.treaty.clone(),
                production: seat.production.clone(),
                published_intent: seat.published_intent.clone(),
            }),
        }
    }

    pub(crate) fn restore(
        self,
        catalog: Arc<AiCatalog>,
        width: i32,
        height: i32,
    ) -> OpeningController {
        let mut seat = self.seat;
        if let Some(seat) = &mut seat {
            seat.memory.restore_map_dimensions(width, height);
        }
        OpeningController {
            catalog,
            difficulty: self.difficulty,
            seat,
        }
    }
}
