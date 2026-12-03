use super::{
    Fortification, Fortifications, ScoutingChart, ScoutingDestination, SightEye, SightGrid,
    has_tag, targeting::select_front,
};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityDef, EntityKind, Vec2i,
};
use std::collections::BTreeMap;

pub type Definitions = BTreeMap<String, EntityDef>;

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct Sighting {
    pub entity: VisibleEntityView,
    pub last_seen_tick: u32,
    pub vacated: bool,
}

/// Remembers sightings and their age. Lost contacts are disproved only by the
/// seat's own inner sight, which tolerates the cadence of world fog updates.
#[derive(serde::Deserialize, serde::Serialize)]
pub struct ScoutMemory {
    by_id: BTreeMap<u32, Sighting>,
    chart: ScoutingChart,
    #[serde(skip, default = "empty_fortifications")]
    forts: Fortifications,
    pub focus_enemy: Option<i32>,
    pub objective: Option<Sighting>,
}

fn empty_fortifications() -> Fortifications {
    Fortifications::new(0, 0)
}

impl ScoutMemory {
    pub(super) fn capture_save(&self) -> Self {
        Self {
            by_id: self.by_id.clone(),
            chart: self.chart.clone(),
            forts: empty_fortifications(),
            focus_enemy: self.focus_enemy,
            objective: self.objective.clone(),
        }
    }

    pub(super) fn restore_map_dimensions(&mut self, width: i32, height: i32) {
        self.forts = Fortifications::new(width, height);
    }

    pub fn new(width: i32, height: i32) -> Self {
        Self {
            by_id: BTreeMap::new(),
            chart: ScoutingChart::new(width, height),
            forts: Fortifications::new(width, height),
            focus_enemy: None,
            objective: None,
        }
    }

    pub fn observe(&mut self, view: &PlayerView, sight: &SightGrid, enemies: &Definitions) {
        self.chart.observe(view.tick, sight);
        for enemy in &view.visible_enemies {
            if enemy.owner_id != -1 {
                self.by_id.insert(
                    enemy.id,
                    Sighting {
                        entity: enemy.clone(),
                        last_seen_tick: view.tick,
                        vacated: false,
                    },
                );
            }
        }
        self.by_id.retain(|_, contact| {
            let entity = &contact.entity;
            let neutralized = view
                .other_players
                .iter()
                .find(|p| p.player_id == entity.owner_id)
                .is_some_and(|p| p.defeated || p.our_stance != DiplomaticStance::Enemy);
            let ally_clock = view.victory_countdown.as_ref().is_some_and(|clock| {
                clock.owner_team == view.team && entity.owner_id == clock.owner_player_id
            });
            if neutralized || ally_clock {
                return false;
            }
            if contact.last_seen_tick == view.tick {
                return true;
            }
            let mobile = enemies
                .get(&entity.def_id)
                .is_none_or(|d| d.kind != EntityKind::Building);
            if mobile && view.tick - contact.last_seen_tick > 1200 {
                return false;
            }
            if !contact.vacated && sight.sees_inner(&position(entity)) {
                if !mobile {
                    return false;
                }
                contact.vacated = true;
            }
            true
        });
        let front = select_front(view, enemies, self.by_id.values(), self.focus_enemy);
        self.focus_enemy = front.as_ref().map(|target| target.owner_id);
        self.objective = front.and_then(|target| target.objective);
        self.forts.update(
            self.by_id
                .values()
                .filter_map(|contact| {
                    let def = enemies.get(&contact.entity.def_id)?;
                    let entity = &contact.entity;
                    if def.kind != EntityKind::Building
                        || (!entity.is_complete
                            && 5 * i64::from(entity.construction_work_done)
                                < 4 * i64::from(entity.construction_work_total.max(1)))
                    {
                        return None;
                    }
                    let reach = def
                        .combat
                        .as_ref()?
                        .weapons
                        .iter()
                        .map(|w| w.max_range_milli)
                        .max()?;
                    Some(Fortification {
                        id: entity.id,
                        position: position(entity),
                        radius: reach + 1000,
                    })
                })
                .collect(),
        );
    }

    pub fn contacts(&self) -> impl Iterator<Item = &Sighting> {
        self.by_id.values()
    }

    pub fn campaign_contacts(&self) -> impl Iterator<Item = &Sighting> {
        self.contacts()
            .filter(|s| self.focus_enemy.is_none_or(|id| s.entity.owner_id == id))
    }

    pub fn fortifications(&self) -> &Fortifications {
        &self.forts
    }

    pub fn frontier(
        &self,
        tick: u32,
        scout: &Vec2i,
        origin: &Vec2i,
    ) -> Option<ScoutingDestination> {
        self.chart.frontier(tick, scout, origin, |from, to| {
            self.forts.safe_leg(from, to, None)
        })
    }

    pub fn record_destination(&self, sector: usize, tick: u32) {
        self.chart.record_destination(sector, tick);
    }
}

pub fn observe_sight(grid: &mut SightGrid, view: &PlayerView) {
    grid.observe(
        view.map_width,
        view.map_height,
        view.tick,
        view.own_entities.iter().filter_map(|entity| {
            let def = view.resolved_defs.get(&entity.def_id)?;
            (entity.action != EntityActionState::Dead).then(|| SightEye {
                position: position(entity),
                radius_tiles: def.vision_radius_tiles,
                mobile: def.locomotion.is_some() || has_tag(def, "herdable"),
            })
        }),
    );
}

pub(super) fn position(entity: &VisibleEntityView) -> Vec2i {
    Vec2i {
        x: entity.x,
        y: entity.y,
    }
}
