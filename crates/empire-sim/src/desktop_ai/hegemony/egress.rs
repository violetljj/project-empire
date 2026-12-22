//! AI construction keeps a charted exit. Reopening an old, enclosed town
//! is a last resort, never a change to human placement or movement rules.
mod field;
mod rally;
mod rebuilding;
mod sortie;
pub(in crate::desktop_ai) use field::field_rally;
pub(super) use rally::Rally;
pub(super) use sortie::{crowded_column, waypoint};
mod roads;
mod siting;
#[cfg(test)]
mod tests;

use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, ResourceType, SIM_TPS, SimCommand, Vec2i,
};
use roads::Roads;
use serde::{Deserialize, Serialize};

use super::{
    objectives::{distance, point},
    preparation, scout, soldier, tagged,
};
use crate::engine::{PlayerView, VisibleEntityView};

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
struct Footprint {
    x: i32,
    y: i32,
    width: i32,
    height: i32,
}

impl Footprint {
    fn intersects(self, x: i32, y: i32, width: i32, height: i32) -> bool {
        x < self.x + self.width
            && self.x < x + width
            && y < self.y + self.height
            && self.y < y + height
    }

    fn of(actor: &VisibleEntityView, def: &EntityDef) -> Self {
        let width = actor
            .footprint_tiles_x
            .or(def.footprint.tiles_x)
            .unwrap_or(1);
        let height = actor
            .footprint_tiles_y
            .or(def.footprint.tiles_y)
            .unwrap_or(1);
        Self {
            x: (actor.x - 500 * width).div_euclid(1000),
            y: (actor.y - 500 * height).div_euclid(1000),
            width,
            height,
        }
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Egress {
    next_check: u32,
    openings: Vec<Footprint>,
    #[serde(skip_serializing_if = "Option::is_none")]
    waiting: Option<(u32, Vec2i)>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    repairs: Vec<rebuilding::Site>,
}

// Basic homes and wood camps may have a research menu. A mead hall or
// portable military camp is not disposable just because it provides beds.
fn ordinary(def: &EntityDef) -> bool {
    let has = |tag| def.tags.iter().any(|t| t == tag);
    def.kind == EntityKind::Building
        && def.footprint.blocks_movement
        && has("economic")
        && ![
            "town_center",
            "military",
            "landmark",
            "age_landmark",
            "unique_building",
            "king",
        ]
        .into_iter()
        .any(has)
        && def
            .production
            .as_ref()
            .is_none_or(|p| p.trainable_ids.is_empty() && !p.can_advance_age)
        && (has("house")
            || has("drop_off")
                && def
                    .drop_off_resources
                    .iter()
                    .flatten()
                    .any(|r| *r == ResourceType::Wood))
}

pub(super) fn town_center(view: &PlayerView) -> Option<&VisibleEntityView> {
    view.own_entities.iter().find(|actor| {
        actor.owner_id == view.player_id
            && actor.hp > 0
            && actor.is_complete
            && tagged(view, &actor.def_id, "town_center")
    })
}

impl Egress {
    pub(super) fn keep_open(
        &mut self,
        view: &PlayerView,
        orders: &mut Vec<SimCommand>,
        stalled: bool,
    ) {
        // The coordinator calls us for AI-owned seats only. On a normal
        // economy beat without a foundation, do not even allocate a chart.
        if !view.military_delegated || view.defeated || view.match_ended {
            self.waiting = None;
            return;
        }
        let mut batch = Vec::new();
        let mut chart = None;
        orders.retain_mut(|order| self.site(view, order, &mut chart, &mut batch));
        self.reconsider_remote_sites(view, orders);
        if !stalled
            || !self.openings.is_empty()
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
        {
            self.waiting = None;
            return;
        }
        if view.tick < self.next_check {
            return;
        }
        self.next_check = view.tick.saturating_add(45 * SIM_TPS);
        // Never clear a building while executing another construction or
        // demolition plan. A newly opened breach stays reserved thereafter.
        if !batch.is_empty()
            || orders.iter().any(|order| {
                matches!(
                    order,
                    SimCommand::DeleteEntity { .. } | SimCommand::Research { .. }
                )
            })
        {
            return;
        }
        if let Some((id, plot)) = self.reopen(view) {
            self.openings.push(plot);
            orders.push(SimCommand::DeleteEntity {
                player_id: view.player_id,
                queued: None,
                entity_ids: vec![id],
            });
        }
    }

    fn reopen(&mut self, view: &PlayerView) -> Option<(u32, Footprint)> {
        let prior = self.waiting.take();
        let town = town_center(view)?;
        if town.town_bell_active {
            return None;
        }
        let at = point(town);
        let blocked = view.own_entities.iter().find(|e| {
            soldier(view, e)
                && e.owner_id == view.player_id
                && e.action == EntityActionState::Moving
                && !e.queued_waypoints
                && !tagged(view, &e.def_id, "naval")
                && distance(&point(e), &at) <= 12_000_i64.pow(2)
        })?;
        let here = point(blocked);
        let start = scout::tile(&here);
        self.waiting = Some((blocked.id, here.clone()));
        if !prior.is_some_and(|(id, p)| id == blocked.id && distance(&p, &here) <= 1_000_i64.pow(2))
        {
            return None;
        }
        let town = Footprint::of(town, &view.resolved_defs[&town.def_id]);
        let mut roads = Roads::new(view, town);
        // A blocked side alley is not evidence of a sealed town.
        if roads.path(town.rim(), None).is_some() || roads.path([start], None).is_some() {
            return None;
        }
        // The resident system reassigns displaced families to vacant homes.
        // Do not open a shortcut at the cost of making them homeless.
        let spare_beds = view.desktop_city.as_ref().map_or(0, |city| {
            city.places
                .values()
                .filter_map(|p| Some(p.capacity? - p.residents?))
                .sum::<i32>()
        });
        let mut candidates: Vec<_> = view
            .own_entities
            .iter()
            .filter_map(|actor| {
                let def = view.resolved_defs.get(&actor.def_id)?;
                if actor.owner_id != view.player_id
                    || actor.hp <= 0
                    || !actor.is_complete
                    || actor.garrison_count != 0
                    || !actor.production_queue.is_empty()
                    || !ordinary(def)
                {
                    return None;
                }
                let place = view
                    .desktop_city
                    .as_ref()
                    .and_then(|c| c.places.get(&actor.id));
                if place.is_some_and(|p| p.workers.as_ref().is_some_and(|w| w.assigned > 0)) {
                    return None;
                }
                let plot = Footprint::of(actor, def);
                let residents = place.and_then(|p| p.residents).unwrap_or_default();
                if residents > 0
                    && place
                        .and_then(|p| p.capacity)
                        .is_none_or(|beds| spare_beds < beds)
                {
                    return None;
                }
                plot.tiles()
                    .all(|(x, y)| view.is_visible(x, y))
                    .then_some((residents, actor.id, plot))
            })
            .collect();
        candidates.sort_unstable_by_key(|&(people, id, _)| (people, id));
        for (_, id, plot) in candidates {
            roads.mark(plot, true);
            let opens =
                roads.path([start], None).is_some() && roads.path(town.rim(), None).is_some();
            if opens {
                self.waiting = None;
                return Some((id, plot));
            }
            roads.mark(plot, false);
        }
        None
    }
}

#[test]
fn a_relocated_house_must_clear_the_reopened_lane_even_at_its_corner() {
    let engine = super::objective_tests::district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.military_delegated = true;
    let lane = Footprint {
        x: 10,
        y: 10,
        width: 2,
        height: 2,
    };
    let mut egress = Egress {
        openings: vec![lane],
        ..Egress::default()
    };
    let mut orders = vec![SimCommand::Build {
        player_id: 0,
        queued: None,
        builder_ids: vec![],
        building_def_id: "house".into(),
        tile_x: lane.x,
        tile_y: lane.y,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }];
    egress.keep_open(&view, &mut orders, false);
    let [SimCommand::Build { tile_x, tile_y, .. }] = orders.as_slice() else {
        panic!("there is room on the second ring")
    };
    // The first ring has centres outside the opening, but all 2x2 plots on
    // that ring still overlap it. A centre-only check accepted (11, 9).
    assert!(!lane.intersects(*tile_x, *tile_y, 2, 2));
}
