//! Bias a break only after a building has visibly lost health. No enemy
//! cooldowns, predicted hits or inferred targets in fog.
use super::{Fabric, Footing};
use bevy::prelude::*;
use empire_contracts::generated::{ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind};
use empire_host::runner::{EntityView, WorldView};

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) struct Strike {
    /// World-space surface of the struck bay. Chips come *back* out of it.
    pub at: Vec3,
    pub outward: Vec2,
    pub gain: f32,
}

/// Intersect a ray from the lot centre with the rotated footprint. Wide
/// gates and shallow stalls must not throw stones out of empty air.
fn face(site: Footing, direction: Vec2) -> Vec2 {
    let local = (site.rotation.inverse() * direction.extend(0.).xzy()).xz();
    let ratio = (local.abs() / site.half.max(Vec2::splat(0.1))).max_element();
    direction / ratio.max(1e-5)
}

fn entity(view: &WorldView, id: u32) -> Option<&EntityView> {
    let i = view.entities.binary_search_by_key(&id, |e| e.id).ok()?;
    Some(&view.entities[i])
}

/// Only a spent heavy shot whose last observed step aligns with this
/// damage is eligible. Integer interpolation can cost two milli-tiles.
/// A nearby splash, arrow or continuing shot is not a direct strike.
fn entry(shot: &Shot, old: &EntityView, live: &[Shot]) -> Option<Vec2> {
    if !matches!(shot.kind, Kind::Boulder | Kind::Cannonball)
        || shot.owner_id == old.owner_id
        || (old.x - shot.x - shot.vx).abs() > 2
        || (old.y - shot.y - shot.vy).abs() > 2
        || live.iter().any(|s| s.id == shot.id)
    {
        return None;
    }
    Vec2::new(-(shot.vx as f32), -(shot.vy as f32)).try_normalize()
}

/// Several rams can land together on one frontage. Unrelated strikes
/// on opposite sides leave the neutral break, never a fictitious third hit.
#[derive(Default)]
struct Blows {
    push: Vec2,
    height: f32,
    count: f32,
}

impl Blows {
    fn add(&mut self, outward: Vec2, height: f32) {
        self.push += outward;
        self.height += height;
        self.count += 1.;
    }

    fn resolve(self, site: Footing, lost: i32) -> Option<Strike> {
        if self.push.length() < self.count * 0.82 {
            return None;
        }
        let outward = self.push.try_normalize()?;
        let edge = face(site, outward);
        let rise = (self.height / self.count).min(site.height * 0.76);
        let at = site.center + Vec3::new(edge.x, rise, edge.y);
        let gain = 0.43 + 0.57 * (lost as f32 / 270.).clamp(0., 1.).sqrt();
        Some(Strike { at, outward, gain })
    }
}

pub(super) fn observe(site: Footing, last: &WorldView, view: &WorldView, fallen: bool) -> Option<Strike> {
    if site.fabric == Fabric::Field || site.progress < 1. || view.tick.checked_sub(last.tick) != Some(1) {
        return None;
    }
    let now = view.player_view.as_ref()?;
    let before = last.player_view.as_ref()?;
    if now.player_id != before.player_id || last.observing != view.observing {
        return None;
    }
    let old = entity(last, site.id)?;
    if old.build_permille.is_some_and(|v| v < 1000) || old.look.passage() {
        // The open centre of a covered market isn't a wall.
        return None;
    }
    let lost = if fallen {
        // A cancellation, packing or a vanished contact isn't a breach.
        if !view.building_losses.iter().any(|loss| loss.id == site.id) || entity(view, site.id).is_some() {
            return None;
        }
        old.hp_permille
    } else {
        let current = entity(view, site.id)?;
        if current.owner_id != old.owner_id || current.model_index != old.model_index {
            return None;
        }
        old.hp_permille - current.hp_permille
    };
    // Reject fog closing over any part of the small patch between the
    // contact and the building. Both observations belong to the same seat.
    let clear = |p: Vec2| {
        let low = site.center.xz().min(p).floor().as_ivec2();
        let high = site.center.xz().max(p).floor().as_ivec2();
        (low.y..=high.y).all(|z| (low.x..=high.x).all(|x| now.is_visible(x, z) && before.is_visible(x, z)))
    };
    if lost <= 0 || !clear(site.center.xz()) {
        return None;
    }
    let mut strikes = Blows::default();
    // Own grounded siege: an adjacent visible machine, its observed
    // target and a fresh weapon reset. Do not equate facing with a hit.
    if !view.observing && old.owner_id != now.player_id {
        for unit in &now.own_entities {
            if unit.target_entity_id != Some(site.id) || unit.attack_cooldown_ticks <= 0 {
                continue;
            }
            let Ok(i) = before.own_entities.binary_search_by_key(&unit.id, |e| e.id) else {
                continue;
            };
            let prior = &before.own_entities[i];
            if prior.def_id != unit.def_id || prior.attack_cooldown_ticks >= unit.attack_cooldown_ticks {
                continue;
            }
            let Some(def) = now.resolved_defs.get(unit.def_id.as_str()) else {
                continue;
            };
            let Some([weapon]) = def.combat.as_ref().map(|c| c.weapons.as_slice()) else {
                continue;
            };
            if weapon.projectile_speed_milli_per_tick > 0
                || weapon.splash_radius_milli > 0
                || !def.tags.iter().any(|tag| tag == "siege")
            {
                continue;
            }
            let Some(ram) = entity(view, unit.id) else { continue };
            let from = Vec2::new(ram.x as f32, ram.y as f32) * 0.001;
            let delta = from - site.center.xz();
            let local = (site.rotation.inverse() * delta.extend(0.).xzy()).xz();
            let gap = (local.abs() - site.half).max(Vec2::ZERO).length();
            let reach = (weapon.max_range_milli + ram.radius_milli) as f32 * 0.001;
            if gap <= reach + 0.003
                && clear(from)
                && let Some(out) = delta.try_normalize()
            {
                strikes.add(out, 0.47);
            }
        }
    }
    if lost >= 12 {
        for shot in &last.projectiles {
            if let Some(out) = entry(shot, old, &view.projectiles)
                && clear(Vec2::new(shot.x as f32, shot.y as f32) * 0.001)
            {
                strikes.add(out, ((shot.z - old.z) as f32 * 0.001).max(0.46));
            }
        }
    }
    let strike = strikes.resolve(site, lost)?;
    clear(strike.at.xz()).then_some(strike)
}

#[cfg(test)]
mod tests {
    use super::super::tests::cottage;
    use super::*;

    #[test]
    fn ignore_splash_continuing_flight_and_light_shots() {
        let target = EntityView {
            id: 9,
            owner_id: 2,
            x: 14500,
            y: 11500,
            ..default()
        };
        let shot = Shot {
            id: 3,
            kind: Kind::Boulder,
            owner_id: 0,
            x: 14244,
            y: 11500,
            z: 910,
            vx: 255,
            vy: 0,
            vz: -230,
        };
        assert_eq!(entry(&shot, &target, &[]), Some(Vec2::NEG_X));
        assert_eq!(entry(&shot, &target, std::slice::from_ref(&shot)), None);
        let miss = Shot {
            y: 11504,
            ..shot.clone()
        };
        assert_eq!(entry(&miss, &target, &[]), None);
        let arrow = Shot {
            kind: Kind::Arrow,
            ..shot
        };
        assert_eq!(entry(&arrow, &target, &[]), None);
    }

    #[test]
    fn a_rotated_gate_takes_the_blow_on_its_true_frontage() {
        let gate = Footing {
            half: Vec2::new(2., 0.5),
            rotation: Quat::from_rotation_y(std::f32::consts::FRAC_PI_2),
            ..cottage()
        };
        assert!((face(gate, Vec2::Y).y - 2.).abs() < 0.001);
        let mut blows = Blows::default();
        assert!(Blows::default().resolve(gate, 100).is_none());
        blows.add(Vec2::X, 0.47);
        blows.add(Vec2::new(1., 0.2).normalize(), 0.47);
        let blow = blows.resolve(gate, 312).unwrap();
        assert!((blow.at.x - gate.center.x - 0.5).abs() < 0.001);
        assert!(blow.at.z > gate.center.z);
        let mut opposed = Blows::default();
        opposed.add(Vec2::X, 0.47);
        opposed.add(Vec2::NEG_X, 0.72);
        assert!(opposed.resolve(gate, 350).is_none());
    }
}
