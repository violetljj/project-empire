//! Read two published views, never look up an attacker, a hidden target or a
//! destination. A projectile dropping out of the visible slice proves nothing.
use super::{Carrier, Cues, DropSite, Find};
use bevy::prelude::*;
use empire_contracts::generated::{ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind, SimEvent};
use empire_host::{
    runner::{EntityView, WorldView},
    runtime::TickEvents,
};

fn point(x: i32, y: i32) -> Vec2 {
    Vec2::new(x as f32, y as f32) / 1_000.
}

fn facing(milli: i32) -> Vec2 {
    Vec2::from_angle((milli as f32 * 0.001).to_radians())
}

fn remains(id: &str, bearer: bool) -> Option<Find> {
    let def = crate::placeholder::definition(id)?;
    let tag = |name: &str| def.tags.iter().any(|s| s == name);
    if def.building || !tag("unit") || tag("ship") {
        return None;
    }
    Some(if bearer || id == "hospitaller_standard" {
        Find::Colours
    } else if tag("demolisher") {
        Find::Shot
    } else if tag("siege") && tag("gunpowder") {
        Find::Gun
    } else if tag("trade") {
        Find::Cart
    } else if tag("siege") {
        Find::Wreck
    } else if tag("gunpowder") {
        Find::Musket
    } else if tag("archer") && !tag("anti_archer") {
        Find::Bow
    } else if tag("cavalry") || tag("camel") {
        Find::Lance
    } else if tag("anti_cavalry") {
        Find::Shaft
    } else if tag("infantry") || tag("anti_archer") {
        Find::Shield
    } else {
        return None;
    })
}

fn wounded(before: &EntityView, after: &EntityView) -> bool {
    before.id == after.id
        && before.owner_id == after.owner_id
        && before.model_index == after.model_index
        && before.death_tick.is_none()
        && before.hp_permille > after.hp_permille
}

fn terminal(shot: &Shot, unit: &EntityView) -> Option<(Find, Vec2)> {
    if unit.owner_id == shot.owner_id || shot.vz > 0 {
        return None;
    }
    let v = point(shot.vx, shot.vy);
    let direction = v.try_normalize()?;
    let at = point(shot.x, shot.y);
    let d = point(unit.x, unit.y) - at;
    // The last *observed* length of shaft must be close to the actual
    // loss. No forward extrapolation, nor a mark at some inferred victim.
    let heavy = matches!(shot.kind, Kind::Boulder | Kind::Cannonball);
    let reach = v.length().min(0.65) + if heavy { 0.63 } else { 0.32 };
    if d.length_squared() > reach * reach || d.dot(direction) < -0.15 {
        return None;
    }
    let kind = match shot.kind {
        Kind::Cannonball | Kind::FireStream => Find::Shot,
        Kind::Boulder => Find::Rock,
        Kind::Axe => Find::Shaft,
        Kind::Arrow | Kind::Bolt | Kind::Spear => Find::Arrow,
    };
    Some((kind, direction))
}

pub(super) fn field(
    out: &mut Vec<DropSite>,
    now: &WorldView,
    old: &WorldView,
    cues: &Cues,
    batches: &[TickEvents],
    carriers: &[(u32, Carrier)],
) {
    let dt = now.tick.saturating_sub(old.tick);
    if !(1..=4).contains(&dt)
        || old.observing != now.observing
        || old.player_view.as_ref().map(|v| v.player_id) != now.player_view.as_ref().map(|v| v.player_id)
    {
        return;
    }
    let Some(sight) = now.player_view.as_deref() else {
        return;
    };
    let mut spent = Vec::new();
    // Only consecutive views can identify the end of a flight. Cap the
    // work per volley, including the search for a *continuing* shot.
    if dt == 1 && !old.projectiles.is_empty() && now.projectiles.len() <= 512 {
        let mut flying: Vec<_> = now.projectiles.iter().map(|p| p.id).collect();
        flying.sort_unstable();
        spent.extend(
            old.projectiles
                .iter()
                .take(192)
                .filter(|p| {
                    p.vz <= 0
                        && flying.binary_search(&p.id).is_err()
                        && sight.is_visible(p.x.div_euclid(1000), p.y.div_euclid(1000))
                })
                .take(48),
        );
    }
    let defeated: Vec<_> = batches
        .iter()
        .flat_map(|b| &b.events)
        .filter_map(|event| {
            if let SimEvent::PlayerDefeated { player_id, .. } = event {
                Some(*player_id)
            } else {
                None
            }
        })
        .collect();
    let mut before = old.entities.as_slice();
    for after in &now.entities {
        if after.hp_permille >= 1000 || (after.death_tick.is_none() && spent.is_empty()) || after.owner_id < 0 {
            continue;
        }
        while before.first().is_some_and(|e| e.id < after.id) {
            before = &before[1..];
        }
        let Some(prior) = before.first().filter(|a| wounded(a, after)) else {
            continue;
        };
        if defeated.contains(&after.owner_id) || !sight.is_visible(after.x.div_euclid(1000), after.y.div_euclid(1000)) {
            continue;
        }
        let Some(model) = now.model_ids.get(after.model_index as usize) else {
            continue;
        };
        let seed = (after.id.wrapping_mul(0x9e37_79b9) ^ now.tick).wrapping_mul(0xc2b2_ae35);
        if after.death_tick.is_some()
            && old
                .player_view
                .as_deref()
                .is_some_and(|p| p.is_visible(prior.x.div_euclid(1000), prior.y.div_euclid(1000)))
            && let Ok(row) = carriers.binary_search_by_key(&after.id, |c| c.0)
        {
            let carrier = carriers[row].1;
            let bearer = carrier.issued || prior.regiment_id.is_some_and(|r| cues.carries_colours(r, prior.id));
            if let Some(kind) = remains(model, bearer) {
                let scatter = if matches!(kind, Find::Bow | Find::Shield | Find::Musket) {
                    5.68
                } else {
                    1.12
                };
                let yaw = ((seed >> 24) as f32 / 255. - 0.5) * scatter;
                // Fallen silk trails with the valley breeze (local +Z).
                let bearing = if kind == Find::Colours {
                    Vec2::new(0.6, -0.8)
                } else {
                    facing(prior.facing_milli_deg)
                };
                out.push(DropSite {
                    kind,
                    at: carrier.at,
                    direction: Vec2::from_angle(yaw).rotate(bearing),
                    owner: after.owner_id,
                    seed,
                    tick: now.tick,
                    carrier: Some(carrier),
                });
            }
        }
        if spent.is_empty() {
            continue;
        }
        let Some((i, (kind, direction))) = spent
            .iter()
            .enumerate()
            .find_map(|(i, shot)| terminal(shot, after).map(|pair| (i, pair)))
        else {
            continue;
        };
        let shot = spent.swap_remove(i);
        let mut at = point(shot.x, shot.y);
        if let Some(def) = crate::placeholder::definition(model).filter(|d| d.building) {
            // A shell that hits a tower leaves fragments outside its near
            // wall. The tower's actual collapse belongs to the ruin system.
            let half = Vec2::from(def.tiles) * 0.5;
            let distance = 1. / (direction.abs() / half.max(Vec2::splat(0.5))).max_element();
            at = point(after.x, after.y) - direction * (distance + 0.23);
        }
        out.push(DropSite {
            kind,
            at,
            direction,
            seed: shot.id as u32,
            owner: shot.owner_id,
            tick: now.tick,
            carrier: None,
        });
    }
}

pub(super) fn charge(out: &mut Vec<DropSite>, view: &WorldView, batches: &[TickEvents]) {
    for event in batches.iter().flat_map(|b| &b.events) {
        let SimEvent::ChargeBlocked {
            at, regiment_id, tick, ..
        } = event
        else {
            continue;
        };
        if view.tick.abs_diff(*tick) > 4 {
            continue;
        }
        if let Some(r) = view
            .player_view
            .as_ref()
            .and_then(|v| v.regiments.iter().find(|r| r.id == *regiment_id))
        {
            out.push(DropSite {
                kind: Find::Hooves,
                at: point(at.x, at.y),
                direction: facing(r.facing),
                seed: *regiment_id as u32,
                owner: -1,
                tick: view.tick,
                carrier: None,
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_dressed_root_outlives_the_company_cue_but_never_supplies_missing_evidence() {
        use std::sync::Arc;
        let (host, _) = empire_host::scenarios::spawn(
            "regiment_clash",
            include_bytes!("../../../empire-client/src/host/registry.generated.json"),
            empire_host::SimSpeed::Normal,
            true,
        )
        .unwrap();
        let mut prior = host.sample_view().current.as_ref().clone();
        drop(host);
        // Use the actual clash seat's sight. Isolate one casualty in
        // copies of its two published views, after the company disbands.
        prior.tick = 40;
        prior.model_ids = Arc::from(["knight".to_owned()]);
        prior.entities = vec![EntityView {
            id: 91,
            owner_id: 1,
            x: 16_100,
            y: 18_100,
            regiment_id: Some(8),
            ..default()
        }];
        let mut hit = prior.clone();
        hit.tick += 1;
        hit.entities[0].death_tick = Some(hit.tick);
        hit.entities[0].hp_permille = 0;
        hit.entities[0].regiment_id = None;
        let mut dressed = [(
            91,
            Carrier {
                root: Entity::PLACEHOLDER,
                issued: true,
                at: Vec2::new(16.14, 18.14),
            },
        )];
        let seen = |old: &WorldView, roots: &[(u32, Carrier)]| {
            let mut drops = Vec::new();
            field(&mut drops, &hit, old, &Cues::default(), &[], roots);
            drops
        };
        let drops = seen(&prior, &dressed);
        assert_eq!(drops.len(), 1);
        assert_eq!(drops[0].kind, Find::Colours);
        assert_eq!(drops[0].at, dressed[0].1.at);
        let fly = drops[0].direction.perp();
        assert!(fly.dot(Vec2::new(0.8, 0.6)) > 0.84);
        assert!(seen(&prior, &[]).is_empty());
        dressed[0].1.issued = false;
        assert_eq!(seen(&prior, &dressed)[0].kind, Find::Lance);
        let seat = Arc::make_mut(prior.player_view.as_mut().unwrap());
        let mut fog = seat.fog.to_vec();
        fog[(18 * seat.map_width + 16) as usize] = 1;
        seat.fog = fog.into();
        assert!(seen(&prior, &dressed).is_empty());
    }

    #[test]
    fn never_turns_a_missing_or_newly_converted_actor_into_a_casualty() {
        let old = EntityView::default();
        let mut casualty = EntityView {
            hp_permille: 0,
            death_tick: Some(13),
            ..old
        };
        assert!(wounded(&old, &casualty));
        assert!(!wounded(&casualty, &casualty));
        casualty.owner_id += 1;
        assert!(!wounded(&old, &casualty));
        assert_eq!(remains("villager", false), None);
        assert_eq!(remains("war_galley", false), None);
        assert_eq!(remains("spearman", true), Some(Find::Colours));
        assert_eq!(remains("spearman", false), Some(Find::Shaft));
        assert_eq!(remains("bombard_cannon", false), Some(Find::Gun));
        assert_eq!(remains("trebuchet", false), Some(Find::Wreck));
        assert_eq!(remains("trade_cart", false), Some(Find::Cart));
    }

    #[test]
    fn an_ascending_arrow_or_a_distant_skirmish_cannot_leave_a_shaft() {
        let mut shot = Shot {
            id: 8,
            owner_id: 1,
            kind: Kind::Arrow,
            x: 5000,
            y: 3000,
            z: 200,
            vx: 240,
            vy: 0,
            vz: -90,
        };
        let mut unit = EntityView {
            owner_id: 2,
            x: 5160,
            y: 3000,
            ..default()
        };
        assert_eq!(terminal(&shot, &unit), Some((Find::Arrow, Vec2::X)));
        shot.vz = 1;
        assert_eq!(terminal(&shot, &unit), None);
        shot.vz = -70;
        unit.x = 9100;
        assert_eq!(terminal(&shot, &unit), None);
        unit.x = 4750;
        assert_eq!(terminal(&shot, &unit), None);
    }
}
