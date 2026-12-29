//! The low stratum between the terrain scan and the reeds, trees and cliff props.
//! A handful of opaque silhouettes, repeated in tapered runs along a contour. No
//! physics, actors or hidden lots: living streets prune only what the viewer knows.
use std::collections::BTreeMap;

use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;

use super::{BattlefieldSurface, TerrainKit, TerrainMaterial};
use crate::look::{CurrentPreset, Preset};
use crate::wind::Sway;

mod bank;
mod specimens;
pub(super) mod pasture;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
enum Form {
    Bracken,
    Litter,
    Rush,
    Shingle,
    Shale,
    Sedge,
    Feather,
    Plume,
    Yarrow,
    Umbel,
    Sage,
    Reedmace,
    Gravel,
}

impl Form {
    fn bends(self) -> bool {
        !matches!(self, Self::Litter | Self::Shingle | Self::Shale | Self::Gravel)
    }
}

// A map-local sequence. Converting only the high 24 bits keeps the upper
// endpoint open for picking variants and avoids the LCG's short low cycles.
struct Stream(u32);

impl Stream {
    fn next(&mut self) -> u32 {
        self.0 = self.0.wrapping_mul(1664525).wrapping_add(1013904223);
        self.0
    }

    fn unit(&mut self) -> f32 {
        (self.next() >> 8) as f32 / 16777216.
    }

    fn range(&mut self, lo: f32, hi: f32) -> f32 {
        lo + (hi - lo) * self.unit()
    }
}

#[derive(Component)]
pub(super) struct Patch {
    middle: Vec2,
    half: Vec2,
}

/// Reuse the gravel family along the water too. Each dry step, bridge
/// approach and newly built dock can uncover the underlying soil again.
pub(super) fn shingle(variant: u8) -> Mesh {
    specimens::mesh(Form::Gravel, variant + 7, false)
}

pub(super) fn riverbed(map: &empire_contracts::map::MapDocument, mut pose: Transform) -> (Transform, Patch) {
    let centre = pose.translation.xz();
    let height = |p: Vec2| super::ground_height(map, p.x, p.y);
    let rise = |d: Vec2| height(centre + d * 0.26) - height(centre - d * 0.26);
    let up = Vec3::new(-rise(Vec2::X), 0.52, -rise(Vec2::Y)).normalize();
    let half = (pose.rotation * Vec3::X).xz() * pose.scale.x * 0.56;
    pose.rotation = Quat::from_rotation_arc(Vec3::Y, up) * pose.rotation;
    pose.translation.y -= 0.004;
    pose.scale.y *= 0.304;
    (pose, Patch { middle: centre, half })
}

impl Patch {
    // The same five points keep both static terrain and later streets clear.
    fn samples(&self) -> [Vec2; 5] {
        let side = self.half.perp() * 0.5;
        let a = self.middle - self.half;
        let b = self.middle + self.half;
        [self.middle, a + side, a - side, b + side, b - side]
    }

    fn intersects_street(&self, pixels: &[u8], width: usize, density: f32) -> bool {
        self.samples().into_iter().any(|p| {
            let at = (p * density).as_uvec2();
            let i = (at.y as usize * width + at.x as usize) * 4;
            pixels.get(i..i + 4).is_some_and(|t| t[0] > 76 || t[1] > 40 || t[2] > 92 || t[3] > 12)
        })
    }
}

type GroundProps = (With<BattlefieldSurface>, With<MeshMaterial3d<StandardMaterial>>);

/// Run immediately after the terrain props are placed, before their standard
/// materials become fogged stone or wind-weighted foliage in PostUpdate.
pub(super) fn spawn(
    mut commands: Commands,
    field: Res<BattlefieldMap>,
    look: Res<CurrentPreset>,
    props: Query<&Transform, GroundProps>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut standard: ResMut<Assets<StandardMaterial>>,
) {
    if std::env::var("EMPIRE_TERRAIN_PROPS").is_ok_and(|v| v == "off") {
        return;
    }
    let obstacles = field
        .decorations
        .iter()
        .map(|d| Vec2::new(d.tile_x as f32, d.tile_y as f32) + 0.5)
        .chain(props.iter().map(|at| at.translation.xz()));
    let rows = bank::survey(&field.document, obstacles);
    if rows.is_empty() {
        return;
    }
    let material = standard.add(StandardMaterial {
        perceptual_roughness: 0.96,
        reflectance: 0.19,
        cull_mode: None,
        ..default()
    });
    let winter = look.0 == Preset::WinterNight;
    let mut nursery = BTreeMap::new();
    let count = rows.len();
    for bank::Plant { patch, form, variant, height, size } in rows {
        let handle =
            nursery.entry((form, variant)).or_insert_with(|| meshes.add(specimens::mesh(form, variant, winter)));
        let at = Transform::from_xyz(patch.middle.x, height, patch.middle.y)
            .with_rotation(Quat::from_rotation_y(-patch.half.to_angle()))
            .with_scale(size);
        let mut plant = commands.spawn((
            BattlefieldSurface,
            Mesh3d(handle.clone()),
            MeshMaterial3d(material.clone()),
            at,
            patch,
        ));
        // Isolated stems and pebbles need their contact shadow. Leave
        // the dense, distant reed beds out of the cascades as before.
        if !matches!(form, Form::Yarrow | Form::Gravel | Form::Umbel | Form::Sage) {
            plant.insert(NotShadowCaster);
        }
        if form.bends() {
            plant.insert(Sway);
        }
    }
    info!(target: "empire_client::render::battlefield",
        "battlefield: {count} low drifts, {} shared meshes", nursery.len());
}

// The existing street image is the viewer's chart of packed paths, courts,
// occupied foundations and wheel tracks. Never query live or saved actors.
pub(super) fn mow(
    mut events: MessageReader<AssetEvent<Image>>,
    kit: Option<Res<TerrainKit>>,
    ground: Res<Assets<TerrainMaterial>>,
    images: Res<Assets<Image>>,
    mut herbs: Query<(&Patch, &mut Visibility)>,
) {
    let Some(terrain) = kit.and_then(|k| ground.get(&k.material)) else { return };
    let streets = &terrain.extension.streets;
    if !events.read().any(|e| e.is_added(streets.id()) || e.is_modified(streets.id())) {
        return;
    }
    events.clear();
    let Some(image) = images.get(streets) else { return };
    let Some(bytes) = image.data.as_deref() else { return };
    let w = image.width() as usize;
    let density = image.width() as f32 / terrain.extension.params.map.x;
    for (patch, mut current) in &mut herbs {
        let used = patch.intersects_street(bytes, w, density);
        let next = if used { Visibility::Hidden } else { Visibility::Inherited };
        if *current != next {
            *current = next;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_public_lane_can_clip_just_one_end_then_restore_the_drift() {
        let patch = Patch { middle: Vec2::new(1.5, 1.5), half: Vec2::X * 0.625 };
        let mut pixels = [0u8; 12 * 12 * 4];
        // Far corner (2.125, 1.8125), four pixels per tile.
        let end = (7 * 12 + 8) * 4;
        for channel in 0..4 {
            pixels[end + channel] = 180;
            assert!(patch.intersects_street(&pixels, 12, 4.));
            pixels[end + channel] = 0;
            assert!(!patch.intersects_street(&pixels, 12, 4.));
        }
    }
}
