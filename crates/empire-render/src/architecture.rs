//! Local building traditions, cut to fit the actual glTF (including age/tier swaps).
//! One extra mesh per design, not per town or player. The scene owns its joinery, so
//! construction cuts, fog, demolition and replacement all follow the original model.
use std::collections::HashMap;

use bevy::gltf::GltfMaterialName;
use bevy::mesh::VertexAttributeValues;
use bevy::prelude::*;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};

mod byzantine_med;
mod desert_oasis;
mod east_asia;
mod ironforge_guild;
mod kit;
pub(crate) mod masonry;
mod meso_sun;
mod mills;
mod nordic_viking;
pub(crate) mod patina;
pub(crate) mod relief;
mod ramparts;
mod review;
mod specialties;
mod steppe_nomad;
pub(crate) mod surfaces;
mod west_europe;

pub(crate) use kit::{Kit, Stock};
pub(super) use review::review_requested;
pub(crate) use specialties::Specialty;

type Builder = fn(&mut Kit, &Site, &str);
const TRADITIONS: [(&str, Builder); 8] = [
    ("west_europe", west_europe::build),
    ("steppe_nomad", steppe_nomad::build),
    ("east_asia", east_asia::build),
    ("desert_oasis", desert_oasis::build),
    ("nordic_viking", nordic_viking::build),
    ("meso_sun", meso_sun::build),
    ("byzantine_med", byzantine_med::build),
    ("ironforge_guild", ironforge_guild::build),
];

pub(crate) struct Site<'a> {
    w: f32,
    d: f32,
    pub(crate) h: f32,
    variant: &'a str,
    source: &'a Mesh,
}

impl<'a> Site<'a> {
    pub(crate) fn survey(source: &'a Mesh, variant: &'a str) -> Option<Self> {
        let VertexAttributeValues::Float32x3(positions) = source.attribute(Mesh::ATTRIBUTE_POSITION)? else {
            return None;
        };
        let _faces = source.triangles().ok()?;
        let (mut lo, mut hi) = (Vec3::splat(f32::INFINITY), Vec3::splat(f32::NEG_INFINITY));
        for &p in positions {
            lo = lo.min(Vec3::from(p));
            hi = hi.max(Vec3::from(p));
        }
        let span = hi - lo;
        Some(Self { w: span.x, d: span.z, h: hi.y, variant, source })
    }

    // Highest roof over a fixing point. Project the actual triangle rather than
    // approximating it with its AABB (notably wrong on tents and swept corners).
    pub(crate) fn roof(&self, x: f32, z: f32) -> f32 {
        let mut high = 0.0_f32;
        for face in self.source.triangles().expect("surveyed glTF triangle list") {
            let [a, b, c] = face.vertices;
            if a.y.max(b.y).max(c.y) <= high
                || x < a.x.min(b.x).min(c.x)
                || x > a.x.max(b.x).max(c.x)
                || z < a.z.min(b.z).min(c.z)
                || z > a.z.max(b.z).max(c.z)
            {
                continue;
            }
            let (ab, ac, ap) = ((b - a).xz(), (c - a).xz(), Vec2::new(x, z) - a.xz());
            let det = ab.perp_dot(ac);
            if det.abs() < 1e-9 {
                continue;
            }
            let (u, v) = (ap.perp_dot(ac) / det, ab.perp_dot(ap) / det);
            if u >= -1e-5 && v >= -1e-5 && u + v <= 1.00001 {
                high = high.max(a.y + (b.y - a.y) * u + (c.y - a.y) * v);
            }
        }
        high
    }
}

fn design(stem: &str) -> Option<(Builder, &str, &str)> {
    let name = stem.strip_prefix("v2_")?;
    TRADITIONS.iter().find_map(|&(style, build)| {
        let (role, tail) = name.split_once(style)?;
        let role = role.strip_suffix('_')?;
        let variant = if tail.is_empty() { "" } else { tail.strip_prefix('_')? };
        // Not houses: a packed camp moves, and district outlines/arrival markers
        // are already complete overlays drawn by the mechanics systems.
        (!matches!(
            role,
            "ox_cart" | "mercenary_arrival" | "ward_complete" | "ward_incomplete" | "ward_gate" | "field_stakes"
        ))
        .then_some((build, role, variant))
    })
}

pub(super) struct ArchitecturePlugin;
impl Plugin for ArchitecturePlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<Joinery>()
            .add_observer(install)
            .add_systems(Update, mills::turn)
            .add_systems(PostUpdate, ramparts::align.before(TransformSystems::Propagate));
        if review_requested() {
            review::enable(app);
        }
    }
}

#[derive(Resource, Default)]
pub(crate) struct Joinery {
    pub(crate) material: Option<Handle<StandardMaterial>>,
    sails: Option<Handle<Mesh>>,
    by_model: HashMap<(String, Option<Specialty>), Handle<Mesh>>,
}

#[allow(clippy::too_many_arguments)] // glTF instance, shared sources and renderer caches
fn install(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    roots: Query<(&WorldAssetRoot, Option<&Specialty>)>,
    children: Query<&Children>,
    nodes: Query<&Name, Without<Mesh3d>>,
    parents: Query<&ChildOf>,
    parts: Query<(&Mesh3d, &GltfMaterialName)>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut images: ResMut<Assets<Image>>,
    mut cache: ResMut<Joinery>,
    review: Option<Res<review::Plate>>,
) {
    let root = ready.entity;
    let Ok((world, specialty)) = roots.get(root) else { return };
    let Some(path) = world.0.path() else { return };
    let Some(stem) = path.path().file_stem().and_then(|s| s.to_str()) else { return };
    let ford = review.is_some() && stem.starts_with("lot-");
    let shape = design(stem).or_else(|| {
        ford.then(|| (TRADITIONS[0].1, stem.trim_start_matches("lot-"), ""))
    });
    if specialty.is_none() && (stem == "lot-mill" || shape.is_some_and(|(_, role, _)| role == "mill")) {
        for node in children.iter_descendants(root) {
            let Ok(name) = nodes.get(node) else { continue };
            let owner = if review.is_some() { None } else { parents.get(root).ok().map(ChildOf::parent) };
            let Some(drive) = mills::Drive::from_node(name.as_str(), owner) else {
                continue;
            };
            if drive.needs_lattice() {
                let frame = cache.sails.get_or_insert_with(|| meshes.add(mills::lattice())).clone();
                let surface = cache.material.get_or_insert_with(|| materials.add(surfaces::material(&mut images)));
                commands.entity(node).with_child((Mesh3d(frame), MeshMaterial3d(surface.clone())));
            }
            debug!("mill drive: {stem} {name}");
            commands.entity(node).insert(drive);
            break;
        }
    }
    let Some((build, role, variant)) = shape else { return };
    // The authoring node, not a second roster of roles, owns this contract.
    // A fitted tower already has its gallery. Legacy assets still need joinery
    // and specialty aliases still need the details of their new profession.
    let fitted = ford || specialty.is_none()
        && children.iter_descendants(root).any(|e| nodes.get(e).is_ok_and(|n| n.ends_with("__fitted")));
    if fitted && review.is_none() {
        if let Ok(parent) = parents.get(root)
            && let Some(section) = ramparts::Section::from_role(role, || {
                children.iter_descendants(root).find(|&piece| {
                    parts.get(piece).is_ok_and(|(_, slot)| slot.0 == "MAT_BUILDING_ATLAS")
                })
            })
        {
            commands.entity(parent.parent()).try_insert(section);
        }
        return;
    }
    let key = (stem.to_owned(), specialty.copied());
    let mesh = if let Some(mesh) = cache.by_model.get(&key) {
        mesh.clone()
    } else {
        // On a flagged wall the glTF lists the cloth first. Fit to the wall body,
        // not to that tiny primitive. Survey runs once per model, never per frame.
        let mut bodies = children
            .iter_descendants(root)
            .filter_map(|e| parts.get(e).ok())
            .filter(|(_, slot)| slot.0 == "MAT_BUILDING_ATLAS" || ford && slot.0 == "MAT_FORD")
            .peekable();
        if bodies.peek().is_none() {
            return;
        }
        let Some(site) = bodies
            .filter_map(|(part, _)| meshes.get(&part.0).and_then(|source| Site::survey(source, variant)))
            .max_by(|a, b| (a.w * a.d).total_cmp(&(b.w * b.d)))
        else {
            warn!("architecture: {stem} has no readable triangle stream");
            return;
        };
        let mut kit = Kit::default();
        if let Some(form) = specialty {
            form.build(&mut kit, &site);
        } else if !fitted {
            build(&mut kit, &site, role);
        }
        if let Some(plate) = review {
            plate.arrange(&mut commands, root, stem, &site, &kit);
        }
        if fitted {
            return;
        }
        if kit.indices.is_empty() {
            warn!("architecture: no fittings for {stem}");
            return;
        }
        let handle = meshes.add(kit.finish());
        cache.by_model.insert(key, handle.clone());
        handle
    };
    let surface = cache.material.get_or_insert_with(|| materials.add(surfaces::material(&mut images)));
    commands.entity(root).with_child((Mesh3d(mesh), MeshMaterial3d(surface.clone())));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_core_design_adds_finite_geometry_not_just_a_colour() {
        let source = Mesh::from(Cuboid::new(3., 4., 3.));
        for (style, _) in TRADITIONS {
            for role in review::TYPES {
                let stem = format!("v2_{role}_{style}");
                let (build, parsed, _) = design(&stem).expect("architecture key");
                assert_eq!(parsed, role);
                let site = Site::survey(&source, if role == "town_center" { "castle" } else { "" }).unwrap();
                let mut kit = Kit::default();
                build(&mut kit, &site, role);
                assert!(!kit.indices.is_empty(), "{stem}");
                assert!(kit.points.iter().all(|&p| Vec3::from(p).is_finite()), "{stem}");
                assert!(kit.indices.iter().all(|&i| (i as usize) < kit.points.len()), "{stem}");
            }
        }
    }

    #[test]
    fn roof_contacts_follow_slopes_not_the_peak_or_the_platform() {
        use bevy::{asset::RenderAssetUsages, mesh::PrimitiveTopology};
        let roof = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default())
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_POSITION,
                vec![[-1., 0., -1.], [1., 0., -1.], [0., 0., 1.], [-1., 1., -1.], [1., 1., -1.], [0., 3., 1.]],
            )
            .with_inserted_indices(bevy::mesh::Indices::U16(vec![0, 1, 2, 3, 4, 5]));
        let site = Site::survey(&roof, "tier3").unwrap();
        assert!((site.roof(0., 0.) - 2.).abs() < 1e-5);
        assert_eq!(site.roof(0.9, 0.95), 0.);
        assert_eq!(design("v2_house_east_asia_tier3").unwrap().2, "tier3");
        assert!(design("v2_ox_cart_steppe_nomad").is_none());
    }
}
