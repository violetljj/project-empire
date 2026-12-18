//! Buildings without a v2 model yet stand as a massing model in their civilisation's manner, sized to
//! their footprint and flying their owner's colour (AGENTS red line 5: a missing asset degrades, it
//! never leaves a hole). A settled style is a plastered hall on a stone plinth under a dark gable; the
//! steppe raises a felt ger. Towers stand tall and narrow, landmarks taller than the rest. The meshes
//! are shared unit shapes scaled per building, so a town of placeholders costs a handful of batches.
use std::collections::BTreeMap;
use std::sync::OnceLock;

use bevy::prelude::*;

use super::lab::TEAM_COLOURS;

/// The packaged content the host plays: entity kinds, footprints and tags.
const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");

pub(crate) struct Definition {
    pub building: bool,
    /// Footprint side lengths, in tiles.
    pub tiles: (f32, f32),
    pub tags: Vec<String>,
}

fn definitions() -> &'static BTreeMap<String, Definition> {
    static DEFINITIONS: OnceLock<BTreeMap<String, Definition>> = OnceLock::new();
    DEFINITIONS.get_or_init(|| {
        let registry: serde_json::Value = serde_json::from_slice(REGISTRY).unwrap_or_default();
        let entities = registry["entities"].as_array().cloned().unwrap_or_default();
        entities
            .iter()
            .filter_map(|e| {
                let id = e["id"].as_str()?.to_owned();
                let tile = |axis: &str| e["footprint"][axis].as_f64().unwrap_or(1.0) as f32;
                let tags = e["tags"].as_array().map(|t| t.iter().filter_map(|t| t.as_str().map(str::to_owned)).collect()).unwrap_or_default();
                Some((id, Definition { building: e["kind"] == "building", tiles: (tile("tilesX"), tile("tilesY")), tags }))
            })
            .collect()
    })
}

pub(crate) fn definition(def_id: &str) -> Option<&'static Definition> {
    definitions().get(def_id)
}

/// Shared unit shapes and the palette.
#[derive(Resource)]
pub(crate) struct PlaceholderKit {
    cube: Handle<Mesh>,
    gable: Handle<Mesh>,
    drum: Handle<Mesh>,
    cone: Handle<Mesh>,
    pole: Handle<Mesh>,
    stone: Handle<StandardMaterial>,
    plaster: Handle<StandardMaterial>,
    timber: Handle<StandardMaterial>,
    slate: Handle<StandardMaterial>,
    felt: Handle<StandardMaterial>,
    felt_roof: Handle<StandardMaterial>,
    teams: Vec<Handle<StandardMaterial>>,
}

pub(crate) fn make_kit(mut commands: Commands, mut meshes: ResMut<Assets<Mesh>>, mut materials: ResMut<Assets<StandardMaterial>>) {
    let mut matte = |r: f32, g: f32, b: f32, roughness: f32| {
        materials.add(StandardMaterial { base_color: Color::srgb(r, g, b), perceptual_roughness: roughness, ..default() })
    };
    // A ridge along x, one unit long and wide, one unit high, its eaves at y = 0.
    let gable = Extrusion::new(Triangle2d::new(Vec2::new(-0.5, 0.0), Vec2::new(0.5, 0.0), Vec2::new(0.0, 1.0)), 1.0);
    commands.insert_resource(PlaceholderKit {
        cube: meshes.add(Cuboid::new(1.0, 1.0, 1.0)),
        gable: meshes.add(gable),
        drum: meshes.add(Cylinder::new(0.5, 1.0).mesh().resolution(20)),
        cone: meshes.add(Cone::new(0.5, 1.0).mesh().resolution(20)),
        pole: meshes.add(Cylinder::new(0.5, 1.0).mesh().resolution(6)),
        stone: matte(0.30, 0.28, 0.26, 0.95),
        plaster: matte(0.50, 0.45, 0.37, 0.92),
        timber: matte(0.26, 0.17, 0.10, 0.85),
        slate: matte(0.20, 0.21, 0.24, 0.8),
        felt: matte(0.58, 0.52, 0.42, 0.95),
        felt_roof: matte(0.45, 0.36, 0.27, 0.95),
        teams: TEAM_COLOURS
            .iter()
            .map(|&colour| materials.add(StandardMaterial { base_color: colour, perceptual_roughness: 0.75, ..default() }))
            .collect(),
    });
}

fn part(mesh: &Handle<Mesh>, material: &Handle<StandardMaterial>, at: Vec3, size: Vec3) -> impl Bundle {
    (Mesh3d(mesh.clone()), MeshMaterial3d(material.clone()), Transform::from_translation(at).with_scale(size))
}

/// A damaged asset pack must not plug a real road with a false wall.
/// Same canonical width, headroom and rotation as the authored halls.
pub(crate) fn open_hall(commands: &mut Commands, kit: &PlaceholderKit, team: Option<usize>) -> Entity {
    let mut root = commands.spawn((Transform::default(), Visibility::default()));
    root.with_children(|p| {
        for x in [-1.5, 1.5] {
            p.spawn(part(&kit.cube, &kit.stone, Vec3::new(x, 0.33, 0.), Vec3::new(0.97, 0.66, 2.9)));
            p.spawn(part(&kit.cube, &kit.plaster, Vec3::new(x, 1.46, 0.), Vec3::new(0.88, 1.64, 2.77)));
        }
        p.spawn(part(&kit.cube, &kit.timber, Vec3::new(0., 2.36, 0.), Vec3::new(3.93, 0.24, 2.89)));
        p.spawn(part(&kit.gable, &kit.slate, Vec3::new(0., 2.48, 0.), Vec3::new(4.14, 1.22, 3.08)));
        let cloth = &kit.teams[team.unwrap_or(0) % kit.teams.len()];
        for x in [-1.5, 1.5] {
            p.spawn(part(&kit.cube, cloth, Vec3::new(x, 1.96, 1.43), Vec3::new(0.54, 0.78, 0.1)));
        }
    });
    root.id()
}

/// The massing model of `def_id`, as a child-bearing entity standing on the ground at its origin.
pub(crate) fn spawn(commands: &mut Commands, kit: &PlaceholderKit, def: &Definition, style: Option<&str>, team: Option<usize>) -> Entity {
    let (w, d) = def.tiles;
    let has = |tag: &str| def.tags.iter().any(|t| t == tag);
    let tower = has("tower") || has("outpost");
    let landmark = has("landmark") || has("wonder");
    let team = kit.teams[team.unwrap_or(0) % kit.teams.len()].clone();
    let (fw, fd) = (w * 0.86, d * 0.86);
    let mut root = commands.spawn((Transform::default(), Visibility::default()));
    root.with_children(|p| {
        if has("stakes") || has("trap") {
            // Field stakes: a row of sharpened poles leaning outward.
            for i in 0..5 {
                let x = (i as f32 / 4.0 - 0.5) * fw;
                p.spawn((
                    Mesh3d(kit.pole.clone()),
                    MeshMaterial3d(kit.timber.clone()),
                    Transform::from_xyz(x, 0.25, 0.0).with_rotation(Quat::from_rotation_x(0.5)).with_scale(Vec3::new(0.06, 0.6, 0.06)),
                ));
            }
            return;
        }
        if style == Some("steppe_nomad") && !tower {
            // A felt ger, larger for larger footprints; landmarks stand on a low timber deck.
            let r = fw.min(fd);
            let wall = 0.32 * r.max(1.0) + if landmark { 0.4 } else { 0.0 };
            p.spawn(part(&kit.drum, &kit.felt, Vec3::new(0.0, wall / 2.0, 0.0), Vec3::new(r, wall, r)));
            p.spawn(part(&kit.drum, &kit.timber, Vec3::new(0.0, wall * 0.82, 0.0), Vec3::new(r * 1.01, wall * 0.08, r * 1.01)));
            p.spawn(part(&kit.cone, &kit.felt_roof, Vec3::new(0.0, wall + r * 0.18, 0.0), Vec3::new(r * 1.06, r * 0.36, r * 1.06)));
            let mast = wall + r * 0.36 + 0.9;
            p.spawn(part(&kit.pole, &kit.timber, Vec3::new(0.0, mast / 2.0, 0.0), Vec3::new(0.05, mast, 0.05)));
            p.spawn(part(&kit.cube, &team, Vec3::new(0.22, mast - 0.18, 0.0), Vec3::new(0.4, 0.26, 0.02)));
            return;
        }
        // A settled hall (or a tower) on a stone plinth.
        let (bw, bd) = if tower { (fw * 0.7, fd * 0.7) } else { (fw, fd) };
        let plinth = 0.26;
        let wall = if tower { 1.6 + 0.5 * w } else { 0.55 + 0.22 * w.max(d) } + if landmark { 0.6 } else { 0.0 };
        let roof = if tower { 0.5 * bw } else { 0.42 * bw.min(bd).max(1.0) };
        p.spawn(part(&kit.cube, &kit.stone, Vec3::new(0.0, plinth / 2.0, 0.0), Vec3::new(fw + 0.12, plinth, fd + 0.12)));
        p.spawn(part(&kit.cube, &kit.plaster, Vec3::new(0.0, plinth + wall / 2.0, 0.0), Vec3::new(bw, wall, bd)));
        // A timber girt under the eaves, in the owner's colour on landmarks.
        let girt = if landmark { &team } else { &kit.timber };
        p.spawn(part(&kit.cube, girt, Vec3::new(0.0, plinth + wall * 0.88, 0.0), Vec3::new(bw + 0.03, wall * 0.08, bd + 0.03)));
        // The gable is extruded along z; the ridge turns to run along the longer side.
        let (span, length, turn) = if bw >= bd { (bd, bw, std::f32::consts::FRAC_PI_2) } else { (bw, bd, 0.0) };
        p.spawn((
            Mesh3d(kit.gable.clone()),
            MeshMaterial3d(kit.slate.clone()),
            Transform::from_xyz(0.0, plinth + wall, 0.0)
                .with_rotation(Quat::from_rotation_y(turn))
                .with_scale(Vec3::new(span + 0.16, roof, length + 0.16)),
        ));
        let top = plinth + wall + roof;
        p.spawn(part(&kit.pole, &kit.timber, Vec3::new(0.0, top + 0.35, 0.0), Vec3::new(0.05, 0.7, 0.05)));
        p.spawn(part(&kit.cube, &team, Vec3::new(0.2, top + 0.55, 0.0), Vec3::new(0.36, 0.24, 0.02)));
    });
    root.id()
}
