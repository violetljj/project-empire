//! Find the open end of the weapon in an issued Waterline rig. A mast,
//! ensign or the sinking take in a VAT's bounds is not a gun position.
//! The same unit definition can be a broadside or a bow chaser.
use bevy::{
    gltf::{Gltf, GltfSkin},
    mesh::VertexAttributeValues as V,
    prelude::*,
};

#[derive(Clone, Copy)]
pub(crate) enum Battery {
    Bow(Vec3),
    Siphon(&'static [[i16; 3]]),
    Ports { fore: Vec3, aft: Vec3 },
    Rail,
}

impl Battery {
    pub(super) fn measure(gltf: &Gltf, skin: &GltfSkin, mesh: &Mesh) -> Option<Self> {
        let V::Uint16x4(joints) = mesh.attribute(Mesh::ATTRIBUTE_JOINT_INDEX)? else {
            return None;
        };
        let positions = mesh.attribute(Mesh::ATTRIBUTE_POSITION)?.as_float3()?;
        let bone = |name: &str| {
            let node = gltf.named_nodes.get(name)?;
            skin.joints.iter().position(|j| j == node)
        };
        if bone("Nozzle").is_some() {
            // Only the first pump pays to decode these short CPU paths.
            // The position textures themselves remain render-world only.
            for (asset, line) in pipes() {
                if gltf.named_nodes.contains_key(asset.as_str()) && line.len() > 1 {
                    return Some(Self::Siphon(line));
                }
            }
        }
        let side = bone("BroadsideR");
        let Some(which) = side.or_else(|| bone("BowRig")).or_else(|| bone("Nozzle")) else {
            // The four-bank longboat fires four different bows over its
            // raised side, with no single mechanical joint on the prow.
            return (bone("OarL4").is_some() && bone("OarR4").is_some() && bone("Sail").is_some())
                .then_some(Self::Rail);
        };
        let piece = positions
            .iter()
            .zip(joints)
            .filter(|(_, j)| usize::from(j[0]) == which)
            .map(|(p, _)| Vec3::from_array(*p));
        rim(piece, side.is_some())
    }

    pub(crate) fn pump(self, phase: f32) -> Vec3 {
        match self {
            Self::Siphon(line) => mouth(line, phase),
            other => other.outlet(0),
        }
    }

    pub(crate) fn broadside(self) -> bool {
        matches!(self, Self::Ports { .. })
    }

    pub(crate) fn outlet(self, lane: usize) -> Vec3 {
        match self {
            Self::Bow(p) => p,
            Self::Siphon(line) => mouth(line, 0.),
            Self::Ports { fore, aft } => {
                if lane.is_multiple_of(2) {
                    fore
                } else {
                    aft
                }
            }
            Self::Rail => {
                let side = if lane.is_multiple_of(2) { 1. } else { -1. };
                Vec3::new(side * 0.231, 0.51, if lane < 2 { 0.68 } else { 0.37 })
            }
        }
    }
}

type Pipes = std::collections::BTreeMap<String, Vec<[i16; 3]>>;

fn pipes() -> &'static Pipes {
    static TRAILS: std::sync::OnceLock<Pipes> = std::sync::OnceLock::new();
    TRAILS.get_or_init(|| {
        serde_json::from_str(include_str!("score/nozzles.json")).unwrap_or_default()
    })
}

fn mouth(line: &[[i16; 3]], phase: f32) -> Vec3 {
    let n = line.len() - 1;
    let p = phase.clamp(0., 1.) * n as f32;
    let index = (p as usize).min(n - 1);
    let point = |i: usize| Vec3::from_array(line[i].map(f32::from)) * 0.001;
    point(index).lerp(point(index + 1), p - index as f32)
}

fn rim(piece: impl Iterator<Item = Vec3> + Clone, broadside: bool) -> Option<Battery> {
    let reach = |v: Vec3| if broadside { v.x } else { v.z };
    let end = piece.clone().map(reach).reduce(f32::max)?;
    if !(0.4..1.5).contains(&end) {
        return None;
    }
    let ring = piece.filter(|v| end - reach(*v) < 0.012);
    // Use the centre of the lip, not the most tessellated cheek of the
    // casting. The short western bores are staggered along the same rail.
    let centre = |z: Option<f32>| {
        let mut lo = Vec3::splat(f32::INFINITY);
        let mut hi = Vec3::splat(f32::NEG_INFINITY);
        let mut samples = 0;
        for p in ring
            .clone()
            .filter(|v| z.is_none_or(|z| (v.z - z).abs() < 0.189))
        {
            lo = lo.min(p);
            hi = hi.max(p);
            samples += 1;
        }
        if samples < 3 || (hi - lo).max_element() > 0.4 {
            return None;
        }
        let mut p = lo.midpoint(hi);
        if broadside {
            p.x = end;
        } else {
            p.z = end;
        }
        Some(p)
    };
    if broadside {
        let near = ring.clone().map(|p| p.z).reduce(f32::max)?;
        let far = ring.clone().map(|p| p.z).reduce(f32::min)?;
        if near - far < 0.38 {
            return None;
        }
        Some(Battery::Ports {
            fore: centre(Some(near))?,
            aft: centre(Some(far))?,
        })
    } else {
        Some(Battery::Bow(centre(None)?))
    }
}

/// Outboard faces at the rail, not the VAT bounds (which include oars,
/// the mast and the sinking pose). One tiny support polygon per hull.
pub(crate) struct Hull {
    planes: [(Vec2, f32); 16],
    height: f32,
}

impl Hull {
    pub(super) fn measure(gltf: &Gltf, skin: &GltfSkin, mesh: &Mesh) -> Option<Self> {
        let node = gltf.named_nodes.get("Hull")?;
        let index = skin.joints.iter().position(|j| j == node)?;
        let V::Uint16x4(joints) = mesh.attribute(Mesh::ATTRIBUTE_JOINT_INDEX)? else {
            return None;
        };
        let positions = mesh.attribute(Mesh::ATTRIBUTE_POSITION)?.as_float3()?;
        Self::polygon(
            positions
                .iter()
                .zip(joints)
                .filter(|(_, j)| usize::from(j[0]) == index)
                .map(|(&p, _)| Vec3::from_array(p)),
        )
    }

    fn polygon(points: impl Iterator<Item = Vec3>) -> Option<Self> {
        let mut planes = std::array::from_fn(|i| {
            (
                Vec2::from_angle(i as f32 * std::f32::consts::TAU / 16.),
                0_f32,
            )
        });
        let mut height = 0_f32;
        for p in points.filter(|p| (0.053..0.44).contains(&p.y)) {
            for (normal, limit) in &mut planes {
                *limit = limit.max(normal.dot(p.xz()));
            }
            height = height.max(p.y);
        }
        planes
            .iter()
            .all(|(_, d)| *d > 0.11)
            .then_some(Self { planes, height })
    }

    /// Keep the displaced water in the footprint of the observed hull.
    /// The opposing support distances also locate an offset model pivot.
    pub(crate) fn footprint(&self, deck: Transform) -> (Vec2, Vec2, Vec2) {
        let axis = |i: usize| {
            let pos = self.planes[i].1;
            let neg = self.planes[i + 8].1;
            let d = self.planes[i].0;
            let axis = (deck.rotation * (deck.scale * Vec3::new(d.x, 0., d.y))).xz();
            (axis * (0.5 * (pos - neg)), axis * (0.5 * (pos + neg)))
        };
        let (x, beam) = axis(0);
        let (z, keel) = axis(4);
        (deck.translation.xz() + x + z, beam, keel)
    }

    /// Back outwards along the witnessed course until it meets a plank.
    /// A sideways broadside hull is not aligned to the unit's sim facing.
    pub(crate) fn strike(&self, deck: Transform, travel: Vec2) -> Option<Vec3> {
        let back = deck.rotation.inverse() * Vec3::new(-travel.x, 0., -travel.y);
        let ray = (back.xz() / deck.scale.xz()).try_normalize()?;
        let reach = self
            .planes
            .iter()
            .filter_map(|(axis, extent)| {
                let d = axis.dot(ray);
                (d > 0.001).then(|| extent / d)
            })
            .reduce(f32::min)?;
        let p = ray * (reach + 0.008);
        Some(deck.transform_point(Vec3::new(p.x, self.height * 0.89, p.y)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strike_the_near_plank_after_the_ship_has_turned_not_its_mast_or_oars() {
        let points = [
            Vec3::new(0.3, 0.4, 0.),
            Vec3::new(-0.3, 0.4, 0.),
            Vec3::new(0., 0.4, -0.9),
            Vec3::new(0., 0.4, 1.1),
            Vec3::new(1.7, 0.01, 0.),
            Vec3::new(1.7, 1.45, 0.),
        ];
        let hull = Hull::polygon(points.into_iter()).unwrap();
        let mut deck = Transform::from_xyz(5., 1., 7.);
        let side = hull.strike(deck, -Vec2::X).unwrap();
        assert!((side.x - 5.308).abs() < 0.001 && (1.3..1.4).contains(&side.y));
        deck.rotate_y(std::f32::consts::FRAC_PI_2);
        let bow = hull.strike(deck, -Vec2::X).unwrap();
        assert!((bow.x - 6.108).abs() < 0.001 && (bow.z - 7.).abs() < 0.001);
        assert!(hull.strike(deck, Vec2::ZERO).is_none());
        let (at, beam, keel) = hull.footprint(deck);
        assert!((at.x + keel.x - 6.1).abs() < 0.001);
        assert!((beam.y + 0.3).abs() < 0.001 && keel.y.abs() < 0.001);
    }

    #[test]
    fn the_feed_end_rises_and_recoils_with_the_issued_pipe_not_the_waterline() {
        assert!(!pipes().is_empty());
        for line in pipes().values() {
            assert!(line.len() >= 2);
            let rig = Battery::Siphon(line);
            let bore = rig.outlet(0);
            assert!(rig.pump(7. / 37.).distance(bore) < 0.002);
            let kick = rig.pump(13. / 37.) - bore;
            assert!(kick.z < -0.2 && kick.y > 0.075 && kick.x.abs() < 0.008);
            assert!(rig.pump(1.).distance(bore) < 0.002);
        }
    }

    #[test]
    fn the_rim_is_not_a_mean_of_all_the_ports_or_the_gun_carriage() {
        let lip = |z: f32| {
            [
                Vec3::new(0.67, 0.35, z),
                Vec3::new(0.667, 0.41, z + 0.06),
                Vec3::new(0.669, 0.47, z - 0.06),
                Vec3::new(0.31, 0.22, z),
            ]
        };
        let bores = [-0.46, 0., 0.46].into_iter().flat_map(lip);
        let guns = rim(bores, true).expect("three separate rims");
        assert!(guns.broadside());
        for i in 0..2 {
            let station = if i == 0 { 0.46 } else { -0.46 };
            assert!(guns.outlet(i).distance(Vec3::new(0.67, 0.41, station)) < 1e-5);
        }
        let chaser = rim(
            lip(1.2).into_iter().map(|p| Vec3::new(p.z - 1.2, p.y, p.x)),
            false,
        )
        .expect("front ring");
        assert!(!chaser.broadside());
        assert!(chaser.outlet(1).distance(Vec3::new(0., 0.41, 0.67)) < 1e-5);
        assert!(rim(std::iter::empty(), false).is_none());
    }
}
