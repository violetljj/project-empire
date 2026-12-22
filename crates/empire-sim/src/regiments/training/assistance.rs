//! Explain the normal reinforcement quote to its owner. A missing quote
//! does not entitle a client to read an unobserved region or path.
use super::{Regiments, ResourceBundle, World, dist_sq_big_int, refill_site};
use crate::engine::PlayerView;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RefillBlock {
    Unavailable,
    Refit,
    Population,
    Arms,
    Stock,
    Livestock,
    Camp,
    CheckFlag,
    Occupation,
    Outside,
    Scattered,
    Sheltered,
    NoSpace,
}

#[derive(Clone, Debug, PartialEq)]
pub struct ReinforcementHint {
    pub camp: Option<u32>,
    pub blocked: Option<RefillBlock>,
    /// Actual count and bill for this tick, not the cost of a full company.
    pub count: usize,
    pub cost: Option<ResourceBundle>,
}

impl Regiments {
    pub fn reinforcement_hint(
        &self,
        w: &World,
        seat: &PlayerView,
        id: u32,
    ) -> Option<ReinforcementHint> {
        use RefillBlock as Block;
        let group = self.groups.get(&id)?;
        if seat.tick != w.tick || group.owner != seat.player_id {
            return None;
        }
        let reason = match self.recruit_plan(w, seat.player_id, id) {
            Ok(plan) => {
                return Some(ReinforcementHint {
                    camp: Some(plan.camp),
                    blocked: None,
                    count: plan.tiles.len(),
                    cost: Some(plan.cost),
                });
            }
            Err(Block::Unavailable) => return None,
            Err(why) => why,
        };
        let controlled_only = w
            .territory
            .as_ref()
            .is_some_and(|t| t.occupation_rules().reinforce_owned_region_only);
        let at = group.center(w)?;
        let mut nearest = None;
        let radius = i128::from(self.rules.reinforce_radius_milli).pow(2);
        let mut at_disputed_camp = false;
        let mut unknown = false;
        let mut disputed = false;
        for camp in seat
            .own_entities
            .iter()
            .filter(|e| e.hp > 0 && e.is_complete)
        {
            let Some(def) = seat.resolved_defs.get(&camp.def_id) else {
                continue;
            };
            if !refill_site(&self.rules, def, &group.def_id) {
                continue;
            }
            if controlled_only {
                let region = seat
                    .known_region_id_at(camp.x.div_euclid(1000), camp.y.div_euclid(1000))
                    .and_then(|id| seat.regions.as_ref()?.iter().find(|r| r.id == id));
                let Some(flag) = region.filter(|r| r.capture.is_some()) else {
                    unknown = true;
                    continue;
                };
                if flag.owner_player_id != Some(seat.player_id)
                    || flag.controller_player_id != Some(seat.player_id)
                {
                    disputed = true;
                    // Explain why this *visible* barracks cannot supply the
                    // company, even when a second, legal one is far away.
                    if reason == Block::Camp
                        && dist_sq_big_int(at.x, at.y, camp.x, camp.y) <= radius
                        && w.entities
                            .get(camp.id)
                            .is_some_and(|e| super::at_camp(group, w, e, radius))
                    {
                        at_disputed_camp = true;
                    }
                    continue;
                }
            }
            let candidate = (dist_sq_big_int(at.x, at.y, camp.x, camp.y), camp.id);
            if nearest.is_none_or(|old| candidate < old) {
                nearest = Some(candidate);
            }
        }
        let blocked = match nearest {
            _ if reason != Block::Camp => reason,
            Some(_) if group.living(w).any(|e| e.garrisoned_in_id.is_some()) => Block::Sheltered,
            _ if at_disputed_camp && nearest.is_none_or(|(d, _)| d > radius) => Block::Occupation,
            Some((distance, _)) if distance > radius => Block::Outside,
            Some((_, camp)) => {
                if super::at_camp(group, w, w.entities.get(camp)?, radius) {
                    Block::NoSpace
                } else {
                    Block::Scattered
                }
            }
            None if unknown => Block::CheckFlag,
            None if disputed => Block::Occupation,
            None => Block::Camp,
        };
        Some(ReinforcementHint {
            camp: nearest.map(|(_, id)| id),
            blocked: Some(blocked),
            count: 0,
            cost: None,
        })
    }
}

#[cfg(test)]
#[test]
fn quotes_keep_the_real_bill_and_explain_room_stock_scattering_and_ownership() {
    use crate::{engine::Engine, regiments::tests::barracks_fixture_for};
    use empire_contracts::generated::SimCommand;
    let (mut engine, site) = barracks_fixture_for(|_| {});
    engine.world_mut().flags.instant_build = true;
    engine.step(&[SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: site,
        unit_def_id: "spearman".into(),
        count: 1,
    }]);
    let group = engine.player_view(0).unwrap().regiments[0].clone();
    let id = group.id as u32;
    let quote = |engine: &Engine| {
        let seat = engine.player_view(0).unwrap();
        let world = engine.world();
        let army = world.regiments.as_ref().unwrap();
        let hint = army.reinforcement_hint(world, &seat, id).unwrap();
        assert_eq!(hint.cost, army.reinforce_cost(world, 0, id));
        let mut other = seat;
        other.player_id = 1;
        assert!(army.reinforcement_hint(world, &other, id).is_none());
        hint
    };
    engine.step(&[SimCommand::DebugKillEntities {
        player_id: 0,
        queued: None,
        entity_ids: group.members[..2].iter().map(|&x| x as u32).collect(),
    }]);
    let ready = quote(&engine);
    assert_eq!(
        (ready.camp, ready.count, ready.blocked),
        (Some(site), 2, None)
    );
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    let (cap, food) = (player.population_cap, player.resources.food);
    player.population_cap = player.population;
    assert_eq!(quote(&engine).blocked, Some(RefillBlock::Population));
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    player.population_cap = cap;
    player.resources.food = 0;
    assert_eq!(quote(&engine).blocked, Some(RefillBlock::Stock));
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .resources
        .food = food;
    let away = group.members[3] as u32;
    let x = engine.world().entities.get(away).unwrap().x;
    let radius = engine
        .world()
        .regiments
        .as_ref()
        .unwrap()
        .rules
        .reinforce_radius_milli;
    engine.world_mut().entities.get_mut(away).unwrap().x += radius * 2;
    let split = quote(&engine);
    assert_eq!(split.blocked, Some(RefillBlock::Scattered));
    assert_eq!(split.camp, Some(site));
    engine.world_mut().entities.get_mut(away).unwrap().x = x;
    let price = quote(&engine).cost.unwrap();
    engine.step(&[SimCommand::Reinforce {
        player_id: 0,
        queued: None,
        regiment_id: group.id,
    }]);
    assert_eq!(engine.world().players[&0].resources.food, food - price.food);
    assert_eq!(engine.player_view(0).unwrap().regiments[0].members.len(), 8);
}
