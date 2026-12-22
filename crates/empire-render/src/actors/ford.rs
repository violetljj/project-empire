//! Six visual states of the same review town. Only installed by the local
//! art viewer; no player view, navigation, content rules or match state edits.
use super::{
    BattlefieldMap, KindState, Plot, Team, UnitLibrary, WorldAssetRoot, asset_root, unit_look, vat,
};
use bevy::ecs::system::EntityCommands;
use bevy::prelude::*;

const KEYS: [KeyCode; 6] = [
    KeyCode::Digit1,
    KeyCode::Digit2,
    KeyCode::Digit3,
    KeyCode::Digit4,
    KeyCode::Digit5,
    KeyCode::Digit6,
];

// Scene recipe exported by hearthford/oaths.py. World space Y-up. Items are
// (asset, position, scale, yaw, plot or VAT clip, motion, dye). Motion is
// [distance, speed, phase] plus optional XYZ waypoints. A negative distance
// encodes wheel rotation around a local hub instead.
type Item = (String, [f32; 3], [f32; 3], f32, String, Vec<f32>, usize);

#[derive(Resource)]
struct Review {
    pages: Vec<(String, Vec<Item>)>,
    selected: usize,
    loaded: Option<usize>,
    waiting: Vec<usize>,
}

#[derive(Component)]
struct Exhibit;

#[derive(Component)]
struct Motion {
    start: Transform,
    parameters: [f32; 3],
    route: Vec<Vec3>,
    boat: bool,
}

// Ground cover is already shaded at its roots in the mesh. Do not draw
// every crossed grass card again into both shadow maps.
#[derive(Component)]
struct GroundCover;

fn ground_shadows(
    mut commands: Commands,
    meshes: Query<Entity, Added<Mesh3d>>,
    parents: Query<&ChildOf>,
    cover: Query<(), With<GroundCover>>,
) {
    for mesh in &meshes {
        if parents.iter_ancestors(mesh).any(|a| cover.contains(a)) {
            commands.entity(mesh).insert(bevy::light::NotShadowCaster);
        }
    }
}

#[derive(Component)]
struct Hearth(f32);

impl Motion {
    fn attach(root: &mut EntityCommands, start: Transform, data: &[f32], asset: &str) {
        let &[length, speed, phase, ref points @ ..] = data else {
            return;
        };
        if length == 0. {
            return;
        }
        let route = points
            .as_chunks::<3>()
            .0
            .iter()
            .copied()
            .map(Vec3::from_array)
            .collect();
        root.insert(Self {
            start,
            parameters: [length, speed, phase],
            route,
            boat: asset.ends_with("/skiff.glb"),
        });
    }

    fn sample(&self, mut distance: f32) -> Vec3 {
        let mut a = self.start.translation;
        for &b in &self.route {
            let len = a.distance(b);
            if distance <= len {
                return a.lerp(b, distance / len.max(0.0001));
            }
            distance -= len;
            a = b;
        }
        a
    }
}

pub(super) fn install(app: &mut App) {
    let Ok(page) = std::env::var("EMPIRE_FORD") else {
        return;
    };
    let market = std::env::var_os("EMPIRE_FORD_MARKET").is_some();
    let path = asset_root().join(if market {
        "patina/town.json"
    } else {
        "ford/town.json"
    });
    let read = std::fs::read_to_string(&path)
        .map_err(|e| e.to_string())
        .and_then(|s| {
            serde_json::from_str::<Vec<(String, Vec<Item>)>>(&s).map_err(|e| e.to_string())
        });
    let pages = match read {
        Ok(pages) if pages.len() == KEYS.len() => pages,
        other => {
            warn!(
                "Ford review unavailable at {}: {:?}",
                path.display(),
                other.err()
            );
            return;
        }
    };
    let selected = page.parse::<usize>().unwrap_or(1).clamp(1, KEYS.len()) - 1;
    app.insert_resource(Review {
        pages,
        selected,
        loaded: None,
        waiting: Vec::new(),
    })
    .add_systems(Update, (select, residents, animate).chain());
    if market {
        app.add_systems(Update, (drift.after(animate), ground_shadows));
    }
}

fn select(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    keys: Res<ButtonInput<KeyCode>>,
    (assets, mut library): (Res<AssetServer>, ResMut<UnitLibrary>),
    mut review: ResMut<Review>,
    old: Query<Entity, With<Exhibit>>,
    mut windows: Query<&mut Window>,
) {
    let active = field.is_some_and(|f| f.document.id == "hearthford_oaths");
    let review = &mut *review;
    if let Some(index) = KEYS.iter().position(|k| keys.just_pressed(*k)) {
        review.selected = index;
    }
    let page = review.selected;
    let next = active.then_some(page);
    if next == review.loaded {
        return;
    }
    for e in &old {
        commands.entity(e).try_despawn();
    }
    review.waiting.clear();
    review.loaded = next;
    if !active {
        return;
    }
    let (title, items) = &review.pages[page];
    for mut window in &mut windows {
        window.title = format!("风磨渡  ·  {title}      [ 1–6 切换画卷 ]");
    }
    for (i, (asset, at, scale, yaw, role, motion, dye)) in items.iter().enumerate() {
        if let Some(name) = asset.strip_prefix('@') {
            unit_look(name.to_owned(), false, &mut library, &assets);
            review.waiting.push(i);
            continue;
        }
        let transform = placement(*at, *scale, *yaw);
        if asset == "~hearth" {
            commands.spawn((Exhibit, transform, Hearth(i as f32 * 2.731)));
            continue;
        }
        let mut root = commands.spawn((
            Exhibit,
            transform,
            WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(asset.clone()))),
            Team(*dye),
        ));
        if matches!(
            asset.strip_prefix("patina/assets/models/"),
            Some("meadow.glb" | "rye.glb" | "herbs.glb" | "brake.glb" | "hedge.glb" | "cartway.glb")
        ) {
            root.insert(GroundCover);
        }
        if !role.is_empty() {
            root.insert(Plot::new(role, 0, 1_000_000 + i as u32, 1.));
        }
        Motion::attach(&mut root, transform, motion, asset);
    }
    info!(target:"empire_client::render::battlefield","FORD_PAGE {}: {title} ({} objects, {} residents)",page+1,items.len(),review.waiting.len());
}

fn placement(at: [f32; 3], scale: [f32; 3], yaw: f32) -> Transform {
    Transform::from_translation(Vec3::from_array(at))
        .with_scale(Vec3::from_array(scale))
        .with_rotation(Quat::from_rotation_y(yaw))
}

fn residents(mut commands: Commands, mut review: ResMut<Review>, library: Res<UnitLibrary>) {
    let review = &mut *review;
    if review.waiting.is_empty() {
        return;
    }
    let page = &review.pages[review.selected].1;
    review.waiting.retain(|&i| {
        let (asset, at, scale, yaw, clip, motion, dye) = &page[i];
        let Some(state) = library.0.get(&asset[1..]) else {
            return false;
        };
        let KindState::Ready(kind) = state else {
            return matches!(state, KindState::Loading { .. });
        };
        let transform = placement(*at, *scale, *yaw);
        let e = vat::spawn_actor(
            &mut commands,
            kind,
            transform,
            *dye,
            clip,
            -((i % 23) as f32) * 0.13,
            i as u32,
        );
        let mut root = commands.entity(e);
        root.insert(Exhibit);
        Motion::attach(&mut root, transform, motion, asset);
        false
    });
    if review.waiting.is_empty() {
        info!(target:"empire_client::render::battlefield","FORD_RESIDENTS ready");
    }
}

fn animate(time: Res<Time>, mut movers: Query<(&Motion, &mut Transform)>) {
    let now = time.elapsed_secs();
    for (m, mut at) in &mut movers {
        let [length, speed, offset] = m.parameters;
        if length < 0. {
            // Keep a grounded mesh rotating around its axle, not its base.
            let spin = Quat::from_rotation_z(now * speed);
            at.rotation = m.start.rotation * spin;
            let pivot = Vec3::Y * offset;
            at.translation = m.start.translation + m.start.rotation * (pivot - spin * pivot);
        } else {
            let t = (now * speed / length + offset).rem_euclid(2.);
            // Brake at each end of the path while turning through the arc.
            let brake = if m.boat { 2.1 } else { 0.34 };
            let span = (brake * speed / length).min(0.18);
            let u = ((1. - (t - 1.).abs() - span) / (1. - 2. * span)).clamp(0., 1.);
            let mut heading = m.start.rotation;
            if m.route.is_empty() {
                at.translation = m.start.translation + heading * Vec3::Z * (length * u);
            } else {
                let d = length * u;
                let delta = m.sample(d + 0.31) - m.sample((d - 0.31).max(0.));
                heading = Quat::from_rotation_y(delta.x.atan2(delta.z));
                at.translation = m.sample(d);
            }
            if m.boat {
                at.translation.y += 0.017 * (now * 2.29).sin();
                heading *= Quat::from_rotation_z(0.029 * (now * 1.81).sin());
            }
            let pivot = t.round();
            let f = ((t - pivot) / (2. * span) + 0.5).clamp(0., 1.);
            let turn = pivot - 1. + f * f * (3. - 2. * f);
            at.rotation = heading * Quat::from_rotation_y(turn * std::f32::consts::PI);
        }
    }
}

// The wind, mill splash and boat wakes share one small translucent mesh.
// Only update at film cadence, irrespective of simulation or display speed.
fn drift(
    mut commands: Commands,
    (time, mut next): (Res<Time>, Local<f32>),
    hearths: Query<(&Hearth, &Transform)>,
    movers: Query<(&Motion, &Transform)>,
    mut batch: Local<crate::plumes::Plumes>,
    mut meshes: ResMut<Assets<Mesh>>,
    (mut materials, weather): (ResMut<Assets<StandardMaterial>>, Res<crate::ruin::Turbulence>),
) {
    let now = time.elapsed_secs();
    if now < *next {
        return;
    }
    *next = now + 1. / 30.;
    let right = Vec3::new(0.707, 0., -0.707);
    for (hearth, at) in &hearths {
        let seed = hearth.0;
        let turn = (now * 0.34 + seed).fract();
        for i in 0..13 {
            let h = (turn + i as f32 / 13.).fract();
            let sway = 0.06 * (h * 13. - now * 1.54 + seed).sin();
            let p = at.translation + Vec3::Y * (1.81 * h) + right * (sway - 1.23 * h.powi(2));
            let r = 0.07 + 0.34 * h;
            batch.puff(
                p,
                r,
                r * 1.43,
                [0.61, 0.616, 0.606, 0.197 * (1. - h).powi(2)],
            );
        }
    }
    for (m, at) in &movers {
        let [length, _, pivot] = m.parameters;
        if m.boat {
            for sign in [-1., 1.] {
                for i in 0..11 {
                    let age = (now * 0.6 + i as f32 / 11.).fract();
                    let p = at.translation
                        + at.rotation
                            * Vec3::new(sign * (0.27 + age * 0.46), 0.125, 0.53 - 2.24 * age);
                    batch.puff(p, 0.15, 0.043, [0.62, 0.76, 0.78, 0.64 * (1. - age)]);
                }
            }
        } else if length < 0. && pivot < 1. {
            let base = m.start.translation + Vec3::Y * (pivot - 0.846);
            for i in 0..23 {
                let j = i as f32;
                let h = (now * 1.32 + j / 23.).fract();
                let p = base
                    + right * (0.51 * (j * 7.62).sin() + 0.37 * h)
                    + Vec3::Y * (0.61 * h * (1. - h))
                    + m.start.rotation * Vec3::Z * (0.18 + 0.54 * h);
                batch.puff(p, 0.099, 0.071, [0.68, 0.79, 0.87, 0.82 * (1. - h)]);
            }
        }
    }
    batch.submit(&mut commands, &mut meshes, &mut materials, &weather);
}
