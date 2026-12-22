//! A conquest campaign needs an actual town, not one more relay over a flag.
//! The last sighting only licenses a march; hidden actors cannot receive attacks.
use super::super::objectives::{land_near, opposition, stronghold};
use super::{
    BTreeMap, Deserialize, Group, Issued, Orders, PlayerView, SIM_TPS, Serialize, Tactical, Task,
    Vec2i, distance, point, tagged,
};
use crate::{
    engine::VisibleEntityView,
    math::MILLI_TILE,
    nav::{building_strike_reach, frontage},
};
use empire_contracts::generated::{DiplomaticStance, EntityKind};

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Sighting {
    pub(super) owner: i32,
    pub(super) at: Vec2i,
    pub(super) seen: u32,
}

// Commit the company when its front rank can strike or is on the last
// approach tile. Measure from the actual walls, not the centre of the lot.
pub(super) fn at_wall(view: &PlayerView, group: &Group, target: &VisibleEntityView) -> bool {
    group.members.iter().any(|id| {
        view.own_entities
            .binary_search_by_key(id, |e| e.id)
            .is_ok_and(|i| can_strike(view, &view.own_entities[i], target, MILLI_TILE))
    })
}

pub(super) fn can_strike(
    view: &PlayerView,
    actor: &VisibleEntityView,
    target: &VisibleEntityView,
    margin: i32,
) -> bool {
    let lot = &view.resolved_defs[&target.def_id].footprint;
    let size = (
        target.footprint_tiles_x.or(lot.tiles_x).unwrap_or(1),
        target.footprint_tiles_y.or(lot.tiles_y).unwrap_or(1),
    );
    let def = &view.resolved_defs[&actor.def_id];
    let radius = def.footprint.radius_milli.unwrap_or(300);
    def.combat.as_ref().is_some_and(|combat| {
        combat.weapons.iter().any(|weapon| {
            let speed = weapon.projectile_speed_milli_per_tick;
            let reach = building_strike_reach(weapon.max_range_milli, speed, radius, 0);
            frontage::in_range(
                &point(actor),
                &point(target),
                size,
                lot,
                speed,
                reach + margin,
            )
        })
    })
}

impl Orders {
    fn capital(&mut self, view: &PlayerView, rival: i32, from: &Vec2i) -> Option<Task> {
        if !opposition(view, rival, rival)
            || view.diplomacy.get(&rival) != Some(&DiplomaticStance::Enemy)
            || view.treaty_remaining_ticks > 0
        {
            self.sighting = None;
            return None;
        }
        let seen = view
            .visible_enemies
            .iter()
            .filter(|enemy| {
                enemy.hp > 0
                    && enemy.garrisoned_in_id.is_none()
                    && opposition(view, enemy.owner_id, rival)
                    && view.diplomacy.get(&enemy.owner_id) == Some(&DiplomaticStance::Enemy)
                    && view
                        .resolved_defs
                        .get(&enemy.def_id)
                        .is_some_and(|d| d.kind == EntityKind::Building)
            })
            .min_by_key(|enemy| {
                let at = point(enemy);
                (
                    !tagged(view, &enemy.def_id, "town_center"),
                    !stronghold(view, enemy),
                    !self
                        .sighting
                        .as_ref()
                        .is_some_and(|s| s.owner == rival && s.at == at),
                    distance(from, &at),
                    enemy.id,
                )
            });
        if let Some(enemy) = seen {
            self.sighting = Some(Sighting {
                owner: rival,
                at: point(enemy),
                seen: view.tick,
            });
            return Some(Task::Raid(enemy.id));
        }
        let sight = self.sighting.as_ref()?;
        if sight.owner != rival
            || view.tick.saturating_sub(sight.seen) >= 60 * SIM_TPS
            || view.is_visible(sight.at.x.div_euclid(1000), sight.at.y.div_euclid(1000))
        {
            self.sighting = None;
            return None;
        }
        Some(Task::Advance(sight.at.clone()))
    }

    pub(super) fn converge(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        rival: i32,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) -> bool {
        let Some(first) = groups.first() else {
            return false;
        };
        let Some(task) = self.capital(view, rival, &first.at) else {
            return false;
        };
        let building = match &task {
            Task::Raid(id) => view.visible_enemies.iter().find(|e| e.id == *id),
            _ => None,
        };
        let mut approach = None;
        // These are field companies only: home guards, withdrawing troops and
        // river crossings were reserved by the caller. Do not merge regiments.
        for group in groups {
            // A direct attack ignores the screening troops along the road.
            // Keep engines on the structure, but let distant escorts fight.
            let order = if let Some(target) = building
                && !group.siege(view)
                && !at_wall(view, group, target)
            {
                approach
                    .get_or_insert_with(|| Task::Advance(land_near(view, &point(target), false)))
                    .clone()
            } else {
                task.clone()
            };
            self.issue(view, group, order, result, issued);
        }
        true
    }
}

#[test]
fn escorts_clear_the_road_then_join_the_engines_without_recalling_a_retreat() {
    use super::{CombatStance, SimCommand, groups, guard};
    let mut view = super::super::objective_tests::district_scene()
        .world()
        .player_view(0)
        .unwrap();
    view.conquest = true;
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    view.regiments.clear();
    view.own_entities.retain(|e| e.def_id == "militia");
    let escort = &mut view.own_entities[0];
    escort.regiment_id = None;
    escort.stance = CombatStance::Aggressive;
    let id = escort.id;
    let mut fort = escort.clone();
    fort.def_id = "town_center".into();
    fort.owner_id = 1;
    fort.id = 71001;
    fort.x = 4500;
    fort.footprint_tiles_x = Some(4);
    fort.footprint_tiles_y = Some(4);
    view.visible_enemies = vec![fort];
    let mut ram = escort.clone();
    ram.id = 70001;
    ram.def_id = "battering_ram".into();
    let mut retreat = escort.clone();
    retreat.id = 70002;
    view.own_entities.extend([ram, retreat]);
    let withdrawal = SimCommand::SetStance {
        player_id: 0,
        queued: None,
        entity_ids: vec![70002],
        stance: CombatStance::NoAttack,
    };
    let reserved = guard::withdrawals(&view, &[withdrawal]);
    let mut orders = Orders::default();
    let march = |view: &PlayerView, orders: &mut Orders| {
        let groups = groups::collect(view, false, &reserved);
        let mut result = Tactical::default();
        let mut previous = std::mem::take(&mut orders.issued);
        assert!(orders.converge(view, &groups, 1, &mut result, &mut previous));
        assert!(!result.claimed.contains(&70002));
        result.commands
    };
    assert!(matches!(
        march(&view, &mut orders).as_slice(),
        [SimCommand::AttackMove { entity_ids: screen, .. },
         SimCommand::AttackTarget { entity_ids: siege, target_entity_id: 71001, .. }]
            if screen == &[id] && siege == &[70001]
    ));
    view.own_entities[0].x = 7500;
    assert!(matches!(
        march(&view, &mut orders).as_slice(),
        [SimCommand::AttackTarget { entity_ids, target_entity_id: 71001, .. }]
            if entity_ids == &[id]
    ));
}

#[test]
fn the_lost_town_is_a_waypoint_not_a_target_and_a_truce_cancels_it() {
    let mut view = super::super::objective_tests::district_scene()
        .world()
        .player_view(0)
        .unwrap();
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    let mut town = view.own_entities[0].clone();
    town.def_id = "town_center".into();
    town.owner_id = 1;
    town.id = 70001;
    let at = point(&town);
    let from = point(&view.own_entities[0]);
    view.visible_enemies = vec![town.clone()];
    let mut orders = Orders::default();
    assert_eq!(orders.capital(&view, 1, &from), Some(Task::Raid(town.id)));
    view.visible_enemies.clear();
    let visible = view.fog.clone();
    view.fog = vec![1; visible.len()].into();
    assert_eq!(orders.capital(&view, 1, &from), Some(Task::Advance(at)));
    view.fog = visible;
    assert_eq!(orders.capital(&view, 1, &from), None);
    view.visible_enemies.push(town);
    assert!(orders.capital(&view, 1, &from).is_some());
    view.treaty_remaining_ticks = 20;
    assert!(orders.capital(&view, 1, &from).is_none());
    assert!(orders.sighting.is_none());
}
