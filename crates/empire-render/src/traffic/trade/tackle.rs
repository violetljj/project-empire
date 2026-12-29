//! A folding cargo bridle and the exposed part of the market's running
//! jib. The existing movable freight island is the load: the block follows
//! its real centre, even on a turn or while the porter is still braking.
use super::{
    apron::{ANCHOR, DOWN, Dock, ease},
    counter::Token,
};
use crate::architecture::Kit;
use bevy::prelude::*;

pub(super) struct Lift {
    foot: Vec3,
    block: Vec3,
    end: Vec3,
    yoke: Transform,
    grip: f32,
}

impl Lift {
    pub(super) fn pose(d: &Dock, now: f32) -> Option<Self> {
        let receipt = d.transfer;
        // The pin is inside the upper gallery, not attached to the cart
        // or the porter's head. The spar pays out through the collar.
        let foot = d.base + d.truck.rotation * Vec3::new(-0.47 * d.turn, 1.74, 1.075);
        let stock = d.pallet.map_or(d.wagon, |p| d.wagon.mul_transform(p));
        let pallet = stock.transform_point(ANCHOR);
        let radius = (pallet - foot).with_y(0.);
        let t = receipt.unwrap_or_default();
        let out = ease((now - d.start) / 0.37) * (1. - ease((t - DOWN - 0.098) / 0.48));
        if out < 0.008 || radius.length_squared() < 0.01 {
            return None;
        }
        let release = ease((t - DOWN) / 0.17);
        let reach = if receipt.is_some() {
            1.
        } else {
            1. - ease((radius.length() - 2.18) / 0.63)
        };
        let grip = (1. - release) * reach * ease((now - d.start - 0.16) / 0.235);
        let block =
            foot + radius.clamp_length_max(if receipt.is_some() { 3.95 } else { 2.49 }) * out;
        // Deploy the spar before taking the weight. In the hoist the
        // trolley runs back on a fixed rail; only when the slings come
        // off does the timber run back through the gallery.
        let extension = ((block - foot).length() + 0.126 * out).max(2.64 * out);
        let end = foot + radius.normalize() * extension;
        let seat = pallet.y + stock.scale.y * 0.478;
        let hang = (block.y - 0.236).lerp(seat, grip);
        let yoke = Transform::from_translation(block.with_y(hang))
            .with_rotation(stock.rotation)
            .with_scale(stock.scale);
        Some(Self {
            foot,
            block,
            end,
            yoke,
            grip,
        })
    }

    pub(super) fn visible(&self, see: impl Fn(IVec2) -> bool) -> bool {
        // A visible delivery alone cannot authorize a boom over black fog.
        let lo = (self.foot.xz().min(self.end.xz()) - Vec2::splat(0.48))
            .floor()
            .as_ivec2();
        let hi = (self.foot.xz().max(self.end.xz()) + Vec2::splat(0.48))
            .floor()
            .as_ivec2();
        (lo.x..=hi.x).all(|x| (lo.y..=hi.y).all(|y| see(IVec2::new(x, y))))
    }

    fn parts(&self) -> [Transform; 6] {
        let arm = self.end - self.foot;
        let turn = Quat::from_rotation_y(arm.x.atan2(arm.z));
        let tip = Transform::from_translation(self.block).with_rotation(turn);
        let fall = (self.block.y - self.yoke.translation.y - 0.145).max(0.01);
        let mut stirrups = self.yoke;
        stirrups.scale.y *= 0.036 + 0.964 * self.grip;
        [
            Transform::from_translation(self.foot)
                .with_rotation(turn)
                .with_scale(Vec3::new(1., 1., arm.length())),
            tip,
            tip.with_scale(Vec3::new(1., fall, 1.))
                .with_translation(self.block - Vec3::Y * 0.065),
            self.yoke,
            stirrups,
            Transform::from_translation(self.foot).with_rotation(turn),
        ]
    }
}

#[derive(Default)]
pub(super) struct Gear {
    pieces: [Option<Handle<Mesh>>; 6],
    pool: Vec<Entity>,
    used: usize,
}

impl Gear {
    pub(super) fn show(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        finish: &Handle<StandardMaterial>,
        lift: Lift,
    ) {
        for (i, at) in lift.parts().into_iter().enumerate() {
            if let Some(&entity) = self.pool.get(self.used) {
                commands.entity(entity).insert(at);
            } else {
                let mesh = self.pieces[i].get_or_insert_with(|| assets.add(piece(i)));
                self.pool.push(
                    commands
                        .spawn((
                            Token,
                            Mesh3d(mesh.clone()),
                            MeshMaterial3d(finish.clone()),
                            at,
                        ))
                        .id(),
                );
            }
            self.used += 1;
        }
    }

    pub(super) fn prune(&mut self, commands: &mut Commands) {
        for id in self.pool.drain(self.used..) {
            commands.entity(id).try_despawn();
        }
        self.used = 0;
    }
}

const OAK: [f32; 3] = [0.29, 0.113, 0.031];
const IRON: [f32; 3] = [0.061, 0.051, 0.043];
const COPPER: [f32; 3] = [0.71, 0.34, 0.064];
const HEMP: [f32; 3] = [0.49, 0.281, 0.111];

fn piece(i: usize) -> Mesh {
    let mut k = Kit::default();
    match i {
        0 => {
            // A hemp stay carries the nose and a dark tread runs
            // under the beam. The pulley carriage has its own wheels.
            k.boxed([0., 0., 0.5], [0.058, 0.082, 1.], OAK);
            k.boxed([0., -0.039, 0.5], [0.064, 0.009, 1.], IRON);
            k.boxed([0., 0., 0.984], [0.071, 0.096, 0.031], IRON);
            k.boxed([0., 0.018, 0.968], [0.047, 0.115, 0.014], COPPER);
            k.dowel(
                Vec3::new(0., 0.423, 0.006),
                Vec3::new(0., 0.057, 0.968),
                0.009,
                0.008,
                Vec3::from(HEMP),
            );
            k.boxed([0., 0.042, 0.5], [0.047, 0.006, 1.], [0.44, 0.23, 0.076]);
            for s in [-1., 1.] {
                k.boxed(
                    [s * 0.029, 0.009, 0.5],
                    [0.004, 0.009, 1.],
                    [0.19, 0.069, 0.021],
                );
            }
        }
        1 => {
            for z in [-0.147, -0.082] {
                k.boxed([0., 0., z], [0.068, 0.091, 0.016], IRON);
            }
            for s in [-1., 1.] {
                k.boxed([s * 0.036, -0.017, -0.016], [0.013, 0.126, 0.124], OAK);
            }
            for z in [-0.134, -0.039] {
                let axle = Vec3::new(0., 0.034, z);
                k.dowel(
                    axle - Vec3::X * 0.044,
                    axle + Vec3::X * 0.044,
                    0.024,
                    0.024,
                    Vec3::from(IRON),
                );
                k.dowel(
                    axle - Vec3::X * 0.048,
                    axle + Vec3::X * 0.048,
                    0.012,
                    0.012,
                    Vec3::from(COPPER),
                );
            }
            k.dowel(
                -Vec3::X * 0.034,
                Vec3::X * 0.034,
                0.063,
                0.063,
                Vec3::from(HEMP),
            );
            k.dowel(
                -Vec3::X * 0.049,
                Vec3::X * 0.049,
                0.041,
                0.041,
                Vec3::from(IRON),
            );
            k.dowel(
                -Vec3::X * 0.055,
                Vec3::X * 0.055,
                0.018,
                0.018,
                Vec3::from(COPPER),
            );
        }
        2 => {
            for z in [-0.021, 0.021] {
                k.dowel(
                    Vec3::Z * z,
                    Vec3::Z * z - Vec3::Y,
                    0.009,
                    0.008,
                    Vec3::from(HEMP),
                );
            }
        }
        3 => {
            k.boxed([0., 0., 0.], [0.034, 0.037, 0.64], OAK);
            k.boxed([0., 0.047, 0.], [0.046, 0.091, 0.056], IRON);
            k.dowel(
                Vec3::new(-0.038, 0.062, 0.),
                Vec3::new(0.038, 0.062, 0.),
                0.021,
                0.021,
                Vec3::from(COPPER),
            );
            for s in [-1., 1.] {
                let z = s * 0.286;
                k.boxed([0., -0.02, z], [0.592, 0.028, 0.034], OAK);
                k.boxed([0., -0.006, z], [0.045, 0.066, 0.039], IRON);
                k.dowel(
                    Vec3::new(0., 0.084, 0.),
                    Vec3::new(0., 0., z),
                    0.009,
                    0.008,
                    Vec3::from(HEMP),
                );
                for x in [-0.276, 0.276] {
                    k.boxed([x, -0.02, z], [0.021, 0.034, 0.041], COPPER);
                }
            }
        }
        5 => {
            k.drum([0., -0.264, 0.], 0.057, 0.043, 0.743, 9, OAK);
            for y in [-0.22, -0.05, 0.051, 0.406] {
                k.drum([0., y, 0.], 0.065, 0.065, 0.029, 9, IRON);
                k.drum([0., y + 0.021, 0.], 0.068, 0.068, 0.008, 9, COPPER);
            }
            k.beam([0., -0.202, 0.], [0., -0.036, 0.187], 0.032, 0.035, OAK);
        }
        _ => {
            for x in [-0.277, 0.277] {
                for z in [-0.286, 0.286] {
                    let end = Vec3::new(x, -0.46, z);
                    k.dowel(Vec3::new(x, 0., z), end, 0.008, 0.011, Vec3::from(HEMP));
                    k.boxed([x, -0.457, z], [0.019, 0.038, 0.031], IRON);
                }
            }
        }
    }
    k.finish()
}

#[test]
fn the_falls_are_below_the_block_and_over_the_lot_until_the_porter_takes_it() {
    let mut dock = Dock {
        home: 1,
        truck: Transform::from_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2)),
        base: Vec3::new(11.5, 0.75, 20.59),
        wagon: Transform::from_xyz(14.32, 0.75, 19.65),
        pallet: None,
        transfer: None,
        start: 32.,
        turn: -1.,
        style: 0,
        key: 0,
    };
    assert!(Lift::pose(&dock, 32.).is_none());
    for i in 0..=24 {
        let f = i as f32 / 24.;
        dock.transfer = Some(DOWN * f);
        dock.wagon.rotation = Quat::from_rotation_y(-1.7 - 2.2 * f);
        let lot = Transform::from_xyz(
            -0.33 * f,
            0.239 * (f * std::f32::consts::PI).sin(),
            0.11 * f,
        )
        .with_rotation(Quat::from_rotation_y(0.82 * f));
        dock.pallet = Some(lot);
        let centre = dock.wagon.mul_transform(lot).transform_point(ANCHOR);
        let gear = Lift::pose(&dock, 32.4 + DOWN * f).unwrap();
        let [beam, tip, cord, yoke, straps, hinge] = gear.parts();
        assert!(gear.visible(|_| true) && !gear.visible(|_| false));
        assert!(beam.transform_point(Vec3::Z).distance(gear.end) < 1e-5);
        assert!(beam.translation.distance(hinge.translation) < 1e-5);
        assert!((beam.scale.z - 2.64).abs() < 0.001);
        assert!(tip.translation.distance(hinge.translation) < beam.scale.z);
        assert!(
            cord.transform_point(-Vec3::Y)
                .distance(yoke.translation + Vec3::Y * 0.08)
                < 1e-5
        );
        assert!(yoke.translation.distance(centre + Vec3::Y * 0.478) < 1e-5);
        assert!((straps.scale.y - 1.).abs() < 1e-4);
    }
    dock.transfer = Some(DOWN + 0.65);
    assert!(Lift::pose(&dock, 33.5).is_none());
}
