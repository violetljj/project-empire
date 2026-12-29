//! Claim standards and rally pennons have no actor, collision or picking ID.
//! Both producers submit only this frame's visible posts. A lost report or a
//! deselection takes the post, the cloth and their shadows away together.
mod embroidery;
pub(crate) use embroidery::loom;
mod heraldry;
mod tailor;

use crate::fog::FogImage;
use crate::fog_material::{FogExtension, FogParams, FoggedMaterial};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::collections::HashMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub(crate) enum Silk {
    Open,
    Castle(usize),
    Raising {
        entrant: usize,
        control: Option<usize>,
    },
    BrokenWatch(usize),
    /// The controller holds the tower; a split fly retains the title's livery.
    Occupied {
        control: usize,
        title: usize,
        breach: bool,
    },
    CrossedSwords,
    Rally,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Cut {
    Fork,
    War,
    Streamers,
    Pennon,
}

impl Silk {
    fn cut(self) -> Cut {
        match self {
            Self::CrossedSwords => Cut::War,
            Self::Raising { .. } => Cut::Streamers,
            Self::Rally => Cut::Pennon,
            _ => Cut::Fork,
        }
    }
}

#[derive(Component, PartialEq, Clone, Copy)]
struct Post {
    foot: Vec3,
    silk: Silk,
    scale: f32,
}

#[derive(Resource, Default)]
pub(crate) struct Requests(Vec<Post>);

impl Requests {
    pub(crate) fn plant(&mut self, field: &BattlefieldMap, point: Vec2, silk: Silk, scale: f32) {
        let foot = super::on_ground(field, point.x, point.y) - Vec3::Y * super::LIFT;
        self.submit(Post { foot, silk, scale });
    }

    // A building can rally onto the capture tile. Don't grow two poles
    // through one another. Its white socket and brief leader still point
    // to the exact rally location, whichever producer ran first.
    fn submit(&mut self, next: Post) {
        let overlaps = |p: &Post| p.foot.distance_squared(next.foot) < 0.23 * 0.23;
        if next.silk == Silk::Rally {
            if self.0.iter().any(overlaps) {
                return;
            }
        } else {
            self.0.retain(|p| p.silk != Silk::Rally || !overlaps(p));
        }
        self.0.push(next);
    }
}

#[derive(SystemSet, Debug, Clone, PartialEq, Eq, Hash)]
pub(crate) struct Hoist;

pub(super) fn install(app: &mut App) {
    app.init_resource::<Requests>().add_systems(Update, fly.in_set(Hoist).after(super::draw_marks));
}

#[test]
fn a_rally_on_the_claim_plants_one_standard_in_either_order() {
    let flag = Post { foot: Vec3::ZERO, silk: Silk::CrossedSwords, scale: 1. };
    let rally = Post { foot: Vec3::X * 0.1, silk: Silk::Rally, scale: 0.69 };
    for pair in [[rally, flag], [flag, rally]] {
        let mut requests = Requests::default();
        for post in pair {
            requests.submit(post);
        }
        assert_eq!(requests.0.len(), 1);
        assert_eq!(requests.0[0].silk, Silk::CrossedSwords);
    }
}

#[derive(Component, Clone, Copy, PartialEq)]
enum Mount {
    Ground,
    Deck,
    Cup,
    Crown(Vec3),
}

#[derive(Default)]
struct Locker {
    staff: [Option<Handle<Mesh>>; 2],
    votive: Option<Handle<Mesh>>,
    zenith: Option<Handle<Mesh>>,
    deck: Option<Handle<Mesh>>,
    metal: Option<Handle<FoggedMaterial>>,
    cloth: HashMap<Cut, Handle<Mesh>>,
    dyes: HashMap<Silk, Handle<FoggedMaterial>>,
    frame: Option<u64>,
}

fn fly(
    mut commands: Commands,
    (field, fog): (Option<Res<BattlefieldMap>>, Option<Res<FogImage>>),
    (assets, mut meshes): (Res<AssetServer>, ResMut<Assets<Mesh>>),
    existing: Query<(Entity, &Post, &Mount)>,
    sanctuaries: Query<(&crate::meridian::Sanctuary, Option<&crate::meridian::Finished>)>,
    (mut requests, mut locker): (ResMut<Requests>, Local<Locker>),
    (time, playback, reduced): (Res<Time>, Res<crate::vat::Playback>, Res<crate::ReducedEffects>),
) {
    let reset = field.as_ref().is_none_or(|m| m.is_changed()) || fog.as_ref().is_none_or(|f| f.is_changed());
    if reset {
        *locker = Locker::default();
    }
    let pending = &mut requests.0;
    let mut active = [false; 4];
    for post in pending.iter() {
        active[post.silk.cut() as usize] = true;
    }
    // The flag report and the shrine scene can arrive independently.
    // A surveyed capture point can be at the cup OR just behind
    // the arc. Accept only a known altar on that point or a yoke
    // directly over the same tile. The Post itself never moves.
    let seat = |p: &Post| {
        if p.silk == Silk::Rally {
            return Mount::Ground;
        }
        for (site, fitted) in &sanctuaries {
            let delta = site.at - p.foot;
            if delta.length_squared() < 0.0025 {
                return fitted.and_then(|f| f.crown).map_or(Mount::Cup, Mount::Crown);
            }
            if delta.length_squared() < 2.21
                && let Some(crown) = fitted.and_then(|f| f.crown)
            {
                let socket = crown + Quat::from_rotation_y(-std::f32::consts::FRAC_PI_4) * delta;
                if socket.xz().length_squared() < 0.45 * 0.45 {
                    return Mount::Crown(socket);
                }
            }
        }
        Mount::Ground
    };
    for (entity, post, mounted) in &existing {
        if !reset
            // A deck is fixed for the lifetime of this map. Never refit
            // the bridge or query shelter geometry on every flying frame.
            && (*mounted == Mount::Deck || *mounted == seat(post))
            && let Some(i) = pending.iter().position(|p| p == post)
        {
            pending.swap_remove(i);
        } else {
            commands.entity(entity).despawn();
        }
    }
    let (Some(field), Some(fog)) = (field, fog) else {
        pending.clear();
        return;
    };
    let wrap = |base, kind| FoggedMaterial {
        base,
        extension: FogExtension {
            params: FogParams {
                map: Vec4::new(field.document.width as f32, field.document.height as f32, kind, 0.),
                cut: Vec4::ZERO,
            },
            fog: fog.0.clone(),
        },
    };
    // The same world clock as the carrier. A tactical pause must freeze
    // the mast's shadow and the embroidery along with the soldiers.
    let stamp = if reduced.0 { 0.0 } else { playback.elapsed(time.elapsed()).as_secs_f64() };
    let now = stamp as f32;
    for post in pending.drain(..) {
        let rally = post.silk == Silk::Rally;
        let mut mounted = seat(&post);
        if !rally
            && mounted == Mount::Ground
            && crate::battlefield::deck_height(&field.document, post.foot.x, post.foot.z).is_some()
        {
            mounted = Mount::Deck;
        }
        let staff = match mounted {
            Mount::Ground => locker.staff[usize::from(rally)].get_or_insert_with(|| assets.add(tailor::staff(rally))),
            Mount::Deck => locker.deck.get_or_insert_with(|| assets.add(tailor::deck())),
            Mount::Cup => locker.votive.get_or_insert_with(|| assets.add(tailor::votive())),
            Mount::Crown(_) => locker.zenith.get_or_insert_with(|| assets.add(tailor::zenith())),
        }
        .clone();
        let metal = locker
            .metal
            .get_or_insert_with(|| {
                let finish = StandardMaterial { perceptual_roughness: 0.71, ..default() };
                assets.add(wrap(finish, crate::fog_material::SILK))
            })
            .clone();
        let cut = post.silk.cut();
        let cloth = locker.cloth.entry(cut).or_insert_with(|| meshes.add(tailor::cloth(cut, now))).clone();
        let dye = locker.dyes.entry(post.silk).or_insert_with(|| {
            assets.add(wrap(
                StandardMaterial {
                    base_color_texture: Some(assets.add(embroidery::weave(post.silk))),
                    perceptual_roughness: 0.92,
                    reflectance: 0.21,
                    double_sided: true,
                    cull_mode: None,
                    ..default()
                },
                crate::fog_material::SILK,
            ))
        });
        // Change the silk on handoff, not the height of its fastening.
        let (scale, mut fastening) = tailor::fastening(rally, post.scale);
        let mut pose = Transform::from_translation(post.foot)
            .with_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_4))
            .with_scale(Vec3::splat(scale));
        if let Mount::Crown(socket) = mounted {
            pose.translation += pose.rotation * socket;
            tailor::raise_to_dial(&mut fastening);
        }
        let root = commands.spawn((post, mounted, pose, Mesh3d(staff), MeshMaterial3d(metal))).id();
        commands.spawn((ChildOf(root), fastening, Mesh3d(cloth), MeshMaterial3d(dye.clone())));
    }

    // At most four small grids, independent of seat, progress or post count.
    // The ordinary depth, lighting and sun passes all see the same moving hem.
    let frame = (stamp * 60.) as u64;
    if locker.frame != Some(frame) {
        locker.frame = Some(frame);
        for (&cut, mesh) in &locker.cloth {
            if active[cut as usize]
                && let Some(mut mesh) = meshes.get_mut(mesh)
            {
                tailor::billow(&mut mesh, cut, now);
            }
        }
    }
}
