use super::*;
use empire_contracts::generated::EntityActionState as Action;

impl CombinedArms {
    pub fn engage<'a>(
        &self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        commands: &mut UnitMicro,
        group: &[&'a Unit],
        targets: &[&'a Unit],
        defending: bool,
    ) {
        let available: Vec<_> = group
            .iter()
            .copied()
            .filter(|u| {
                budget.available(u.id) && frame.definition(u).and_then(primary_weapon).is_some()
            })
            .collect();
        let enemies: Vec<_> = targets
            .iter()
            .copied()
            .filter(|u| u.hp > 0 && frame.enemy_definition(u).is_some())
            .collect();
        if available.is_empty() || enemies.is_empty() {
            return;
        }
        let (mut bows, mut cavalry, mut infantry) = (Vec::new(), Vec::new(), Vec::new());
        for &unit in &available {
            if let Some(def) = frame.definition(unit) {
                if ranged(def) {
                    bows.push(unit);
                } else if mobile(def) {
                    cavalry.push(unit);
                } else {
                    infantry.push(unit);
                }
            }
        }
        let mut shots: Vec<(&Unit, Vec<&Unit>)> = Vec::new();
        let mut indexes = BTreeMap::new();
        let mut assign = |unit: &'a Unit, target: &'a Unit| {
            let at = *indexes.entry(target.id).or_insert_with(|| {
                let at = shots.len();
                shots.push((target, Vec::new()));
                at
            });
            shots[at].1.push(unit);
        };
        let line = center(if bows.is_empty() { &available } else { &bows });
        let line_distances: BTreeMap<_, _> = enemies
            .iter()
            .map(|e| (e.id, distance_from(&line, e)))
            .collect();
        let mut guard = Vec::new();
        let mut contacts = BTreeMap::new();
        for unit in infantry {
            let spear = frame
                .definition(unit)
                .is_some_and(|d| has_tag(d, "anti_cavalry"));
            let mark = best(&enemies, |e| {
                let def = frame.enemy_definition(e)?;
                let fighters = contacts.get(&e.id).copied().unwrap_or(0);
                let capacity = if def.kind == EntityKind::Building {
                    4 * i64::from(def.footprint.tiles_x.unwrap_or(2))
                } else {
                    3
                };
                if fighters >= capacity {
                    return None;
                }
                let closing = def.kind == EntityKind::Unit
                    && primary_weapon(def).is_some()
                    && !ranged(def)
                    && def.gatherer.is_none();
                let guarded = line_distances[&e.id];
                if !bows.is_empty() && !closing && guarded > 4600 {
                    return None;
                }
                let bonus =
                    if closing { 8000 } else { 0 } + if spear && mobile(def) { 8500 } else { 0 };
                Some(bonus - guarded / 2 - distance(unit, e) - 600 * fighters)
            });
            if let Some(mark) = mark {
                assign(unit, mark);
                *contacts.entry(mark.id).or_insert(0) += 1;
            } else {
                guard.push(unit);
            }
        }
        if !guard.is_empty()
            && let Some(threat) = nearest(&enemies, &line)
        {
            let dir = normalize_milli(threat.x - line.x, threat.y - line.y);
            let point = bounded(frame, line.x + dir.0 * 2, line.y + dir.1 * 2);
            let moving: Vec<_> = guard
                .into_iter()
                .filter(|u| {
                    distance_to_point(u, &point) > square(1400) || u.action == Action::Attacking
                })
                .collect();
            if !moving.is_empty() && frame.safe_leg(&center(&moving), &point) {
                commands.move_units(
                    frame,
                    budget,
                    &moving,
                    order(
                        &format!("screen-{}", threat.id),
                        &point,
                        FormationType::Line,
                        80,
                    ),
                );
            }
        }
        let mut remaining: BTreeMap<_, _> =
            enemies.iter().map(|e| (e.id, i64::from(e.hp))).collect();
        bows.sort_by_cached_key(|u| {
            let weapon = frame.definition(u).and_then(primary_weapon);
            let mark = nearest(&enemies, &position(u));
            let arrival = weapon.zip(mark).map_or(0, |(w, e)| {
                (distance(u, e) - i64::from(w.max_range_milli)).max(0)
            });
            (arrival, u.id)
        });
        let mut reserve = Vec::new();
        let mut bursts = BTreeMap::new();
        for unit in bows {
            let Some(own) = frame.definition(unit) else {
                continue;
            };
            let Some(weapon) = primary_weapon(own) else {
                continue;
            };
            let mark = best(&enemies, |e| {
                if remaining[&e.id] <= 0 {
                    return None;
                }
                let def = frame.enemy_definition(e)?;
                let dist = distance(unit, e);
                let outside = (dist
                    - i64::from(weapon.max_range_milli)
                    - i64::from(def.footprint.radius_milli.unwrap_or(350)))
                .max(0);
                let damage = if frame.rules.micro_depth >= 2 {
                    cached_burst(&mut bursts, own, def).min(25)
                } else {
                    0
                };
                let wounded =
                    (i64::from(e.max_hp) - i64::from(e.hp)) * 2000 / i64::from(e.max_hp.max(1));
                Some(
                    soft(def) * 1300
                        + if def.kind == EntityKind::Unit {
                            3000
                        } else {
                            0
                        }
                        + damage * 130
                        + wounded
                        - dist / 3
                        - 3 * outside,
                )
            });
            if let Some(mark) = mark {
                assign(unit, mark);
                if let Some(def) = frame.enemy_definition(mark)
                    && let Some(hp) = remaining.get_mut(&mark.id)
                {
                    *hp -= cached_burst(&mut bursts, own, def);
                }
            } else {
                reserve.push(unit);
            }
        }
        for (mark, squad) in shots {
            commands.focus(frame, budget, &squad, mark);
        }
        if !cavalry.is_empty() {
            flank(frame, budget, commands, &cavalry, &enemies, defending);
        }
        if !reserve.is_empty() {
            let rear = center(&reserve);
            if let Some(foe) = nearest(&enemies, &rear) {
                let range = reserve
                    .iter()
                    .filter_map(|u| frame.definition(u).and_then(primary_weapon))
                    .map(|w| w.max_range_milli)
                    .min()
                    .unwrap_or(0);
                let dir = direction_from(&rear, &position(foe));
                let toward = bounded(
                    frame,
                    foe.x + dir.0 * range / 1000,
                    foe.y + dir.1 * range / 1000,
                );
                let point = if frame.safe_leg(&rear, &toward) {
                    &toward
                } else {
                    &rear
                };
                commands.move_units(
                    frame,
                    budget,
                    &reserve,
                    order(
                        &format!("reserve-{}", foe.id),
                        point,
                        FormationType::Line,
                        72,
                    ),
                );
            }
        }
    }
}

fn flank(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    commands: &mut UnitMicro,
    cavalry: &[&Unit],
    foes: &[&Unit],
    defending: bool,
) {
    let from = center(cavalry);
    let spears: Vec<_> = foes
        .iter()
        .copied()
        .filter(|u| {
            frame
                .enemy_definition(u)
                .is_some_and(|def| has_tag(def, "anti_cavalry"))
        })
        .collect();
    let spear_ids: BTreeSet<_> = spears.iter().map(|s| s.id).collect();
    let Some(mark) = best(foes, |enemy| {
        let rank = soft(frame.enemy_definition(enemy)?);
        let exposed = !frame
            .enemies
            .any(&position(enemy), 2000, |s| spear_ids.contains(&s.id));
        Some(
            if rank > 0 { 14_000 + rank * 1200 } else { 0 }
                + if rank > 0 && exposed { 15_000 } else { 0 }
                - if spear_ids.contains(&enemy.id) {
                    8000
                } else {
                    0
                }
                - distance_from(&from, enemy),
        )
    }) else {
        return;
    };
    let mark_point = position(mark);
    if clears_spears(&from, &mark_point, &spears) && frame.safe_leg(&from, &mark_point) {
        commands.focus(frame, budget, cavalry, mark);
        return;
    }
    let Some(screen) = spears
        .iter()
        .copied()
        .filter(|&s| !clears_spears(&from, &mark_point, &[s]))
        .min_by_key(|s| (distance_to_point(s, &from), s.id))
    else {
        return;
    };
    let dir = normalize_milli(mark.x - from.x, mark.y - from.y);
    let mut goal = None;
    for sign in [-1, 1] {
        for width in [3, 5] {
            let point = bounded(
                frame,
                screen.x - sign * dir.1 * width,
                screen.y + sign * dir.0 * width,
            );
            if !clears_spears(&from, &point, &spears)
                || !clears_spears(&point, &mark_point, &spears)
                || !frame.safe_leg(&from, &point)
                || !frame.safe_leg(&point, &mark_point)
                || defending
                    && frame
                        .home
                        .is_some_and(|home| distance_to_point(home, &point) > square(10_000))
            {
                continue;
            }
            let price = dist_milli(from.x, from.y, point.x, point.y) + distance_from(&point, mark);
            if goal.as_ref().is_none_or(|(cost, _)| price < *cost) {
                goal = Some((price, point));
            }
        }
    }
    if let Some((_, point)) = goal {
        let key = format!("flank-{}-{}", mark.id, screen.id);
        commands.move_units(
            frame,
            budget,
            cavalry,
            order(&key, &point, FormationType::Flank, 52),
        );
    } else {
        let away = direction_from(&from, &position(screen));
        let rally = bounded(frame, screen.x + away.0 * 3, screen.y + away.1 * 3);
        if frame.safe_leg(&from, &rally) {
            commands.move_units(
                frame,
                budget,
                cavalry,
                order(
                    &format!("wait-screen-{}", screen.id),
                    &rally,
                    FormationType::Line,
                    80,
                ),
            );
        }
    }
}

fn clears_spears(from: &Vec2i, to: &Vec2i, spears: &[&Unit]) -> bool {
    let (dx, dy) = (
        i128::from(to.x) - i128::from(from.x),
        i128::from(to.y) - i128::from(from.y),
    );
    let length = (dx * dx + dy * dy).max(1);
    spears.iter().all(|s| {
        let (sx, sy) = (
            i128::from(s.x) - i128::from(from.x),
            i128::from(s.y) - i128::from(from.y),
        );
        let dot = sx * dx + sy * dy;
        if dot <= 0 {
            return true;
        }
        let along = (dot * 1000 / length).min(1000);
        let (x, y) = (dx * along / 1000 - sx, dy * along / 1000 - sy);
        x * x + y * y >= square(2100)
    })
}

fn ranged(def: &EntityDef) -> bool {
    ["ranged", "archer", "gunpowder"]
        .iter()
        .any(|tag| has_tag(def, tag))
        || primary_weapon(def).is_some_and(|w| w.max_range_milli >= 2500)
}

fn cached_burst<'a>(
    bursts: &mut BTreeMap<(&'a str, &'a str), i64>,
    attacker: &'a EntityDef,
    target: &'a EntityDef,
) -> i64 {
    *bursts
        .entry((&attacker.id, &target.id))
        .or_insert_with(|| effective_burst(attacker, target))
}

fn mobile(def: &EntityDef) -> bool {
    ["cavalry", "light_cavalry", "camel"]
        .iter()
        .any(|tag| has_tag(def, tag))
        || movement_speed(def) >= 130
}

fn soft(def: &EntityDef) -> i64 {
    if has_tag(def, "siege") {
        5
    } else if has_tag(def, "monk") {
        4
    } else if def.gatherer.is_some() {
        2
    } else if def.kind == EntityKind::Unit && ranged(def) {
        3
    } else {
        0
    }
}
