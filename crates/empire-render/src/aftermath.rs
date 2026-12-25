//! Things left where the viewer saw a fight. These are never actors: they
//! have no pick id, obstacle, player order, or access to the simulation.
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::SIM_TPS;
use empire_contracts::map::MapDocument;
use std::collections::BTreeMap;

use crate::battlefield::settlement::Plot;
use crate::fog::FogImage;
use crate::fog_material::{FogExtension, FogParams, FoggedMaterial};
use crate::regiments::{BattleReports, Cues};

mod carving;
mod evidence;
mod footing;

pub(crate) fn install(app: &mut App) {
    // The last bearer must be read BEFORE the regiment picks a successor.
    app.add_systems(Update, remember.before(crate::feedback::sink_corpses));
}

const LIMIT: usize = 96;
const FULL: u8 = 20;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
enum Find {
    Arrow,
    Hooves,
    Shot,
    Rock,
    Shaft,
    Shield,
    Bow,
    Lance,
    Musket,
    Colours,
    Cart,
    Wreck,
    Gun,
}

impl Find {
    fn weight(self) -> u8 {
        match self {
            Self::Arrow | Self::Hooves => 0,
            Self::Shot | Self::Rock => 1,
            Self::Colours | Self::Cart | Self::Wreck | Self::Gun => 3,
            _ => 2,
        }
    }

    // Conservatively enclose every fragment in the visibility and slope tests.
    fn radius(self) -> f32 {
        match self {
            Self::Arrow => 0.50,
            Self::Shot | Self::Rock => 0.59,
            Self::Hooves => 0.79,
            Self::Colours | Self::Cart | Self::Wreck | Self::Gun => 0.92,
            Self::Shield | Self::Bow => 0.52,
            _ => 0.71,
        }
    }

    fn life(self) -> u32 {
        [26, 48, 65, 90][self.weight() as usize] * SIM_TPS
    }

    fn dyed(self) -> bool {
        matches!(
            self,
            Self::Colours | Self::Shield | Self::Lance | Self::Shaft | Self::Cart
        )
    }
}

#[derive(Clone, Copy, Debug)]
struct DropSite {
    kind: Find,
    at: Vec2,
    direction: Vec2,
    seed: u32,
    owner: i32,
    tick: u32,
}

impl DropSite {
    fn scale(self) -> f32 {
        0.87 + (self.seed.wrapping_mul(0x85eb_ca6b) >> 24) as f32 * (0.13 / 255.)
    }

    fn alpha(self, tick: u32) -> u8 {
        let age = tick.saturating_sub(self.tick);
        let delay = match self.kind {
            Find::Wreck | Find::Gun | Find::Cart => 30,
            Find::Colours => 12,
            _ if self.kind.weight() == 2 => 17,
            _ => 0,
        };
        let duration = if delay == 0 { 3 } else { 9 };
        let opening = age.saturating_sub(delay).min(duration) * u32::from(FULL) / duration;
        let ending = self.kind.life().saturating_sub(age) * u32::from(FULL) / (4 * SIM_TPS);
        opening.min(ending) as u8
    }

    fn clear(self, seen: &impl Fn(i32, i32) -> bool) -> bool {
        let r = self.kind.radius() * self.scale();
        let low = (self.at - r).floor().as_ivec2();
        let high = (self.at + r).floor().as_ivec2();
        (low.y..=high.y).all(|z| (low.x..=high.x).all(|x| seen(x, z)))
    }
}

struct Relic {
    site: DropSite,
    pose: Transform,
    entity: Option<Entity>,
    alpha: u8,
}

impl Relic {
    fn remove(&self, commands: &mut Commands) {
        if let Some(e) = self.entity {
            commands.entity(e).try_despawn();
        }
    }
}

#[derive(Default)]
struct Field {
    last: Option<(i32, bool, u32)>,
    relics: Vec<Relic>,
    candidates: Vec<DropSite>,
    models: BTreeMap<(Find, usize), Handle<Mesh>>,
    surfaces: BTreeMap<u8, Handle<FoggedMaterial>>,
}

fn place(relics: &[Relic], new: DropSite, limit: usize) -> Option<usize> {
    // Thin volleys even on a single tile. One broken standard may displace
    // an arrow, but never pile two shields on the same body. Do not churn
    // young items if an army of several hundred falls on a single tick.
    let mut replace = None;
    for (i, old) in relics.iter().enumerate() {
        let spacing = 0.82 * (new.kind.radius() + old.site.kind.radius());
        if old.site.at.distance_squared(new.at) < spacing * spacing {
            if old.site.kind.weight() >= new.kind.weight() || replace.is_some() {
                return None;
            }
            replace = Some(i);
        }
    }
    if replace.is_some() || relics.len() < limit {
        return Some(replace.unwrap_or(relics.len()));
    }
    relics
        .iter()
        .enumerate()
        .filter(|(_, old)| {
            old.site.kind.weight() < new.kind.weight()
                || new.tick.saturating_sub(old.site.tick) > old.site.kind.life() / 2
        })
        .min_by_key(|(_, old)| (old.site.kind.weight(), old.site.tick))
        .map(|(i, _)| i)
}

impl Field {
    fn clear(&mut self, commands: &mut Commands) {
        for old in self.relics.drain(..) {
            old.remove(commands);
        }
        self.surfaces.clear();
        self.last = None;
    }

    fn arrange(
        &mut self,
        commands: &mut Commands,
        map: &MapDocument,
        limit: usize,
        seen: impl Fn(i32, i32) -> bool,
    ) {
        self.candidates.sort_unstable_by_key(|s| (3 - s.kind.weight(), s.seed));
        let mut budget = 16;
        for site in self.candidates.drain(..) {
            if budget == 0 {
                break;
            }
            if !site.clear(&seen) {
                continue;
            }
            let Some(i) = place(&self.relics, site, limit) else {
                continue;
            };
            let Some(pose) = footing::seat(map, site) else { continue };
            let relic = Relic {
                site,
                pose,
                entity: None,
                alpha: 0,
            };
            if i == self.relics.len() {
                self.relics.push(relic);
            } else {
                self.relics[i].remove(commands);
                self.relics[i] = relic;
            }
            budget -= 1;
        }
    }

    fn display(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        field: &BattlefieldMap,
        fog: &FogImage,
        tick: u32,
    ) {
        let map = &field.document;
        for relic in &mut self.relics {
            let alpha = relic.site.alpha(tick);
            if alpha == relic.alpha {
                continue;
            }
            relic.alpha = alpha;
            if alpha == 0 {
                relic.remove(commands);
                relic.entity = None;
                continue;
            }
            let material = self.surfaces.entry(alpha).or_insert_with(|| {
                assets.add(FoggedMaterial {
                    base: StandardMaterial {
                        base_color: Color::linear_rgba(1., 1., 1., f32::from(alpha) / f32::from(FULL)),
                        alpha_mode: if alpha == FULL {
                            AlphaMode::Opaque
                        } else {
                            AlphaMode::Blend
                        },
                        double_sided: true,
                        cull_mode: None,
                        perceptual_roughness: 0.91,
                        reflectance: 0.23,
                        ..default()
                    },
                    extension: FogExtension {
                        params: FogParams {
                            map: Vec4::new(map.width as f32, map.height as f32, -1., 0.),
                            cut: Vec4::ZERO,
                        },
                        fog: fog.0.clone(),
                    },
                })
            });
            let skin = MeshMaterial3d(material.clone());
            if let Some(id) = relic.entity {
                commands.entity(id).insert(skin);
            } else {
                let site = relic.site;
                let team = if site.kind.dyed() {
                    field
                        .seats
                        .iter()
                        .find(|s| s.player_id == site.owner)
                        .map_or(0, |s| s.color_index.max(0) as usize % crate::lab::TEAM_COLOURS.len())
                } else {
                    0
                };
                debug!(target: "empire_client::render::aftermath",
                    "remnant {:?} at {:.2},{:.2} tick={tick}", site.kind, site.at.x, site.at.y);
                let mesh = self
                    .models
                    .entry((site.kind, team))
                    .or_insert_with(|| assets.add(carving::sculpt(site.kind, team)));
                relic.entity = Some(
                    commands
                        .spawn((Mesh3d(mesh.clone()), skin, relic.pose, NotShadowCaster))
                        .id(),
                );
            }
        }
    }
}

type FreshPlots<'w, 's> = Query<'w, 's, (&'static Transform, &'static Plot), Added<Plot>>;

fn remember(
    mut commands: Commands,
    assets: Res<AssetServer>,
    field: Option<Res<BattlefieldMap>>,
    (fog, reduced): (Option<Res<FogImage>>, Res<crate::ReducedEffects>),
    reports: Res<BattleReports>,
    (cues, foundations): (Res<Cues>, FreshPlots),
    mut marks: Local<Field>,
) {
    let (Some(field), Some(fog), Some(sample)) = (field, fog, reports.sample.as_ref()) else {
        marks.clear(&mut commands);
        return;
    };
    let view = &sample.current;
    let Some(player) = view.player_view.as_deref() else {
        marks.clear(&mut commands);
        return;
    };
    let tick = view.tick;
    let key = (player.player_id, view.observing, tick);
    if reports.reloaded
        || field.is_changed()
        || fog.is_changed()
        || marks.last.is_some_and(|(seat, observer, then)| {
            seat != key.0 || observer != key.1 || tick < then || tick - then > SIM_TPS
        })
    {
        marks.clear(&mut commands);
    }
    let previous = marks.last.replace(key);
    let Some((_, _, then)) = previous else { return };
    let limit = if reduced.0 { LIMIT / 3 } else { LIMIT };
    if tick == then && !reduced.is_changed() && reports.batches.is_empty() && foundations.is_empty() {
        return;
    }
    let seen = |x, z| player.is_visible(x, z);
    // A newly built plot supersedes the old battlefield. Do this even if
    // the game was paused while the new building's model finished loading.
    if !marks.relics.is_empty() {
        for (pose, plot) in &foundations {
            marks.relics.retain(|r| {
                let delta = pose.rotation.inverse() * (r.pose.translation - pose.translation);
                if delta.xz().abs().cmple(plot.half + r.site.kind.radius() * 0.6).all() {
                    r.remove(&mut commands);
                    false
                } else {
                    true
                }
            });
        }
    }
    let mut count = 0;
    marks.relics.retain(|r| {
        if tick.saturating_sub(r.site.tick) < r.site.kind.life() && count < limit && r.site.clear(&seen) {
            count += 1;
            true
        } else {
            r.remove(&mut commands);
            false
        }
    });
    if tick != then {
        evidence::field(&mut marks.candidates, view, &sample.previous, &cues, &reports.batches);
    }
    evidence::charge(&mut marks.candidates, view, &reports.batches);
    marks.arrange(&mut commands, &field.document, limit, seen);
    marks.display(&mut commands, &assets, &field, &fog, tick);
}

#[cfg(test)]
mod tests;
