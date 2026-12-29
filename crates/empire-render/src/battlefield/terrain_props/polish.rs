//! The shelf solver and river survey need separate triangles. Once
//! plants and foam are in place, share the light across shallow fractures
//! and keep the true cuts sharp. The lookup table lives only during map construction.
use crate::fog_material::{FogExtension, FogParams, FoggedMaterial};
use crate::terrain::{TerrainKit, TerrainMaterial};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::platform::collections::HashMap;
use bevy::prelude::*;

// Values shared with finish::strata. One draw per original rock bed.
#[repr(u8)]
pub(super) enum Rock {
    Slate = 0,
    Sandstone = 1,
    Travertine = 2,
}

/// Borrow the map's own albedo, tangent-space rock scan and visibility
/// sheet after command flush. The fourth component of tag -0.5 selects
/// bedding, not another pipeline. Also used on the Grass Sea waterline.
pub(super) fn bedrock(world: &mut World, size: Vec2, rock: Rock) -> Handle<FoggedMaterial> {
    let kit = world.resource::<TerrainKit>();
    let scan = world
        .resource::<Assets<TerrainMaterial>>()
        .get(kit.material.id())
        .map(|m| (m.extension.gravel_c.clone(), m.extension.gravel_n.clone()));
    let fog = world.resource::<crate::fog::FogImage>().0.clone();
    let params = FogParams {
        map: Vec4::new(size.x, size.y, -0.5, rock as u8 as f32),
        cut: Vec4::ZERO,
    };
    world
        .resource_mut::<Assets<FoggedMaterial>>()
        .add(FoggedMaterial {
            base: StandardMaterial {
                base_color_texture: scan.as_ref().map(|s| s.0.clone()),
                normal_map_texture: scan.map(|s| s.1),
                perceptual_roughness: 0.94,
                reflectance: 0.18,
                ..default()
            },
            extension: FogExtension { params, fog },
        })
}

#[derive(Clone, Copy)]
enum Chart {
    Top,
    Front,
    Side,
}

impl Chart {
    fn axes(self) -> (Vec3, Vec3) {
        match self {
            Self::Top => (Vec3::X, Vec3::NEG_Z),
            Self::Front => (Vec3::X, Vec3::Y),
            Self::Side => (Vec3::Z, Vec3::Y),
        }
    }
}

pub(super) struct Plane {
    chart: Chart,
    normal: Vec3,
    weight: f32,
}

impl Plane {
    pub(super) fn new(cross: Vec3, direction: Vec3) -> Self {
        let a = direction.abs();
        let chart = if a.y > a.x.max(a.z) {
            Chart::Top
        } else if a.z > a.x {
            Chart::Front
        } else {
            Chart::Side
        };
        // Neither a sliver nor one tall face should dominate a shoulder.
        let area = cross.length();
        Self {
            chart,
            normal: cross / area,
            weight: area.sqrt(),
        }
    }

    pub(super) fn tangent(&self) -> [f32; 4] {
        let (u, v) = self.chart.axes();
        let sign = self.normal.dot(u.cross(v)).signum();
        (v.cross(self.normal).normalize() * sign)
            .extend(sign)
            .to_array()
    }
}

const EMPTY: u32 = u32::MAX;

struct Fan {
    reference: Vec3,
    vector: Vec3,
    tint: Vec3,
    weight: f32,
    indices: [u32; 3],
    next: u32,
}

impl Fan {
    fn new(reference: Vec3, next: u32) -> Self {
        Self {
            reference,
            vector: Vec3::ZERO,
            tint: Vec3::ZERO,
            weight: 0.,
            indices: [EMPTY; 3],
            next,
        }
    }
}

pub(super) enum Grain<'a> {
    Mountain(&'a [[f32; 4]]),
    Spring(&'a [[f32; 4]]),
    River,
}

/// Share illumination even across two UV projections, but not across a
/// cornice. Compare with a fixed plane rather than a moving average, so a
/// succession of small angles cannot erase a crest. Never round positions.
pub(super) fn index(
    points: &[[f32; 3]],
    colour: &[[f32; 4]],
    planes: &[Plane],
    grain: Grain<'_>,
) -> Mesh {
    // River shoulders are worn further around the bend. They use
    // gravel albedo without a tangent-space map; omit that stream.
    let (uv_scale, join, frames) = match grain {
        Grain::Mountain(axes) => (0.38, 0.878, Some(axes)),
        Grain::Spring(axes) => (0.328, 0.673, Some(axes)),
        Grain::River => (0.76, 0.736, None),
    };
    let n = points.len();
    let mut heads = HashMap::<[u32; 3], u32>::with_capacity(n / 3);
    let mut fans: Vec<Fan> = Vec::with_capacity(n / 3);
    let mut corners = Vec::with_capacity(n / 2);
    let mut indices = Vec::with_capacity(n);
    for (i, xyz) in points.iter().enumerate() {
        let key = xyz.map(f32::to_bits);
        let face = &planes[i / 3];
        let first = heads.entry(key).or_insert(EMPTY);
        let mut id = *first;
        while id != EMPTY {
            let fan = &fans[id as usize];
            if fan.reference.dot(face.normal) >= join {
                break;
            }
            id = fan.next;
        }
        if id == EMPTY {
            id = fans.len() as u32;
            fans.push(Fan::new(face.normal, *first));
            *first = id;
        }
        let fan = &mut fans[id as usize];
        fan.vector += face.normal * face.weight;
        fan.tint += Vec4::from_array(colour[i]).truncate() * face.weight;
        fan.weight += face.weight;
        let vertex = &mut fan.indices[face.chart as usize];
        if *vertex == EMPTY {
            *vertex = corners.len() as u32;
            corners.push((i, id));
        }
        indices.push(*vertex);
    }
    drop(heads);
    let count = corners.len();
    let mut positions = Vec::with_capacity(count);
    let mut normals = Vec::with_capacity(count);
    let mut tangents = Vec::with_capacity(if frames.is_some() { count } else { 0 });
    let mut colours = Vec::with_capacity(count);
    let mut uvs = Vec::with_capacity(count);
    for (i, id) in corners {
        let p = Vec3::from_array(points[i]);
        let fan = &fans[id as usize];
        let n = fan.vector.normalize();
        let (u, v) = planes[i / 3].chart.axes();
        if let Some(axes) = frames {
            let raw = Vec4::from_array(axes[i]);
            let t = v.cross(n).normalize_or(raw.truncate() * raw.w) * raw.w;
            tangents.push(t.extend(raw.w).to_array());
        }
        positions.push(p.to_array());
        normals.push(n.to_array());
        colours.push((fan.tint / fan.weight).extend(1.).to_array());
        uvs.push((Vec2::new(p.dot(u), p.dot(v)) * uv_scale).to_array());
    }
    let indices = if u16::try_from(count).is_ok() {
        Indices::U16(indices.into_iter().map(|v| v as u16).collect())
    } else {
        Indices::U32(indices)
    };
    let mut mesh = Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
    .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uvs)
    .with_inserted_indices(indices);
    if !tangents.is_empty() {
        mesh.insert_attribute(Mesh::ATTRIBUTE_TANGENT, tangents);
    }
    mesh
}
