//! Project the **fitted** triangles just once, before they leave the CPU.
//! Orthographic (+1,+1,+1) view: a point h above the river is seen
//! reflected at (x+h,z+h). No second scene, no mirrored draw calls.
use super::Mirror;
use bevy::{ecs::system::SystemParam, prelude::*, render::render_resource::TextureFormat};

#[derive(SystemParam)]
pub(in crate::battlefield) struct Crossings<'w, 's> {
    sheets: Query<'w, 's, &'static mut Mirror>,
    images: ResMut<'w, Assets<Image>>,
}

impl Crossings<'_, '_> {
    pub(in crate::battlefield) fn project(
        &mut self,
        mesh: &Mesh,
        placement: Transform,
        level: f32,
    ) {
        let Ok(mut sheet) = self.sheets.single_mut() else {
            return;
        };
        let Some(mut image) = self.images.get_mut(&sheet.texture) else {
            return;
        };
        if image.texture_descriptor.format != TextureFormat::Rg8Unorm {
            return;
        }
        let size = image.size().as_ivec2();
        let Some(mask) = image.data.as_mut() else {
            return;
        };
        // Fitted bridges can arrive after a mooring. Add them below
        // the removable layer, never overwrite a berth's saved underlay.
        if !sheet.berths.is_empty() {
            sheet.clear_berths(mask);
            sheet.redraw_berths = true;
        }
        raster(mesh, placement, level, sheet.scale, size, |i, code| {
            merge(&mut mask[i], code);
        });
    }
}

fn raster(
    mesh: &Mesh,
    placement: Transform,
    level: f32,
    scale: i32,
    size: IVec2,
    mut write: impl FnMut(usize, u8),
) {
    let mut cast = |triangle: [Vec3; 3]| {
        let points = triangle.map(|v| {
            let world = placement.transform_point(v);
            let height = world.y - level;
            (world.xz() + height).extend(height) * scale as f32
        });
        triangle_mask(size, points, &mut write);
    };
    // The stone courses split faces over the ramp seam. Timber
    // trestles retain their original indexed primitives.
    if mesh.indices().is_none() {
        if let Some(points) = mesh
            .attribute(Mesh::ATTRIBUTE_POSITION)
            .and_then(|v| v.as_float3())
        {
            for tri in points.as_chunks::<3>().0 {
                cast(tri.map(Vec3::from));
            }
        }
    } else if let Ok(triangles) = mesh.triangles() {
        for tri in triangles {
            cast(tri.vertices);
        }
    }
}

// The static silhouette of the hull and its supports, not a changing
// reflection of individual paddle blades. The river shader ripples the
// projection. It still verifies the caster tile at every filtered tap.
#[derive(Component)]
pub(crate) struct Berth(pub(super) Vec<(usize, u8)>);

impl Berth {
    pub(crate) fn cast(
        map: &empire_contracts::map::MapDocument,
        mesh: &Mesh,
        pose: Transform,
        level: f32,
    ) -> Self {
        let scale = super::resolution(map);
        let size = IVec2::new(map.width, map.height) * scale;
        let mut pixels = Vec::new();
        raster(mesh, pose, level, scale, size, |i, code| {
            pixels.push((i, code))
        });
        // Same nearest-surface rule as the permanent stone layer.
        pixels.sort_unstable();
        pixels.dedup_by_key(|p| p.0);
        Self(pixels)
    }
}

fn merge(texel: &mut u8, code: u8) {
    if *texel == 0 || *texel > code {
        *texel = code;
    }
}

#[cfg(test)]
fn stamp(mask: &mut [u8], size: IVec2, points: [Vec3; 3]) {
    triangle_mask(size, points, |i, code| merge(&mut mask[i], code));
}

// Six high bits: one plus the displacement, in atlas texels, from
// reflection to caster. In a column of texel centres the tile changes
// at half-integers. Keep the lower offset on an exact tile boundary.
// Two low bits: a broad face of the pier, for live directional light.
fn encode(height: f32, face: u8) -> u8 {
    let offset = (height - 0.5).ceil() as u8;
    ((offset + 1) << 2) | face
}

fn facade(u: Vec3, v: Vec3) -> u8 {
    let restore = |d: Vec3| Vec3::new(d.x - d.z, d.z, d.y - d.z);
    let n = restore(u).cross(restore(v)).abs();
    if n.y > n.x.max(n.z) {
        0 // arch underside
    } else if n.x > 1.6 * n.z {
        1
    } else if n.z > 1.6 * n.x {
        2
    } else {
        3 // bevel
    }
}
fn triangle_mask(size: IVec2, [a, b, c]: [Vec3; 3], mut write: impl FnMut(usize, u8)) {
    let lo = a.min(b).min(c).xy().floor().as_ivec2().max(IVec2::ZERO);
    let hi = a.max(b).max(c).xy().ceil().as_ivec2().min(size);
    let u = b - a;
    let v = c - a;
    let area = u.xy().perp_dot(v.xy());
    if area.abs() < 1e-6 {
        return;
    }
    let inv = 1. / area;
    let face = facade(u, v);
    for y in lo.y..hi.y {
        for x in lo.x..hi.x {
            let p = Vec2::new(x as f32, y as f32) + 0.5 - a.xy();
            let s = p.perp_dot(v.xy()) * inv;
            let t = u.xy().perp_dot(p) * inv;
            let height = a.z + s * u.z + t * v.z;
            if s < 0. || t < 0. || s + t > 1. || !(0.0..=62.5).contains(&height) {
                continue;
            }
            write(2 * (x + y * size.x) as usize + 1, encode(height, face));
        }
    }
}

#[test]
fn a_reflected_edge_always_looks_up_its_own_exploration_tile() {
    for scale in 1..=12 {
        for texel in 0..2 * scale {
            for step in 0..=500 {
                let h = step as f32 * 0.125;
                let actual = (texel as f32 + 0.5 - h).floor() as i32;
                let read = texel - (i32::from(encode(h, 3) >> 2) - 1);
                assert_eq!(read.div_euclid(scale), actual.div_euclid(scale));
            }
        }
    }
}

#[test]
fn arch_uses_first_reflected_surface_and_preserves_canopy() {
    let size = IVec2::splat(8);
    let mut image = [53, 0].repeat(64);
    let flat = |h: f32| {
        [
            Vec3::new(-2., 0., h),
            Vec3::new(0., 8., h),
            Vec3::new(6., 0., h),
        ]
    };
    stamp(&mut image, size, flat(1.5));
    stamp(&mut image, size, flat(-0.5));
    assert_eq!(&image[..2], &[53, 8]);
    let mut low = flat(0.25);
    low.swap(0, 1);
    stamp(&mut image, size, low);
    stamp(&mut image, size, flat(1.2));
    assert_eq!(&image[..2], &[53, 4]);
    assert_eq!(&image[14..16], &[53, 0]);
    assert_eq!(&image[126..128], &[53, 0]);
}
