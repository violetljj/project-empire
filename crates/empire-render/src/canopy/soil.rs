//! A standing tree owns its imprint. The cells come from scenery the viewer
//! actually knows, never from a live list of trees behind the fog.
use bevy::gltf::GltfMaterialName;
use bevy::mesh::MeshTag;
use bevy::prelude::*;
use empire_contracts::map::MapDocument;

use crate::battlefield::{ELEVATION_STEP, ground_height};
use crate::fog::FogImage;
use crate::wind::Sway;

/// Remains on the actor when a felled neighbour promotes its interior mesh.
#[derive(Component)]
pub(crate) struct Root {
    pub(crate) bed: [u8; 2],
    habit: super::habit::Habit,
    banks: u32,
}

impl Root {
    pub(crate) fn planted(path: &str, scale: f32, at: Vec3, map: &MapDocument) -> Option<Self> {
        let model = path.strip_prefix("models/v2/v2_")?.strip_suffix(".glb")?;
        let species = model.trim_end_matches("_v2").trim_end_matches("_v3");
        // Soil-line width, not the canopy span or the simulation obstacle.
        let (radius, litter) = match species {
            "oak_tree" => (0.29, 1),
            "birch_tree" => (0.12, 2),
            "pine_tree" => (0.18, 3),
            "palm_tree" => (0.21, 4),
            "bamboo_grove" => (0.30, 5),
            "sakura_tree" => (0.27, 6),
            _ => return None,
        };
        let bed = [(radius * scale * 255.).round() as u8, litter];
        let banks = drops(|x, z| at.y - ground_height(map, at.x + x, at.z + z));
        Some(Self { bed, banks, habit: super::habit::Habit::at(at.xz().floor().as_ivec2()) })
    }
}

// These are the eight corners of the four half-tile cells around the stem,
// in world axes. One nibble per corner, measured in quarter-levels. Round
// non-integral cuts (e.g. river beds) into the earth, never into open air.
// The uphill soil can naturally cover an exposed root. Do not lift it.
fn drops(depth: impl Fn(f32, f32) -> f32) -> u32 {
    let corners = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)];
    corners.into_iter().enumerate().fold(0, |bits, (i, (x, z))| {
        let d = depth(x as f32 * 0.5, z as f32 * 0.5);
        let value = (d * (4. / ELEVATION_STEP)).ceil().clamp(0., 15.) as u32;
        bits | (value << (4 * i))
    })
}

/// Bark is also used for fences and cut logs. Only a standing tree
/// has a damp skirt at its soil line.
#[derive(Component)]
pub(crate) struct Trunk;

pub(crate) const BARK: f32 = -0.4375;

/// Flat stands take the ordinary shared material. On an incline, give the
/// wood (not the leaves) the existing two-pass vegetation vertex program.
/// Models and textures stay instanced even where the bank changes per tree.
pub(crate) fn settle(
    mut commands: Commands,
    added: Query<(Entity, &GltfMaterialName), Added<Mesh3d>>,
    parents: Query<&ChildOf>,
    roots: Query<&Root>,
) {
    for (entity, slot) in &added {
        if let Some(root) = parents.iter_ancestors(entity).find_map(|a| roots.get(a).ok())
        {
            if super::Crown::from_slot(&slot.0).is_some() {
                commands.entity(entity).insert(root.habit);
                continue;
            }
            if slot.0 == "Empire PBR/wood_bark" {
                commands.entity(entity).insert(Trunk);
            }
            if root.banks != 0 {
                commands.entity(entity).insert((Sway, MeshTag::new(root.banks)));
            }
        }
    }
}

/// The ground already reads the visibility image. Its two *unfiltered* spare
/// channels hold a small contact patch per standing tree. No extra texture,
/// no decal draw, and a remembered tree stays rooted until the viewer returns.
pub(crate) fn impressions(
    fog: Option<Res<FogImage>>,
    mut images: ResMut<Assets<Image>>,
    trees: Query<(&Root, &Transform)>,
    added: Query<(), Added<Root>>,
    mut gone: RemovedComponents<Root>,
) {
    let Some(fog) = fog else { return };
    let changed = gone.read().count() > 0 || !added.is_empty();
    if !fog.is_changed() && !changed {
        return;
    }
    let Some(mut image) = images.get_mut(&fog.0) else {
        return;
    };
    let (width, height) = (image.width() as usize, image.height() as usize);
    let Some(pixels) = image.data.as_mut() else {
        return;
    };
    for pixel in pixels.as_chunks_mut::<4>().0 {
        pixel[2..].fill(0);
    }
    for (root, at) in &trees {
        let p = at.translation.xz();
        if (p.fract() - Vec2::splat(0.5)).abs().max_element() > 0.05 {
            continue; // Non-cell-centred props must not leave an offset ring.
        }
        let (x, z) = (p.x as usize, p.y as usize);
        if x < width && z < height {
            let start = (z * width + x) * 4;
            pixels[start + 2..start + 4].copy_from_slice(&root.bed);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_downhill_side_enters_the_bank() {
        assert_eq!(drops(|_, _| 0.), 0);
        assert_eq!(drops(|_, _| -1.), 0);
        assert_eq!(drops(|_, _| 9.), u32::MAX);
        // One falling step east: E/NE/SE are half a level below the foot.
        assert_eq!(drops(|x, _| ELEVATION_STEP * x), 0x2020_0020);
        assert_eq!(drops(|_, z| -ELEVATION_STEP * z), 0x0022_0200);
        // A diagonal cliff across the east and south neighbours.
        assert_eq!(drops(|x, z| if x > 0. && z > 0. { 0.5625 } else { 0. }), 0x3000_0000);
    }

    #[test]
    fn a_felled_tree_leaves_no_patch_and_no_change_in_visibility() {
        let mut app = App::new();
        let mut images = Assets::<Image>::default();
        let mut image = crate::fog::fog_image(3, 2);
        image.data.as_mut().unwrap().fill(109);
        let id = images.add(image);
        app.insert_resource(FogImage(id.clone())).insert_resource(images).add_systems(Update, impressions);
        let tree = app.world_mut().spawn((Root { bed: [56, 6], banks: 0, habit: super::super::habit::Habit(0) }, Transform::from_xyz(1.5, 0., 0.5))).id();
        app.update();
        let sample = |app: &App| app.world().resource::<Assets<Image>>().get(&id).unwrap().data.clone().unwrap();
        assert_eq!(&sample(&app)[4..8], &[109, 109, 56, 6]);
        app.world_mut().despawn(tree);
        app.update();
        assert!(sample(&app).as_chunks::<4>().0.iter().all(|p| *p == [109, 109, 0, 0]));
    }
}
