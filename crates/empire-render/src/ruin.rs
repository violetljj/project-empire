//! A witnessed loss has two lifetimes. The plot leaves the game immediately;
//! its last dressed triangles fall for one second, then the ground holds a scar.
//! All clocks here run on presentation time, never in the simulation.
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_host::runner::WorldView;
use std::collections::BTreeMap;

use crate::actors::ActorMark;
use crate::battlefield::settlement::Plot;
use crate::feedback::{self, BuildingModel, Construction};
use crate::vat::Playback;

mod fracture;
mod patina;
mod plumes;
pub(crate) use plumes::Turbulence;
mod rubble;
mod strike;
#[cfg(test)]
mod witness;
use strike::Strike;

const CLEAR: f32 = 14.;
const MAX_SITES: usize = 48;
const MAX_BREAKS: usize = 12;

pub(super) fn install(app: &mut App) {
    if crate::scene() != crate::Scene::Battlefield {
        return;
    }
    app.init_resource::<Effects>().add_systems(
        Update,
        (gather, patina::weather, fracture::break_apart, fracture::fall)
            .chain()
            .after(feedback::raise_buildings),
    );
    plumes::install(app);
    rubble::install(app);
}

/// Set by the live roster reconciler only for an observed combat loss.
/// In particular, a remembered plot or a packed tent simply disappearing is not enough.
#[derive(Component)]
pub(crate) struct StruckDown;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Fabric {
    Timber,
    Stone,
    Canvas,
    Field,
}

#[derive(Clone, Copy)]
struct Footing {
    id: u32,
    center: Vec3,
    rotation: Quat,
    half: Vec2,
    height: f32,
    fabric: Fabric,
    progress: f32,
    /// The first visible structural blow fixes the weakened bay. A new
    /// hit on another side does not teleport soot or an existing fire.
    scar: Option<Vec2>,
}

impl Footing {
    fn radius(self) -> f32 {
        self.half.min_element().max(0.35)
    }

    // The scorched roof, the first splinters and the seat of the fire must agree.
    // Vary the failed bay without changing it on repair or camera movement.
    fn hotspot(self) -> Vec3 {
        let mix = (self.id.wrapping_mul(2654435761) >> 24) as f32 / 255.;
        let bay = self.scar.map_or_else(
            || Vec2::new(0.64 - mix * 0.74, mix * 0.74 - 0.10) * self.radius(),
            |edge| edge * 0.66,
        );
        self.center + Vec3::new(bay.x, self.height * self.progress * 0.61, bay.y)
    }

    fn overwritten(self, at: &Transform, plot: &Plot) -> bool {
        // Test the lot axes, not the visual yaw of a decorative roof.
        let extents = |rotation: Quat, half: Vec2| {
            let front = (rotation * Vec3::Z).xz().abs();
            if front.x > front.y { half.yx() } else { half }
        };
        let room = extents(self.rotation, self.half) + extents(at.rotation, plot.half);
        ((at.translation - self.center).xz().abs() + Vec2::splat(0.02))
            .cmplt(room)
            .all()
    }
}

#[derive(Clone, Copy)]
struct Source {
    site: Footing,
    damage: f32,
    age: Option<f32>,
    hit: f32,
    clock: f32,
    strike: Option<Strike>,
}

struct Loss {
    site: Footing,
    born: f32,
    damage: f32,
    strike: Option<Strike>,
}

#[derive(Resource, Default)]
struct Effects {
    sources: Vec<Source>,
    // Key by the render instance, not the reusable simulation id.
    damaged: BTreeMap<Entity, Source>,
    frozen: BTreeMap<Entity, Option<Vec2>>,
    losses: Vec<Loss>,
    breaking: Vec<(Entity, Footing)>,
    last_tick: u32,
    viewer: Option<(i32, bool)>,
    clock: f32,
}

type Building = (
    Entity,
    &'static ActorMark,
    &'static BuildingModel,
    &'static Transform,
    &'static Plot,
    Option<&'static Construction>,
    Has<StruckDown>,
);

fn fabric(view: &WorldView, field: &BattlefieldMap, plot: &Plot) -> Fabric {
    if plot.field() {
        return Fabric::Field;
    }
    let def = view.player_view.as_ref().and_then(|p| p.resolved_defs.get(plot.role()));
    if def.and_then(|d| d.cost.as_ref()).is_some_and(|cost| cost.stone > 0)
        || matches!(
            plot.role(),
            "castle" | "stone_gate" | "stone_wall" | "keep_tower" | "wonder"
        )
    {
        return Fabric::Stone;
    }
    if field
        .seats
        .iter()
        .any(|s| s.player_id == plot.owner && s.architecture_style.as_deref() == Some("steppe_nomad"))
    {
        return Fabric::Canvas;
    }
    Fabric::Timber
}

fn gather(
    mut commands: Commands,
    map: Option<Res<BattlefieldMap>>,
    time: Res<Time>,
    (playback, reports): (Res<Playback>, Res<crate::regiments::BattleReports>),
    buildings: Query<Building>,
    mut effects: ResMut<Effects>,
) {
    let fx = &mut *effects;
    let (Some(sample), Some(field)) = (reports.sample.as_ref(), map) else {
        *fx = default();
        for (root, .., dying) in &buildings {
            if dying {
                commands.entity(root).despawn();
            }
        }
        return;
    };
    let view = &sample.current;
    let viewer = view.player_view.as_ref().map(|p| (p.player_id, view.observing));
    let reset = reports.reloaded || field.is_changed() || view.tick < fx.last_tick || fx.viewer != viewer;
    if reset {
        *fx = Effects { viewer, ..default() };
    }
    let clock = playback.elapsed(time.elapsed()).as_secs_f32();
    let dt = (clock - fx.clock).max(0.);
    let published = !reset && view.tick != fx.last_tick;
    fx.last_tick = view.tick;
    fx.clock = clock;
    fx.sources.clear();
    fx.breaking.clear();
    let visible = |at: Vec3| {
        view.player_view
            .as_ref()
            .is_none_or(|p| p.is_visible(at.x.floor() as i32, at.z.floor() as i32))
    };
    fx.damaged.retain(|root, _| buildings.contains(*root));
    fx.frozen.retain(|root, _| buildings.contains(*root));
    for (root, mark, model, at, plot, work, dying) in &buildings {
        // Last sight preserves static damage, never a fire or a new impact.
        if !dying
            && (fx.damaged.contains_key(&root) || fx.frozen.contains_key(&root))
            && (!visible(at.translation) || view.remembered.binary_search_by_key(&mark.id, |r| r.id).is_ok())
        {
            if let Some(s) = fx.damaged.remove(&root) {
                fx.frozen.insert(root, s.site.scar);
            }
            continue;
        }
        let remembered = fx.frozen.remove(&root).flatten();
        if dying {
            // The next system consumes this root, including the original atlas and its team dye.
            let old = fx.damaged.remove(&root);
            let mut site = Footing {
                id: mark.id,
                center: at.translation,
                rotation: at.rotation,
                half: plot.half,
                height: model.height.unwrap_or(mark.height),
                fabric: fabric(view, &field, plot),
                progress: work.map_or(1., |w| w.shown.clamp(0., 1.)),
                scar: old.and_then(|s| s.site.scar).or(remembered),
            };
            let damage = old.map_or(0., |s| s.damage);
            let strike = if published {
                strike::observe(site, &sample.previous, view, true)
            } else {
                None
            };
            if site.scar.is_none() && damage < 0.075 {
                site.scar = strike.map(|s| s.at.xz() - site.center.xz());
            }
            debug!(target: "empire_client::render::breach", "collapse tick={} site={} at={:?} fabric={:?} strike={strike:?}",
                view.tick, site.id, site.center, site.fabric);
            if fx.losses.len() >= MAX_SITES {
                fx.losses.remove(0);
            }
            fx.losses.push(Loss {
                site,
                born: clock,
                damage,
                strike,
            });
            fx.breaking.push((root, site));
            continue;
        }
        // A site gains HP as its courses go up. It must never start out on fire.
        if work.is_some() || mark.hp >= 1000 || mark.hp <= 0 || model.height.is_none() {
            fx.damaged.remove(&root);
            continue;
        }
        if view.remembered.binary_search_by_key(&mark.id, |r| r.id).is_ok() || !visible(at.translation) {
            fx.damaged.remove(&root);
            continue;
        }
        let damage = 1. - mark.hp as f32 * 0.001;
        let old = fx.damaged.get(&root);
        let mut hit = match old {
            Some(s) if damage > s.damage => 0.,
            Some(s) => s.hit + dt,
            None if published
                && time.elapsed_secs() == mark.hurt_at
                && sample
                    .previous
                    .entities
                    .binary_search_by_key(&mark.id, |e| e.id)
                    .is_ok() =>
            {
                0.
            }
            _ => f32::INFINITY,
        };
        let mut site = Footing {
            id: mark.id,
            center: at.translation,
            rotation: at.rotation,
            half: plot.half,
            height: mark.height,
            progress: 1.,
            fabric: old.map_or_else(|| fabric(view, &field, plot), |s| s.site.fabric),
            scar: old.and_then(|s| s.site.scar).or(remembered),
        };
        let mut strike = old.and_then(|s| s.strike);
        if published && hit == 0. {
            strike = strike::observe(site, &sample.previous, view, false);
            if let Some(s) = strike {
                if site.scar.is_none() && old.is_none_or(|prior| prior.damage < 0.075) {
                    site.scar = Some(s.at.xz() - site.center.xz());
                }
                debug!(target: "empire_client::render::breach", "hit tick={} site={} at={:?} remaining={} strike={s:?}",
                    view.tick, site.id, site.center, mark.hp);
            } else if let Some(previous) = old.filter(|s| s.strike.is_some() && s.hit < 0.46) {
                // An arrow in the next tick must not erase a ram's spall fan.
                hit = previous.hit + dt;
                strike = previous.strike;
            }
        }
        if strike.is_some_and(|s| !visible(s.at)) {
            hit = f32::INFINITY;
            strike = None;
        }
        fx.damaged.insert(
            root,
            Source {
                site,
                hit,
                damage,
                age: None,
                clock,
                strike,
            },
        );
    }

    // A replacement foundation takes precedence over rubble, even while the
    // previous roof is falling. Never test this against hidden world objects.
    let check_lots = published || !fx.breaking.is_empty();
    fx.losses.retain_mut(|loss| {
        let Loss { site, born, damage, .. } = *loss;
        if clock - born >= CLEAR
            || check_lots
                && buildings
                    .iter()
                    .any(|(_, _, _, at, plot, _, dead)| !dead && site.overwritten(at, plot))
        {
            return false;
        }
        if !visible(site.center) || loss.strike.is_some_and(|s| !visible(s.at)) {
            loss.strike = None;
        }
        if visible(site.center) {
            fx.sources.push(Source {
                site,
                damage,
                age: Some(clock - born),
                hit: f32::INFINITY,
                clock,
                strike: loss.strike,
            });
        }
        true
    });
    fx.sources
        .extend(fx.damaged.values().filter(|s| s.hit < 1.5 || s.damage > 0.32).copied());
}

#[cfg(test)]
mod tests {
    use super::*;

    pub(super) fn cottage() -> Footing {
        Footing {
            id: 79,
            center: Vec3::new(16., 1., 10.),
            half: Vec2::ONE,
            height: 2.,
            rotation: Quat::IDENTITY,
            fabric: Fabric::Timber,
            progress: 1.,
            scar: None,
        }
    }

    #[test]
    fn only_overlapping_foundations_clear_rubble() {
        let mut lot = Plot::new("house", 0, 91, 1.);
        lot.half = Vec2::new(2., 1.);
        let a = cottage();
        let mut near = Transform::from_translation(a.center + Vec3::X * 2.);
        assert!(a.overwritten(&near, &lot));
        near.rotation = Quat::from_rotation_y(std::f32::consts::FRAC_PI_2);
        assert!(!a.overwritten(&near, &lot));
        near.translation -= Vec3::X;
        assert!(a.overwritten(&near, &lot));
    }
}
