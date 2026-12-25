//! Fit the whole object once to a small tangent patch. Do not span a
//! parapet, float over a scarp or print fresh loam onto a stone bridge.
use super::{DropSite, Find};
use crate::battlefield::{deck_height, ground_height, water_surface};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};

pub(super) fn seat(map: &MapDocument, site: DropSite) -> Option<Transform> {
    let at = site.at;
    let scale = site.scale();
    let radius = site.kind.radius() * scale;
    let deck = deck_height(map, at.x, at.y).is_some();
    if deck && matches!(site.kind, Find::Hooves | Find::Rock | Find::Shot) {
        return None;
    }
    let height = |p: Vec2| {
        if p.x < 0. || p.y < 0. || p.x >= map.width as f32 || p.y >= map.height as f32 {
            return None;
        }
        if let Some(y) = deck_height(map, p.x, p.y) {
            return deck.then_some(y);
        }
        let i = (p.y as i32 * map.width + p.x as i32) as usize;
        if deck || water_surface(map, p.x, p.y).is_some() || map.terrain.get(i) == Some(&TerrainType::Rock) {
            return None;
        }
        Some(ground_height(map, p.x, p.y))
    };
    let centre = height(at)?;
    let dx = Vec2::X * radius;
    let dz = Vec2::Y * radius;
    let gradient =
        Vec2::new(height(at + dx)? - height(at - dx)?, height(at + dz)? - height(at - dz)?) / (radius * 2.);
    if gradient.length_squared() > 0.35 {
        return None;
    }
    let mut lift = 0.;
    for delta in [
        dx,
        -dx,
        dz,
        -dz,
        (dx + dz) * 0.71,
        (dx - dz) * 0.71,
        (-dx + dz) * 0.71,
        (-dx - dz) * 0.71,
    ] {
        let gap = height(at + delta)? - centre - delta.dot(gradient);
        if gap.abs() > 0.045 {
            return None;
        }
        lift = f32::max(lift, gap * 0.68);
    }
    let normal = Vec3::new(-gradient.x, 1., -gradient.y).normalize();
    let axis = Vec3::new(site.direction.x, site.direction.dot(gradient), site.direction.y).try_normalize()?;
    let frame = Mat3::from_cols(axis, normal, axis.cross(normal));
    Some(
        Transform::from_xyz(at.x, centre + lift + 0.005, at.y)
            .with_rotation(Quat::from_mat3(&frame))
            .with_scale(Vec3::splat(scale)),
    )
}
