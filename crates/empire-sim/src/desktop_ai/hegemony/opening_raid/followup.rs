//! A sighting is a place to look again, never an order to hit an unseen ID.
//! Unlike the opening scout, this patrol yields to every field assignment.
use super::super::objectives::{capture, land_near};
use super::*;

const MEMORY: u32 = 8 * 60 * SIM_TPS;
const SORTIE: u32 = 70 * SIM_TPS;

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Trail {
    owner: i32,
    at: Vec2i,
    seen: u32,
    pub(super) riders: BTreeSet<u32>,
    until: u32,
    retry: u32,
    strike: Option<u32>,
}

impl Trail {
    pub(super) fn sighting(
        view: &PlayerView,
        rule: &PlunderMechanic,
        site: &VisibleEntityView,
    ) -> Option<Self> {
        if site.owner_id < 0
            || !rule.rewards.iter().any(|r| {
                r.trigger == PlunderMechanicRewardsTrigger::RaidResource
                    && r.amount > 0
                    && r.target_def_ids.contains(&site.def_id)
            })
        {
            return None;
        }
        Some(Self {
            owner: site.owner_id,
            at: point(site),
            seen: view.tick,
            riders: BTreeSet::new(),
            until: 0,
            retry: 0,
            strike: None,
        })
    }

    // This is a waypoint, not permission to hit an actor through the fog.
    // If the place was checked, do not keep a dead site on the itinerary.
    pub(super) fn revisit(&mut self, view: &PlayerView, at: &Vec2i) -> Option<Vec2i> {
        let (x, y) = scout::tile(&self.at);
        if view.tick < self.retry
            || view.tick.saturating_sub(self.seen) >= MEMORY
            || view.treaty_remaining_ticks > 0
            || !self.enemy(view)
            || view.is_visible(x, y)
            || distance(at, &self.at) <= 6_000_i64.pow(2)
        {
            return None;
        }
        self.retry = view.tick.saturating_add(SORTIE);
        Some(land_near(view, &approach(at, &self.at, 4_000), false))
    }

    fn stand_down(&mut self, tick: u32) {
        self.riders.clear();
        self.strike = None;
        self.retry = tick.saturating_add(45 * SIM_TPS);
    }

    fn assemble(&mut self, view: &PlayerView, withdrawing: &BTreeSet<u32>, orders: &[SimCommand]) {
        let mut reserve = 0;
        for actor in &view.own_entities {
            if !soldier(view, actor)
                || withdrawing.contains(&actor.id)
                || tagged(view, &actor.def_id, "siege")
            {
                continue;
            }
            if self.riders.len() < MAX_RAIDERS
                && actor.action == EntityActionState::Idle
                && free_archer(view, actor)
                && !view
                    .regions
                    .iter()
                    .flatten()
                    .any(|r| distance(&capture(r), &point(actor)) <= 3_000_i64.pow(2))
            {
                self.riders.insert(actor.id);
                if !orders.iter().any(|cmd| army::conflicts(cmd, &self.riders)) {
                    continue;
                }
                self.riders.remove(&actor.id);
            }
            reserve += 1;
        }
        // A defensive company and the contested flags come first. Do not
        // substitute the last scouts, villagers or a regiment when short.
        if reserve < MAX_RAIDERS {
            self.riders.clear();
        }
        self.until = view.tick.saturating_add(SORTIE);
        self.retry = view.tick.saturating_add(RAID_REVIEW_TICKS);
    }

    fn enemy(&self, view: &PlayerView) -> bool {
        view.other_players.iter().any(|seat| {
            seat.player_id == self.owner
                && seat.team != view.team
                && !seat.has_truce
                && !seat.defeated
                && seat.our_stance == DiplomaticStance::Enemy
        }) && !view.mutually_allied(self.owner)
    }
}

fn free_archer(view: &PlayerView, rider: &VisibleEntityView) -> bool {
    rider.regiment_id.is_none()
        && rider.guard_target_id.is_none()
        && !rider.queued_waypoints
        && !matches!(
            rider.stance,
            CombatStance::NoAttack | CombatStance::StandGround
        )
        && tagged(view, &rider.def_id, "cavalry")
        && tagged(view, &rider.def_id, "ranged")
}

// Stop on the near side of a remembered worksite. Mounted bows can shoot
// an outer field even when a melee attack would run under the town's guns.
fn approach(from: &Vec2i, to: &Vec2i, reach: i32) -> Vec2i {
    let range = distance(from, to).isqrt().max(1);
    let offset = |d: i32| (i64::from(d) * range.min(i64::from(reach)) / range) as i32;
    Vec2i {
        x: to.x + offset(from.x - to.x),
        y: to.y + offset(from.y - to.y),
    }
}

impl OpeningRaid {
    pub(super) fn follow_up(
        &mut self,
        view: &PlayerView,
        economy_beat: bool,
        withdrawing: &BTreeSet<u32>,
        orders: &mut Vec<SimCommand>,
    ) {
        let Some(trail) = &mut self.trail else { return };
        if !view.military_delegated
            || view.overlord_id.is_some()
            || view.tick.saturating_sub(trail.seen) >= MEMORY
            || view.age == AgeId::Imperial
        {
            self.trail = None;
            return;
        }
        let starting = trail.riders.is_empty();
        if starting && (!economy_beat || view.tick < trail.retry) {
            return;
        }
        if view.treaty_remaining_ticks > 0
            // Only spare riders sortie. A distant territorial timer can
            // still accommodate the ride and return; a tight race cannot.
            || view.hegemony_countdowns.iter().any(|clock|{
                clock.economy.is_some()
                    || clock.diplomacy.is_some_and(|time|time <= (2*SORTIE) as i32)
            })
            || !trail.enemy(view)
            || !trail.riders.is_disjoint(withdrawing)
            || !starting
                && (view.tick >= trail.until
                    || orders.iter().any(|cmd| army::conflicts(cmd, &trail.riders)))
            || army::threatened_town(view).is_some()
        {
            if !starting {
                trail.stand_down(view.tick);
            }
            return;
        }
        if !economy_beat {
            return;
        }
        let Some(rule) = view
            .desktop_city
            .as_ref()
            .and_then(|city| city.plunder_gap())
        else {
            if !starting {
                trail.stand_down(view.tick);
            }
            return;
        };
        let find = |id: &u32| {
            view.own_entities
                .binary_search_by_key(id, |e| e.id)
                .ok()
                .map(|i| &view.own_entities[i])
        };
        if starting {
            trail.assemble(view, withdrawing, orders);
            if trail.riders.is_empty() {
                return;
            }
        } else {
            // No replacement from home mid-sortie. A captured, dead or
            // reassigned rider must not appear in the next attack order.
            trail.riders.retain(|id| {
                find(id).is_some_and(|actor| soldier(view, actor) && free_archer(view, actor))
            });
        }
        let Some(lead) = trail.riders.first().and_then(find) else {
            trail.stand_down(view.tick);
            return;
        };
        let at = point(lead);
        let reach = view.resolved_defs[&lead.def_id]
            .combat
            .as_ref()
            .and_then(|c| c.weapons.first())
            .map_or(0, |w| w.max_range_milli);
        let covered = |site: &Vec2i| {
            let firing = approach(&at, site, reach);
            view.visible_enemies.iter().any(|e| {
                let Some(def) = view.resolved_defs.get(&e.def_id) else {
                    return false;
                };
                e.hp > 0
                    && e.is_complete
                    && def.kind == EntityKind::Building
                    && def.combat.as_ref().is_some_and(|combat| {
                        combat.weapons.iter().any(|w| {
                            distance(&point(e), &firing)
                                <= i64::from(w.max_range_milli + 1500).pow(2)
                        })
                    })
            })
        };
        let sighting = raid_target(view, rule, lead, false, covered, None)
            .filter(|e| e.owner_id == trail.owner && !covered(&point(e)));
        if let Some(target) = sighting.filter(|e| distance(&at, &point(e)) <= 10_000_i64.pow(2)) {
            if trail.strike != Some(target.id) {
                trail.strike = Some(target.id);
                orders.push(SimCommand::AttackTarget {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: trail.riders.iter().copied().collect(),
                    target_entity_id: target.id,
                });
            }
            return;
        }
        let (x, y) = scout::tile(&trail.at);
        if trail.strike.is_some() || view.is_visible(x, y) && sighting.is_none() {
            // The destination was checked, captured or fortified. Do not
            // keep sending fresh patrols on the strength of a stale report.
            self.trail = None;
        } else if starting {
            let target = land_near(view, &approach(&at, &trail.at, 5500), false);
            orders.push(SimCommand::Move {
                player_id: view.player_id,
                queued: None,
                entity_ids: trail.riders.iter().copied().collect(),
                target,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        }
    }
}
