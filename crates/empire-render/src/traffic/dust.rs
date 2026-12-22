//! Short-lived dust at the actual wheel contacts. Stored on the cart so no
//! particle survives losing sight of the vehicle or replacing the battlefield.
use super::{ActorMark, Cart};
use crate::plumes::Plumes;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::collections::VecDeque;

const LIFE: f32 = 0.94;
const GAP: f32 = 0.23;

struct Puff {
    pos: Vec3,
    birth: f32,
    bias: f32,
}
#[derive(Default)]
pub(super) struct Trail {
    points: VecDeque<Puff>,
    distance: f32,
    opposite: bool,
}
impl Trail {
    pub(super) fn advance(&mut self, at: Vec3, delta: Vec3, step: f32, now: f32) {
        let dir = delta.with_y(0.) / step;
        self.distance += step;
        // Allow the rounding error of a single stride split over several frames.
        while self.distance + 1e-6 >= GAP {
            self.distance = (self.distance - GAP).max(0.);
            let bias = if self.opposite { -1. } else { 1. };
            self.opposite = !self.opposite;
            let pos = at - dir * (self.distance + 0.17) + dir.cross(Vec3::Y) * (bias * 0.30);
            self.points.push_back(Puff { pos, birth: now, bias });
        }
    }
}

pub(crate) fn road_dust(
    mut commands: Commands,
    (time, playback, reduced): (Res<Time>, Res<crate::vat::Playback>, Res<crate::ReducedEffects>),
    (field, reports): (Option<Res<BattlefieldMap>>, Res<crate::regiments::BattleReports>),
    mut carts: Query<&mut Cart, With<ActorMark>>,
    mut clouds: Local<Plumes>,
    mut meshes: ResMut<Assets<Mesh>>,
    (mut materials, weather): (ResMut<Assets<StandardMaterial>>, Res<crate::ruin::Turbulence>),
) {
    let now = playback.elapsed(time.elapsed()).as_secs_f32();
    let sight = reports.sample.as_ref().and_then(|s| s.current.player_view.as_deref());
    let visible = |at: Vec3| sight.is_some_and(|v| v.is_visible(at.x.floor() as i32, at.z.floor() as i32));
    for mut cart in &mut carts {
        let trail = &mut cart.trail.points;
        while trail.front().is_some_and(|p| now - p.birth >= LIFE) {
            trail.pop_front();
        }
        if reduced.0 || reports.reloaded {
            trail.clear();
            continue;
        }
        trail.retain(|p| visible(p.pos));
        for puff in trail.iter() {
            if field
                .as_ref()
                .is_some_and(|f| crate::battlefield::water_surface(&f.document, puff.pos.x, puff.pos.z).is_some())
            {
                continue;
            }
            let age = (now - puff.birth) / LIFE;
            let radius = 0.082 + age * 0.158;
            let drift = Vec3::new(0.087, 0.125 + puff.bias * 0.029, 0.058);
            let at = puff.pos + Vec3::Y * 0.057 + drift * age;
            if visible(at) {
                clouds.puff(at, radius, radius * 0.67, [0.49, 0.338, 0.203, 0.44 * (1. - age).powi(2)]);
            }
        }
    }
    clouds.submit(&mut commands, &mut meshes, &mut materials, &weather);
}

#[test]
fn alternating_contacts_follow_distance_not_frame_count() {
    let mut trail = Trail::default();
    trail.advance(Vec3::Z * 0.69, Vec3::Z * 0.69, 0.69, 0.);
    assert_eq!(trail.points.len(), 3);
    for (i, point) in trail.points.iter().enumerate() {
        assert!((point.pos.z - ((i + 1) as f32 * GAP - 0.17)).abs() < 0.0001);
        assert_eq!(point.pos.x.is_sign_negative(), i % 2 == 0);
    }
}
