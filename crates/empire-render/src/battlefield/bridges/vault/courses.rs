//! The supplied carriageway and string courses each have a single long
//! quad. Clip triangles along common cross-sections *before* bending them;
//! merely moving existing vertices leaves the road hanging below the rails.
use super::{GltfExtras, HALF, LIP, PAVING, Vault};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{PrimitiveTopology, VertexAttributeValues};
use bevy::prelude::*;

/// Both the flat double vault and the cambered three-arch source describe
/// their roadway in the glTF node. Never apply a second crown over the first.
#[derive(Clone, Copy)]
pub(super) struct Profile {
    pub scale: Vec3,
    pub crown: f32,
}

impl Profile {
    pub const FLAT: Self = Self {
        scale: Vec3::ONE,
        crown: 0.0,
    };

    pub fn read(extras: &GltfExtras) -> Option<Self> {
        let data: serde_json::Value = serde_json::from_str(&extras.value).ok()?;
        let length = data["bridgeDeckLength"].as_f64()? as f32;
        let base = data["bridgeDeckBase"].as_f64()? as f32;
        let rise = data["bridgeDeckRise"].as_f64()? as f32;
        if length <= 0.0 || base <= 0.0 || rise < 0.0 {
            return None;
        }
        let height = PAVING / (base + rise);
        Some(Self {
            scale: Vec3::new(2.0 * HALF / length, height, 1.0),
            crown: rise * height,
        })
    }
}

#[derive(Clone, Copy)]
struct Corner {
    p: Vec3,
    normal: Vec3,
    tangent: Vec4,
    colour: Vec4,
    uv: Vec2,
}

impl Corner {
    fn between(self, other: Self, x: f32) -> Self {
        let t = (x - self.p.x) / (other.p.x - self.p.x);
        Self {
            p: self.p.lerp(other.p, t).with_x(x),
            normal: self.normal.lerp(other.normal, t),
            tangent: self.tangent.lerp(other.tangent, t),
            colour: self.colour.lerp(other.colour, t),
            uv: self.uv.lerp(other.uv, t),
        }
    }

    fn arch(&mut self, vault: &Vault, profile: Profile) {
        let u = self.p.x / HALF;
        self.p.y += vault.lift(u) / vault.vertical;
        // The tangent follows the ramp; its normal takes the inverse transpose.
        let mut slope = (vault.tilt - 2.0 * vault.camber * u) / (HALF * vault.vertical);
        if profile.crown > 0.0 {
            let lip = (11.0 * u.abs() - 10.0).clamp(0.0, 1.0);
            self.p.y += profile.crown * u * u - LIP * lip;
            slope += 2.0 * profile.crown * u / HALF;
            if lip > 0.0 && lip < 1.0 {
                slope -= u.signum() * LIP * 11.0 / HALF;
            }
        }
        self.normal.x -= slope * self.normal.y;
        self.normal = self.normal.normalize_or_zero();
        self.tangent.y += slope * self.tangent.x;
        self.tangent = self
            .tangent
            .truncate()
            .normalize_or_zero()
            .extend(self.tangent.w);
    }
}

#[derive(Default)]
struct Cuts {
    left: Vec<Corner>,
    right: Vec<Corner>,
    face: Vec<Corner>,
    out: Vec<Corner>,
}

fn fan(poly: &[Corner], out: &mut Vec<Corner>) {
    for i in 2..poly.len() {
        out.extend([poly[0], poly[i - 1], poly[i]]);
    }
}

impl Cuts {
    fn add(&mut self, [a, b, c]: [Corner; 3], profile: Profile) {
        self.face.clear();
        self.face.extend([a, b, c]);
        let min = a.p.x.min(b.p.x).min(c.p.x);
        let max = a.p.x.max(b.p.x).max(c.p.x);
        // 16 chords put the greatest error below 0.003 tile at the crown.
        let lip = if profile.crown > 0.0 {
            HALF * (10.0 / 11.0)
        } else {
            HALF
        };
        let inner = (-7..=7).map(|i| HALF * (i as f32 / 8.0));
        for x in [-lip].into_iter().chain(inner).chain([lip]) {
            if x <= min + 1e-6 || x >= max - 1e-6 {
                continue;
            }
            self.left.clear();
            self.right.clear();
            let mut prev = self.face[self.face.len() - 1];
            for &v in &self.face {
                if (prev.p.x - x) * (v.p.x - x) < 0.0 {
                    let cut = prev.between(v, x);
                    self.left.push(cut);
                    self.right.push(cut);
                }
                if v.p.x <= x {
                    self.left.push(v);
                }
                if v.p.x >= x {
                    self.right.push(v);
                }
                prev = v;
            }
            fan(&self.left, &mut self.out);
            std::mem::swap(&mut self.face, &mut self.right);
        }
        fan(&self.face, &mut self.out);
    }
}

pub(super) fn fit(src: &Mesh, vault: &Vault, profile: Profile) -> Option<Mesh> {
    use VertexAttributeValues::{Float32x2, Float32x3, Float32x4};
    let Float32x3(p) = src.try_attribute(Mesh::ATTRIBUTE_POSITION).ok()? else {
        return None;
    };
    let Float32x3(n) = src.try_attribute(Mesh::ATTRIBUTE_NORMAL).ok()? else {
        return None;
    };
    let Float32x4(t) = src.try_attribute(Mesh::ATTRIBUTE_TANGENT).ok()? else {
        return None;
    };
    let Float32x4(c) = src.try_attribute(Mesh::ATTRIBUTE_COLOR).ok()? else {
        return None;
    };
    let Float32x2(uv) = src.try_attribute(Mesh::ATTRIBUTE_UV_0).ok()? else {
        return None;
    };
    let corner = |i: usize| {
        Some(Corner {
            p: Vec3::from(*p.get(i)?) * profile.scale,
            normal: Vec3::from(*n.get(i)?) / profile.scale,
            tangent: Vec4::from(*t.get(i)?) * profile.scale.extend(1.0),
            colour: Vec4::from(*c.get(i)?),
            uv: Vec2::from(*uv.get(i)?),
        })
    };
    let mut cuts = Cuts::default();
    let mut indices = src.try_indices().ok()?.iter();
    while let Some(a) = indices.next() {
        cuts.add(
            [
                corner(a)?,
                corner(indices.next()?)?,
                corner(indices.next()?)?,
            ],
            profile,
        );
    }
    let mut points = cuts.out;
    for point in &mut points {
        point.arch(vault, profile);
    }
    Some(
        Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        )
        .with_inserted_attribute(
            Mesh::ATTRIBUTE_POSITION,
            points.iter().map(|v| v.p.to_array()).collect::<Vec<_>>(),
        )
        .with_inserted_attribute(
            Mesh::ATTRIBUTE_NORMAL,
            points
                .iter()
                .map(|v| v.normal.to_array())
                .collect::<Vec<_>>(),
        )
        .with_inserted_attribute(
            Mesh::ATTRIBUTE_TANGENT,
            points
                .iter()
                .map(|v| v.tangent.to_array())
                .collect::<Vec<_>>(),
        )
        .with_inserted_attribute(
            Mesh::ATTRIBUTE_COLOR,
            points
                .iter()
                .map(|v| v.colour.to_array())
                .collect::<Vec<_>>(),
        )
        .with_inserted_attribute(
            Mesh::ATTRIBUTE_UV_0,
            points.iter().map(|v| v.uv.to_array()).collect::<Vec<_>>(),
        ),
    )
}
