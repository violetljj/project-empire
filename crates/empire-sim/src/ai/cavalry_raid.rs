use crate::ai::{
    MarchOrder, OrderBudget, Posture, ScoutMemory, TacticalFrame, UnitMicro,
    battlefield::{distance_sq, square},
    has_tag,
    scout_memory::position,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{dist_milli, dist_sq_big_int, normalize_milli};
use empire_contracts::generated::{EntityActionState, FormationType, Vec2i};

struct Obstacle {
    at: Vec2i,
    radius: i32,
}

impl Obstacle {
    fn contains(&self, to: &Vec2i) -> bool {
        dist_sq_big_int(to.x, to.y, self.at.x, self.at.y) < square(self.radius)
    }
    fn clips(&self, from: &Vec2i, to: &Vec2i) -> bool {
        let dx = i128::from(to.x - from.x);
        let dy = i128::from(to.y - from.y);
        let dot = i128::from(self.at.x - from.x) * dx + i128::from(self.at.y - from.y) * dy;
        if dot <= 0 && self.contains(from) {
            return false;
        }
        let along = (1000 * dot / (dx * dx + dy * dy).max(1)).clamp(0, 1000);
        self.contains(&Vec2i {
            x: from.x + (dx * along / 1000) as i32,
            y: from.y + (dy * along / 1000) as i32,
        })
    }
}

fn next_leg(
    frame: &TacticalFrame<'_>,
    from: &Vec2i,
    to: &Vec2i,
    blocks: &[Obstacle],
) -> Option<(Vec2i, bool)> {
    let clear = |a: &Vec2i, b: &Vec2i| {
        frame.safe_leg(a, b) && !blocks.iter().any(|block| block.clips(a, b))
    };
    if clear(from, to) {
        return Some((to.clone(), true));
    }
    let crossed = blocks.iter().filter(|b| b.clips(from, to));
    if crossed.clone().any(|b| b.contains(to)) {
        return None;
    }
    let heading = normalize_milli(to.x - from.x, to.y - from.y);
    let mut best = None;
    for block in crossed {
        for extra in [1800, 4200, 7400] {
            for sign in [-1, 1] {
                let width = (block.radius + extra) * sign;
                let p = Vec2i {
                    x: block.at.x - heading.1 * width / 1000,
                    y: block.at.y + heading.0 * width / 1000,
                };
                if !(500..=frame.view.map_width * 1000 - 500).contains(&p.x)
                    || !(500..=frame.view.map_height * 1000 - 500).contains(&p.y)
                    || !clear(from, &p)
                    || !clear(&p, to)
                {
                    continue;
                }
                let len = dist_milli(from.x, from.y, p.x, p.y) + dist_milli(p.x, p.y, to.x, to.y);
                if best.as_ref().is_none_or(|(l, _)| len < *l) {
                    best = Some((len, p));
                }
            }
        }
    }
    best.map(|(_, p)| (p, false))
}

pub(super) fn order(
    frame: &TacticalFrame<'_>,
    memory: &ScoutMemory,
    budget: &mut OrderBudget<'_>,
    orders: &mut UnitMicro,
    posture: Posture,
) {
    if posture == Posture::Defend || frame.profile.is_none_or(|p| p.raid_harass_weight < 70) {
        return;
    }
    let mut prey: Vec<_> = memory
        .campaign_contacts()
        .filter(|s| {
            !s.vacated
                && frame.view.tick - s.last_seen_tick < 360
                && frame
                    .enemy_definition(&s.entity)
                    .is_some_and(|d| d.gatherer.is_some() || has_tag(d, "trade"))
        })
        .map(|s| &s.entity)
        .collect();
    if prey.is_empty() {
        return;
    }
    let riders: Vec<_> = frame
        .army
        .iter()
        .copied()
        .filter(|u| {
            frame.definition(u).is_some_and(|d| has_tag(d, "cavalry"))
                && budget.available(u.id)
                && u.hp * 3 >= u.max_hp * 2
                && u.action != EntityActionState::Building
        })
        .collect();
    let minimum = if frame.workers.is_empty() { 2 } else { 4 };
    if riders.len() < minimum {
        return;
    }
    let mut blocks: Vec<_> = frame
        .forts
        .forts()
        .iter()
        .map(|f| Obstacle {
            at: f.position.clone(),
            radius: f.radius,
        })
        .collect();
    for s in memory.contacts().filter(|s| !s.vacated) {
        if let Some(d) = frame
            .enemy_definition(&s.entity)
            .filter(|d| has_tag(d, "wall"))
        {
            blocks.push(Obstacle {
                at: position(&s.entity),
                radius: 800
                    + 700
                        * d.footprint
                            .tiles_x
                            .unwrap_or(1)
                            .max(d.footprint.tiles_y.unwrap_or(1)),
            });
        }
    }
    blocks.extend(
        frame
            .view
            .visible_enemies
            .iter()
            .filter(|e| {
                frame
                    .enemy_definition(e)
                    .is_some_and(|d| has_tag(d, "anti_cavalry"))
            })
            .map(|e| Obstacle {
                at: position(e),
                radius: 3000,
            }),
    );
    let near = |a: &Unit, b: &Unit| (distance_sq(a, b), b.id);
    prey.sort_by_key(|u| near(riders[0], u));
    for target in prey {
        let lead = riders
            .iter()
            .min_by_key(|u| near(target, u))
            .expect("at least two riders");
        let Some((point, direct)) = next_leg(frame, &position(lead), &position(target), &blocks)
        else {
            continue;
        };
        let mut squad: Vec<_> = riders
            .iter()
            .copied()
            .filter(|u| {
                distance_sq(u, lead) <= square(4500)
                    && frame.safe_leg(&position(u), &point)
                    && !blocks.iter().any(|b| b.clips(&position(u), &point))
            })
            .collect();
        squad.sort_by_key(|u| near(lead, u));
        squad.truncate(5);
        if squad.len() < minimum {
            continue;
        }
        if direct
            && distance_sq(lead, target) <= square(8200)
            && let Some(seen) = frame
                .view
                .visible_enemies
                .iter()
                .find(|u| u.id == target.id)
        {
            orders.focus(frame, budget, &squad, seen);
        } else {
            let key = format!(
                "raid-route-{}-{}",
                target.id,
                if direct { "approach" } else { "bypass" }
            );
            orders.move_units(
                frame,
                budget,
                &squad,
                MarchOrder {
                    key: &key,
                    target: &point,
                    assault: false,
                    formation: FormationType::Flank,
                    interval: 60,
                },
            );
        }
        budget.hold(&squad.iter().map(|u| u.id).collect::<Vec<_>>());
        return;
    }
}
