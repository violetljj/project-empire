//! The frame goes up before the infill. Each pair of posts is assembled
//! flat and hinged at its sill; the roof bents turn about the wall plates.
//! Use observed progress, not a clock: a stopped or remembered yard rests,
//! and dismantling a mobile home plays exactly the same work in reverse.
use std::collections::{BTreeMap, btree_map::Entry};
use std::f32::consts::TAU;

use super::*;

#[derive(Clone, Copy, Eq, PartialEq, Ord, PartialOrd)]
enum Part {
    Back,
    Front,
    Plates,
    RearTruss,
    FrontTruss,
    Ridge,
    Lattice,
    Crown,
    Line,
    Sling,
}

use Part::*;

#[derive(Default)]
pub(crate) struct Parts(BTreeMap<Part, Handle<Mesh>>);

#[derive(Default)]
pub(in crate::feedback) struct Joinery {
    previous: Option<Stage>,
    placed: BTreeMap<Part, (Entity, Transform)>,
}

impl Joinery {
    pub(in crate::feedback) fn set(
        &mut self,
        stage: Stage,
        scaffold: Entity,
        commands: &mut Commands,
        meshes: &mut Assets<Mesh>,
        timber: &Handle<StandardMaterial>,
        parts: &mut Parts,
    ) {
        if self.previous.as_ref() == Some(&stage) {
            return;
        }
        for part in [Back, Front, Plates, RearTruss, FrontTruss, Ridge, Lattice, Crown, Line, Sling] {
            match (self.placed.entry(part), stage.pose(part)) {
                (Entry::Vacant(slot), Some(at)) => {
                    // Front and rear members are the same pieces with different hinges.
                    let pattern = match part {
                        Front => Back,
                        FrontTruss => RearTruss,
                        other => other,
                    };
                    let mesh = parts.0.entry(pattern).or_insert_with(|| meshes.add(pattern.mesh()));
                    let entity = commands.spawn((
                        Mesh3d(mesh.clone()), MeshMaterial3d(timber.clone()), at, ChildOf(scaffold),
                    )).id();
                    slot.insert((entity, at));
                }
                (Entry::Occupied(mut slot), Some(at)) => {
                    let (id, previous) = slot.get_mut();
                    if *previous != at {
                        commands.entity(*id).insert(at);
                        *previous = at;
                    }
                }
                (Entry::Occupied(slot), None) => commands.entity(slot.remove().0).despawn(),
                _ => {}
            }
        }
        self.previous = Some(stage);
    }
}

#[derive(PartialEq)]
enum Frame {
    Open,
    Braced,
    Pitched,
    Round,
}

#[derive(PartialEq)]
pub(in crate::feedback) struct Stage {
    lift: Lift,
    progress: f32,
    frame: Frame,
    span: f32,
    wall: f32,
    rise: f32,
}

impl Stage {
    pub(in crate::feedback) fn new(lift: Lift, height: f32, progress: f32, plot: &Plot) -> Self {
        let span = (f32::from(lift.eighths) / 8.).min(1.85);
        let role = plot.role();
        let frame = if lift.layout == Layout::Camp {
            Frame::Round
        } else if lift.layout != Layout::Solid || span < 0.95 || role.ends_with("_wall") || role.ends_with("_gate") {
            Frame::Open
        } else if matches!(role, "house" | "barracks" | "granary" | "stable" | "blacksmith" | "siege_workshop" | "lumber_camp") {
            Frame::Pitched
        } else {
            // Falsework under the first deck, not a thatched gable over a stone keep.
            Frame::Braced
        };
        Self {
            lift, progress, frame, span,
            wall: (0.50 * height).min(1.23 * span),
            rise: (0.30 * height).min(0.70 * span),
        }
    }

    fn pose(&self, part: Part) -> Option<Transform> {
        let p = self.progress;
        if matches!(part, Line | Sling) {
            return self.lift.crane().then(|| self.load(part));
        }
        let scale = |y| Vec3::new(self.span, y, self.span);
        let sill = 0.073;
        let eave = self.wall + sill;
        if self.frame == Frame::Round {
            return match part {
                Lattice if (0.12..0.53).contains(&p) => Some(Transform::from_xyz(0., sill, 0.).with_scale(scale(self.wall))),
                Crown if (0.355..0.77).contains(&p) => Some(Transform::from_xyz(0., eave, 0.).with_scale(scale(self.rise))),
                _ => None,
            };
        }
        if self.frame == Frame::Open {
            return None;
        }
        // Fold both ends *inward*; the front bent has less free space after the back is up.
        let hinge = |side: f32, start: f32, base: f32, tall: f32| {
            let t = ((p - start) / 0.089).clamp(0., 1.);
            let remaining = 1. - t * t * (3. - 2. * t);
            let room = self.span * if side > 0. { 0.92 } else { 1.25 };
            let angle = (room / tall).min(0.987).asin() * remaining;
            Transform::from_xyz(0., base, side * 0.53 * self.span)
                .with_scale(scale(tall))
                .with_rotation(Quat::from_rotation_x(-side * angle))
        };
        match part {
            Back if (0.062..0.53).contains(&p) => Some(hinge(-1., 0.062, sill, self.wall)),
            Front if (0.16..0.53).contains(&p) => Some(hinge(1., 0.16, sill, self.wall)),
            Plates if (0.25..0.54).contains(&p) => Some(Transform::from_xyz(0., eave, 0.).with_scale(scale(self.wall))),
            _ if self.frame != Frame::Pitched => None,
            RearTruss if (0.328..0.81).contains(&p) => Some(hinge(-1., 0.328, eave, self.rise)),
            FrontTruss if (0.425..0.81).contains(&p) => Some(hinge(1., 0.425, eave, self.rise)),
            Ridge if (0.515..0.80).contains(&p) => Some(Transform::from_xyz(0., eave, 0.).with_scale(scale(self.rise))),
            _ => None,
        }
    }

    fn load(&self, part: Part) -> Transform {
        let r = f32::from(self.lift.eighths) / 8. - 0.055;
        let deck = RISE * f32::from(self.lift.levels);
        let eye = Vec3::new(r, deck + 0.87 + 0.084, r) + JIB + JIB.normalize() * 0.077;
        let phase = self.progress * TAU * 4.;
        // The projecting load never passes through a builder standing by the corner.
        let paid_out = 0.42 + (eye.y - 2.20).min(1.12) * (0.5 + 0.5 * phase.cos());
        let knot = eye - Vec3::Y * paid_out;
        let pose = Transform::from_translation(knot);
        if part == Line {
            pose.with_scale(Vec3::new(1., paid_out, 1.))
        } else {
            pose.with_rotation(Quat::from_rotation_y(0.36 * phase.sin()))
        }
    }
}

impl Yard {
    // A rolled felt cover and the spare poles arrive by cart. No masonry
    // derrick or rigid square scaffold around a folding lattice.
    pub(super) fn camp(&mut self, radius: f32, finishing: bool) {
        for side in [-1., 1.] {
            let at = Vec3::new(side * (radius - 0.08), 0., -0.48 * radius);
            self.beam(at, at + Vec3::Y * 0.26, 0.065, OAK);
            self.block(at + Vec3::Y * 0.16, 0.092, 0.055, 0.092, ROPE);
        }
        if !finishing {
            let roll = Vec3::new(-radius * 0.49, 0.098, radius - 0.11);
            let length = Vec3::X * (0.39 * radius);
            self.beam(roll - length, roll + length, 0.181, Vec3::new(0.59, 0.46, 0.32));
            for side in [-1., 1.] {
                let tie = roll + length * side * 0.64;
                self.beam(tie - Vec3::X * 0.018, tie + Vec3::X * 0.018, 0.195, OAK);
                let post = Vec3::new(radius - 0.07, 0.048, -0.07) + Vec3::X * side * 0.037;
                let end = Vec3::Z * (radius * 0.78);
                self.beam(post - end, post + end, 0.071, BOARD);
            }
        }
    }
}

impl Part {
    fn mesh(self) -> Mesh {
        let mut y = Yard::default();
        // A deeper oak than the temporary staging, with contrasting end grain and pegs.
        let old = OAK * 0.69;
        match self {
            Back | Front => {
                for side in [-1., 1.] {
                    let post = Vec3::X * (0.52 * side);
                    y.beam(post, post + Vec3::Y * 1.055, 0.096, old);
                    y.beam(post + Vec3::Y * 0.60, Vec3::new(0.205 * side, 0.975, 0.), 0.064, OAK);
                    y.block(post + Vec3::Y * 0.60, 0.117, 0.045, 0.117, BOARD * 0.77);
                    y.block(post + Vec3::Y * 0.963, 0.031, 0.031, 0.158, BOARD);
                }
                y.block(Vec3::Y * 0.959, 1.25, 0.089, 0.122, OAK * 1.22);
            }
            Plates => {
                for side in [-1., 1.] {
                    let x = side * 0.52;
                    y.beam(Vec3::new(x, 0.026, -0.64), Vec3::new(x, 0.026, 0.64), 0.08, BOARD * 0.62);
                    for z in [-0.53, 0.53] {
                        y.beam(Vec3::new(x, -0.35, z), Vec3::new(x, 0., z * 0.5), 0.066, old);
                    }
                }
            }
            FrontTruss | RearTruss => {
                let peak = Vec3::Y;
                for side in [-1., 1.] {
                    y.beam(Vec3::X * (side * 0.61), peak, 0.082, OAK);
                    y.beam(Vec3::Y * 0.11, Vec3::new(side * 0.32, 0.47, 0.), 0.049, BOARD * 0.72);
                }
                y.block(Vec3::Y * 0.07, 1.25, 0.089, 0.101, old);
                y.beam(Vec3::Y * 0.07, peak, 0.06, OAK);
                y.block(Vec3::Y * 0.938, 0.11, 0.081, 0.113, ROPE);
            }
            Ridge => {
                y.beam(Vec3::new(0., 1., -0.62), Vec3::new(0., 1., 0.62), 0.083, BOARD * 0.68);
                for side in [-1., 1.] {
                    let x = side * 0.335;
                    y.beam(Vec3::new(x, 0.45, -0.61), Vec3::new(x, 0.45, 0.61), 0.057, OAK);
                    y.beam(Vec3::X * (side * 0.61), Vec3::Y, 0.061, OAK);
                }
            }
            Lattice | Crown => {
                let arc = |i: i32| {
                    let (s, c) = (TAU * i as f32 / 12.).sin_cos();
                    Vec3::new(s, 0., c)
                };
                for i in 0..12 {
                    let a = arc(i) * 0.68;
                    let b = arc(i + 1) * 0.68;
                    if self == Lattice {
                        y.beam(a, b + Vec3::Y, 0.038, OAK);
                        y.beam(b, a + Vec3::Y, 0.038, OAK);
                        y.beam(a + Vec3::Y, b + Vec3::Y, 0.068, BOARD * 0.74);
                    } else {
                        let pin = Vec3::Y + arc(i) * 0.145;
                        y.beam(a, pin, 0.053, OAK);
                        y.beam(pin, Vec3::Y + arc(i + 1) * 0.145, 0.072, BOARD);
                    }
                }
            }
            Line => y.beam(Vec3::ZERO, Vec3::Y, 0.023, ROPE),
            Sling => {
                y.block(-Vec3::Y * 0.258, 0.34, 0.13, 0.20, STONE);
                for dx in [-0.109, 0.109] {
                    let under = Vec3::new(dx, -0.33, 0.);
                    for dz in [-0.106, 0.106] {
                        let toe = under + Vec3::Z * dz;
                        let shoulder = toe + Vec3::Y * 0.14;
                        y.beam(Vec3::ZERO, shoulder, 0.019, ROPE);
                        y.beam(shoulder, toe, 0.019, ROPE);
                    }
                    y.beam(under - Vec3::Z * 0.11, under + Vec3::Z * 0.11, 0.018, ROPE);
                }
            }
        }
        y.finish()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::VertexAttributeValues;

    #[test]
    fn bents_turn_on_the_sill_and_lifts_are_struck_from_the_top() {
        let plot = Plot::new("house", 0, 1, 1.);
        let at = |p| Stage::new(Lift::at(1., 2.4, p, &plot), 2.4, p, &plot);
        let first = at(0.07).pose(Back).unwrap();
        let raised = at(0.21).pose(Back).unwrap();
        assert_eq!(first.translation, raised.translation);
        assert_eq!(first.scale, raised.scale);
        assert!(first.transform_point(Vec3::Y).y < raised.transform_point(Vec3::Y).y);
        assert!(at(0.21).pose(Front).unwrap().rotation != raised.rotation);
        assert!(at(0.38).pose(RearTruss).is_some() && at(0.38).pose(FrontTruss).is_none());
        assert!(at(0.59).pose(Ridge).is_some() && at(0.59).pose(Back).is_none());
        assert!(at(0.85).pose(Sling).is_some() && at(0.88).pose(Sling).is_none());
        assert_eq!([0.88, 0.93, 0.98].map(|p| at(p).lift.levels), [2, 1, 0]);
    }

    #[test]
    fn no_moving_piece_crosses_the_builders_standing_strip() {
        let plot = Plot::new("house", 0, 1, 1.);
        for part in [Back, Front, Plates, RearTruss, FrontTruss, Ridge, Lattice, Crown, Line, Sling] {
            let mesh = part.mesh();
            let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
                panic!("missing joinery positions");
            };
            let style = matches!(part, Lattice | Crown).then_some("steppe_nomad");
            for height in [1.5, 2.4, 3.8] {
                for step in 0..=100 {
                    let p = step as f32 / 100.;
                    let lift = Lift::at(1., height, p, &plot).for_home(style);
                    let Some(pose) = Stage::new(lift, height, p, &plot).pose(part) else { continue };
                    for &point in points {
                        let v = pose.transform_point(Vec3::from(point));
                        assert!(v.is_finite() && (v.y > 1.4 || v.x.abs().max(v.z.abs()) < 1.));
                    }
                }
            }
        }
    }

    #[test]
    fn no_western_gable_or_projecting_hoist_on_ger_field_or_arcade() {
        let mut market = Plot::new("market", 0, 1, 2.);
        market.passage = true;
        let ger = Plot::new("house", 0, 2, 1.);
        let field = Plot::new("farm", 0, 3, 1.5);
        for (site, style) in [(&market, None), (&field, None), (&ger, Some("steppe_nomad"))] {
            let lift = Lift::at(site.half.max_element(), 3.5, 0.56, site).for_home(style);
            let stage = Stage::new(lift, 3.5, 0.56, site);
            assert!(stage.pose(Ridge).is_none() && stage.pose(Sling).is_none());
            assert_eq!(stage.pose(Crown).is_some(), style.is_some());
        }
    }
}
