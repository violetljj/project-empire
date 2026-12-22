//! Losing a foundation can also remove the builder's sight of the yard.
//! Remember repeated orders, not guesses about what is now in the fog.
use super::{
    Deserialize, Egress, PlayerView, SIM_TPS, Serialize, SimCommand, Vec2i, distance, point,
    soldier, town_center,
};

const RECHECK: u32 = 90 * SIM_TPS;
const RECORDS: usize = 12;

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Site {
    def: String,
    at: Vec2i,
    tick: u32,
    retried: bool,
}

impl Egress {
    pub(super) fn reconsider_remote_sites(
        &mut self,
        view: &PlayerView,
        orders: &mut Vec<SimCommand>,
    ) {
        self.repairs
            .retain(|r| view.tick.saturating_sub(r.tick) < RECHECK);
        if !orders.iter().any(|c| matches!(c, SimCommand::Build { .. })) {
            return;
        }
        let Some(home) = town_center(view).map(point) else {
            return;
        };
        orders.retain(|cmd| {
            let SimCommand::Build {
                building_def_id,
                player_id,
                tile_x,
                tile_y,
                footprint_tiles_x,
                footprint_tiles_y,
                ..
            } = cmd
            else {
                return true;
            };
            let Some(def) = view.resolved_defs.get(building_def_id) else {
                return true;
            };
            // Repairs to the city itself, food plots and military works
            // such as walls and towers keep their existing priorities.
            if *player_id != view.player_id
                || def.tags.iter().any(|t| {
                    matches!(
                        t.as_str(),
                        "defense"
                            | "wall"
                            | "gate"
                            | "tower"
                            | "bridge"
                            | "farm"
                            | "house"
                            | "market"
                            | "trade_post"
                            | "landmark"
                            | "town_center"
                    )
                })
            {
                return true;
            }
            let at = Vec2i {
                x: tile_x * 1000 + footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1) * 500,
                y: tile_y * 1000 + footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1) * 500,
            };
            if distance(&at, &home) <= 16000_i64.pow(2) {
                return true;
            }
            if let Some(old) = self
                .repairs
                .iter_mut()
                .find(|r| r.def == *building_def_id && r.at == at)
            {
                // An initial failure can be a race for timber. A third
                // request for the same remote lot needs escort or time.
                if old.retried
                    && view
                        .own_entities
                        .iter()
                        .chain(&view.allied_entities)
                        .filter(|e| distance(&point(e), &at) <= 6500_i64.pow(2) && soldier(view, e))
                        .nth(1)
                        .is_none()
                {
                    return false;
                }
                old.retried = true;
                old.tick = view.tick;
            } else {
                if self.repairs.len() == RECORDS {
                    self.repairs.remove(0);
                }
                self.repairs.push(Site {
                    def: building_def_id.clone(),
                    at,
                    tick: view.tick,
                    retried: false,
                });
            }
            true
        });
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::*;
    #[test]
    fn a_remote_project_can_retry_then_wait_for_help_or_a_fresh_survey() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let man = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        let mut base = man.clone();
        base.id = 60001;
        base.def_id = "town_center".into();
        base.x = 3000;
        base.y = 4000;
        base.is_complete = true;
        view.own_entities = vec![base];
        let mut plan = Egress::default();
        let mut build = |view: &PlayerView, x: i32| {
            let mut orders = vec![SimCommand::Build {
                player_id: 0,
                builder_ids: vec![],
                queued: None,
                building_def_id: "barracks".into(),
                tile_x: x,
                tile_y: x,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            }];
            plan.reconsider_remote_sites(view, &mut orders);
            !orders.is_empty()
        };
        assert!(build(&view, 18));
        view.tick += 80;
        assert!(build(&view, 18));
        view.tick += 80;
        assert!(!build(&view, 18));
        assert!(build(&view, 8));
        view.tick += RECHECK;
        assert!(build(&view, 18));
        assert!(build(&view, 18));
        for id in [60002, 60003] {
            let mut guard = man.clone();
            guard.x = 18000;
            guard.y = 18000;
            guard.id = id;
            view.own_entities.push(guard);
        }
        assert!(build(&view, 18));
    }
}
