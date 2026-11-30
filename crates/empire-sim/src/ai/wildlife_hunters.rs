use super::{
    Shelter, Sighting, Unit, WildlifeOrders, attack, distance_sq, position, primary_weapon, square,
};
use crate::ai::{
    OrderBudget, TacticalFrame, age_rank, economic_policy::matches as matches_modifier,
};
use empire_contracts::generated::{EntityDef, EntityKind, SimCommand, StatModifierOp, TechDef};

impl WildlifeOrders {
    pub(super) fn protect_hunters(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        boars: &[Sighting<'_>],
    ) {
        let now = frame.view.tick;
        let player_id = frame.view.player_id;
        if let Some(shelter) = &self.shelter {
            let home = frame.own.items().iter().find(|u| u.id == shelter.host);
            if let Some(host) = home {
                if !boars.iter().any(|p| p.unit.id == shelter.target) || now - shelter.since >= 420
                {
                    let nearby = frame.enemies.any(&position(host), 7000, |u| {
                        u.owner_id != -1 && distance_sq(u, host) < square(7000)
                    });
                    if !nearby
                        && budget.issue(
                            SimCommand::Ungarrison {
                                player_id,
                                queued: None,
                                building_id: host.id,
                                target: None,
                            },
                            None,
                        )
                    {
                        self.shelter = None;
                    }
                } else {
                    budget.hold(&shelter.crew);
                }
            } else {
                self.shelter = None;
            }
        }
        let Some(hunt) = self.hunt.as_ref().filter(|h| !h.workers.is_empty()) else {
            return;
        };
        let Some(prey) = boars
            .iter()
            .map(|p| p.unit)
            .find(|p| p.id == hunt.target && p.hp < p.max_hp)
        else {
            return;
        };
        let wounded: Vec<_> = frame
            .workers
            .iter()
            .copied()
            .filter(|w| hunt.workers.contains(&w.id) && budget.available(w.id) && w.hp < w.max_hp)
            .collect();
        if wounded.is_empty() {
            return;
        }
        let host = frame.own.nearest(
            &position(prey),
            Some(10_000),
            |host| {
                host.is_complete
                    && self.shelter.as_ref().is_none_or(|s| s.host == host.id)
                    && frame.safe_leg(&position(prey), &position(host))
                    && frame
                        .definition(host)
                        .filter(|d| d.kind == EntityKind::Building)
                        .and_then(|d| d.garrison.as_ref())
                        .is_some_and(|g| {
                            wounded.iter().all(|w| {
                                frame.definition(w).is_some_and(|d| {
                                    d.tags.iter().any(|tag| g.allowed_tags.contains(tag))
                                })
                            })
                        })
            },
            |a, b| a.id < b.id,
        );
        let Some(host) = host else { return };
        let ids: Vec<_> = wounded.iter().map(|u| u.id).collect();
        if budget.issue(
            SimCommand::Garrison {
                player_id,
                queued: None,
                entity_ids: ids.clone(),
                building_id: host.id,
            },
            None,
        ) {
            let shelter = self.shelter.get_or_insert_with(|| Shelter {
                target: prey.id,
                host: host.id,
                crew: Vec::new(),
                since: now,
            });
            for id in ids {
                if !shelter.crew.contains(&id) {
                    shelter.crew.push(id);
                }
            }
        }
    }

    pub(super) fn cover_from_forts(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        target: &Unit,
        radius: i32,
    ) -> bool {
        let tick = frame.view.tick;
        let mut covered = false;
        for &fort in frame.own.items() {
            let Some(weapon) = frame
                .definition(fort)
                .filter(|d| d.kind == EntityKind::Building && fort.is_complete)
                .and_then(primary_weapon)
                .filter(|w| w.projectile_speed_milli_per_tick > 0)
            else {
                continue;
            };
            let reach = weapon.max_range_milli + radius;
            let distance = distance_sq(fort, target);
            if distance > square(reach + 900) {
                continue;
            }
            covered = true;
            if distance > square(reach) {
                continue;
            }
            if budget.available(fort.id)
                && !self.fire_support.is_some_and(|(host, t, at)| {
                    host == fort.id && t == target.id && tick - at < 2 * weapon.reload_ticks as u32
                })
                && attack(frame, budget, vec![fort.id], target.id)
            {
                self.fire_support = Some((fort.id, target.id, tick));
            }
            break;
        }
        covered
    }
}

pub(super) fn protected_hunter(
    frame: &TacticalFrame<'_>,
    worker: &Unit,
    techs: &[TechDef],
) -> bool {
    let Some(def) = frame.definition(worker) else {
        return false;
    };
    let armor = |d: Option<&EntityDef>| {
        d.and_then(|d| d.health.as_ref()?.armor_by_class.get("melee"))
            .copied()
            .unwrap_or(0)
    };
    if armor(Some(def)) <= armor(frame.enemy_definition(worker)) {
        return false;
    }
    let age = age_rank(frame.view.age);
    techs
        .iter()
        .filter(|tech| frame.view.researched_tech_ids.contains(&tech.id))
        .flat_map(|tech| &tech.modifiers)
        .any(|m| {
            let value = m.value.to_bits();
            let baseline = if m.op == StatModifierOp::Mul {
                1.0_f64.to_bits()
            } else {
                0
            };
            m.stat == "health.armorByClass.melee"
                && value >> 63 == 0
                && value > baseline
                && matches_modifier(def, m)
                && m.condition.as_ref().is_none_or(|c| {
                    c.min_age.is_none_or(|min| age >= age_rank(min))
                        && c.max_age.is_none_or(|max| age <= age_rank(max))
                        && c.requires_tech
                            .as_ref()
                            .is_none_or(|tech| frame.view.researched_tech_ids.contains(tech))
                })
        })
}
