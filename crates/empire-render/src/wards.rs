//! The 玄曜 wards on the ground (CIVS, TASK-271 models; main agent).
//!
//! Every 12-tile block that holds two or more of the seat's buildings shows its boundary: the broken
//! wall while no combination in it is complete, the full wall with its gate once one is. Wards come from
//! the local seat's HUD payload (`mechanics.wards`), so only the local seat's wards are drawn; a seat
//! without the ward mechanic, or a set without the two models, draws nothing.
use std::collections::BTreeMap;

use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::{BattlefieldMap, HostRuntime};

use super::actors::v2_exists;
use super::battlefield::ground_height;
use super::lab::{Team, TEAM_COLOURS};

mod fitting;

/// A ward needs this many buildings before its boundary is worth drawing.
const MIN_BUILDINGS: i32 = 2;

#[derive(Component)]
struct WardShell {
    origin: (i32, i32),
    complete: bool,
    mount: fitting::Mount,
}

/// Only the visible, fitted bay leaves a mark on the street. A lost or
/// rotated ward gives the old ground back to the grass on the next repaint.
#[derive(Component, PartialEq, Clone, Copy)]
pub(crate) struct Portal {
    pub mid: Vec2,
    pub front: Vec2,
    pub paved: bool,
}

impl Portal {
    pub fn wear(&self, p: Vec2) -> Vec4 {
        let d = p - self.mid;
        let x = d.perp_dot(self.front).abs();
        let z = d.dot(self.front).abs();
        if !self.paved {
            let edge = Vec2::new(x - 1.47, z - 0.79).max(Vec2::ZERO).length();
            let sweep = (1.44 - edge * 2.46).clamp(0., 1.);
            return Vec4::new(sweep, 0., sweep * 0.24, 0.);
        }
        let footing = Vec2::new(x - 1.16, z - 0.67).max(Vec2::ZERO).length();
        let sill = (1.68 - footing * 3.35).clamp(0., 1.);
        let tread = (2.74 - 1.56 * x - 0.59 * z * z).clamp(0., 1.);
        let shade = (1. - (x - 1.09).abs() * 1.75).max(0.) * sill;
        Vec4::new(sill.max(tread), 0.85 * sill, 0.6 * shade, 0.)
    }
}

pub struct WardsPlugin;

impl Plugin for WardsPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(Update, sync_wards)
                .add_systems(PostUpdate, fitting::fit.before(TransformSystems::Propagate));
        }
    }
}

fn sync_wards(
    mut commands: Commands,
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    assets: Res<AssetServer>,
    shells: Query<(Entity, &WardShell)>,
) {
    let (Some(runtime), Some(field)) = (runtime, field) else { return };
    let sample = runtime.sample_view();
    let current = &sample.current;
    let size = current.local_civilization.as_ref().and_then(|c| c.mechanics.as_ref()).and_then(|m| m.ward.as_ref()).map(|w| w.grid_size_tiles);
    let seat = current.player_view.as_deref().and_then(|view| field.seats.iter().find(|s| s.player_id == view.player_id));
    let wanted: BTreeMap<(i32, i32), bool> = match (size, current.mechanics.as_ref().and_then(|m| m.wards.as_ref())) {
        (Some(_), Some(wards)) => wards
            .iter()
            .filter(|w| w.building_count >= MIN_BUILDINGS)
            .map(|w| ((w.tile_x, w.tile_y), w.combinations.iter().any(|c| c.matched_tags.len() == c.required_tags.len())))
            .collect(),
        _ => BTreeMap::new(),
    };
    let mut standing = BTreeMap::new();
    for (entity, shell) in &shells {
        if wanted.get(&shell.origin) == Some(&shell.complete) {
            standing.insert(shell.origin, ());
        } else {
            commands.entity(entity).despawn();
        }
    }
    let (Some(size), Some(seat)) = (size, seat) else { return };
    let Some(style) = seat.architecture_style.as_deref() else { return };
    let team = seat.color_index.max(0) as usize % TEAM_COLOURS.len();
    for (&origin, &complete) in wanted.iter().filter(|(origin, _)| !standing.contains_key(*origin)) {
        let path = format!("models/v2/v2_ward_{}_{style}.glb", if complete { "complete" } else { "incomplete" });
        if !v2_exists(&path) {
            continue;
        }
        let centre = Vec2::new(origin.0 as f32, origin.1 as f32) + Vec2::splat(size as f32 / 2.0);
        let at = Vec3::new(centre.x, ground_height(&field.document, centre.x, centre.y), centre.y);
        commands
            .spawn((Transform::from_translation(at), Visibility::default(), WardShell { origin, complete, mount: default() }))
            .with_children(|root| {
                root.spawn((WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path))), Transform::IDENTITY, Team(team)));
            });
    }
}
