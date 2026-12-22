//! Orders and access are deliberately different marks. Dashes link the
//! player's actual waypoints, never navigation nodes. Amber elbow stitches
//! call out a constriction without invalidating a legal foundation.
use super::{
    MarkGizmos, Marks, PlacementGizmos,
    contact::{Rally, Rim},
    on_ground, orders,
};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation};
use empire_host::{
    input::routes::{Access, KnownGround, PlotAccess, UnitRoute, plot_access},
    runner::WorldView,
};
use std::sync::{Arc, Weak};

const PIN: Color = Color::linear_rgb(1.79, 1.52, 0.85);
const PINCH: Color = Color::linear_rgb(2.09, 0.93, 0.20);
const FADE: f32 = 0.52;

/// The nominal rally destination can be a resource or another actor.
/// Never reject a *target* for occupying its own tile. A blocked mouth
/// on the direct side is a local warning, not a pathfinding verdict.
#[derive(Default)]
pub(super) struct Exits {
    frame: Weak<WorldView>,
    destinations: Vec<Rally>,
    barred: Vec<Vec2>,
    mouths: Vec<(Vec2, Vec2)>,
}

fn mouth(rally: Rally) -> Option<(Vec2, Vec2)> {
    let delta = rally.flag - rally.from;
    let scale = (delta.abs() / rally.half).max_element();
    if !scale.is_finite() || scale <= 1. {
        return None;
    }
    let bank = delta / scale;
    let side = if (bank.x.abs() - rally.half.x).abs() < 0.001 {
        Vec2::X * delta.x.signum()
    } else {
        Vec2::Y * delta.y.signum()
    };
    let along = side.perp();
    let half = (along.dot(rally.half).abs() - 0.5).max(0.);
    let door = (rally.from + bank).dot(along).floor() + 0.5 - rally.from.dot(along);
    let centre = rally.from + side * (rally.half.dot(side).abs() + 0.5);
    Some((centre + along * door.clamp(-half, half), side))
}

impl Exits {
    pub(super) fn draw(
        &mut self,
        ink: &mut Gizmos<PlacementGizmos>,
        field: &BattlefieldMap,
        view: &Arc<WorldView>,
        rallies: &[Rally],
        rim: Rim,
    ) {
        if self.frame.as_ptr() != Arc::as_ptr(view) || self.destinations != rallies {
            self.destinations.clear();
            self.destinations.extend_from_slice(rallies);
            self.barred.clear();
            self.mouths.clear();
            self.frame = Arc::downgrade(view);
            if let Some(ground) = KnownGround::new(view) {
                for &rally in rallies {
                    if rally.ground && ground.access(rally.flag, 0.) == Access::Blocked {
                        self.barred.push(rally.flag);
                    }
                    if let Some((point, side)) = mouth(rally)
                        && ground.access(point, 0.25) == Access::Blocked
                        && point.distance_squared(rally.flag) > 0.5
                    {
                        self.mouths.push((point, side));
                    }
                }
            }
        }
        for &flag in &self.barred {
            orders::blocked(ink, field, flag, rim);
        }
        for &(point, side) in &self.mouths {
            for offset in [-0.31, -0.12] {
                let at = point + side * offset;
                let ends = [-0.34, 0.34].map(|t| at + side.perp() * t);
                ink.line(
                    on_ground(field, ends[0].x, ends[0].y),
                    on_ground(field, ends[1].x, ends[1].y),
                    PINCH,
                );
            }
        }
    }
}

#[derive(Default)]
pub(super) struct Clipboard {
    frame: Weak<WorldView>,
    plots: Vec<(IVec2, IVec2, bool)>,
    def: String,
    access: Option<PlotAccess>,
    selected: Vec<u32>,
    echo: Option<u32>,
    until: f32,
}

impl Clipboard {
    fn plan(
        &mut self,
        view: &Arc<WorldView>,
        marks: &Marks,
        input: &InputPresentation,
        id: &str,
    ) -> Option<&PlotAccess> {
        if self.frame.as_ptr() != Arc::as_ptr(view)
            || self.plots != marks.placement
            || self.def != id
        {
            self.frame = Arc::downgrade(view);
            self.plots.clone_from(&marks.placement);
            id.clone_into(&mut self.def);
            self.access = plot_access(view, id, input.placement_sites());
        }
        self.access.as_ref()
    }

    fn strength(&mut self, selection: &[u32], echo: Option<u32>, now: f32) -> f32 {
        if self.selected != selection || self.echo != echo {
            self.echo = echo;
            self.selected.clear();
            self.selected.extend_from_slice(selection);
            self.until = now + 2.45;
        }
        ((self.until - now) / FADE).clamp(0., 1.)
    }
}

pub(super) fn draw(
    host: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    input: Option<Res<InputPresentation>>,
    (time, marks, reports): (Res<Time>, Res<Marks>, Res<crate::regiments::BattleReports>),
    mut state: Local<Clipboard>,
    (mut overlay, mut thread): (Gizmos<PlacementGizmos>, Gizmos<MarkGizmos>),
) {
    let (Some(host), Some(field), Some(input), Some(sample)) =
        (host, field, input, reports.sample.as_ref())
    else {
        return;
    };
    if reports.reloaded || field.is_changed() || host.is_added() {
        *state = Clipboard::default();
    }
    let strength = state.strength(
        &marks.selected,
        input.order_echoes().last().map(|e| e.seq),
        time.elapsed_secs(),
    );
    if input.formation_line().is_some() {
        return;
    }
    if !marks.placement.is_empty()
        && let Some(id) = input.placement_def_id()
    {
        if let Some(access) = state.plan(&sample.current, &marks, &input, id) {
            openings(&mut overlay, &field, access);
        }
        return;
    }
    if marks.selected.is_empty() || strength <= 0. {
        return;
    }
    let view = &sample.current;
    if view.observing || view.routes.is_empty() {
        return;
    }

    // A brigade normally has one shared destination. Show its centre
    // thread once, with a fixed limit for separately commanded subgroups.
    let mut shown: Vec<&UnitRoute> = Vec::new();
    for id in &marks.selected {
        let Some(route) = view.routes.get(id) else {
            continue;
        };
        if (route.queued == 0 && marks.selected.len() > 1)
            || shown.iter().any(|previous| same_orders(previous, route))
        {
            continue;
        }
        let Ok(index) = view.entities.binary_search_by_key(id, |unit| unit.id) else {
            continue;
        };
        let unit = &view.entities[index];
        if unit.hp_permille <= 0 || unit.death_tick.is_some() {
            continue;
        }
        let from = Vec2::new(unit.x as f32, unit.y as f32) / 1000.;
        let locate = |p: Vec2| {
            if view
                .player_view
                .as_deref()
                .is_some_and(|seat| seat.is_visible(p.x.floor() as i32, p.y.floor() as i32))
            {
                on_ground(&field, p.x, p.y)
            } else {
                // Never follow the height of an unseen road or bridge.
                Vec3::new(p.x, super::LIFT, p.y)
            }
        };
        let mut start = route.has_current.then_some(from);
        let colour = PIN.with_alpha(0.67 * strength);
        for &target in &route.points {
            if let Some(origin) = start {
                let distance = target.distance(origin);
                // Do not let one long order consume a whole frame of ink.
                let count = (distance / 0.6).ceil().clamp(1., 72.) as u32;
                for i in 0..count {
                    let p = |frac| locate(origin.lerp(target, (i as f32 + frac) / count as f32));
                    thread.line(p(0.10), p(0.56), colour);
                }
            }
            if Some(target) != route.tail {
                let corner = |i| {
                    locate(target + Vec2::from_angle(std::f32::consts::FRAC_PI_2 * i as f32) * 0.15)
                };
                overlay.linestrip((0..=4).map(corner), colour);
            }
            start = Some(target);
        }
        if let Some(end) = route.tail {
            let foot = locate(end);
            let head = foot + Vec3::Y * 0.78;
            // The last queued destination wears a miniature gold pennon,
            // not a second full-sized rally standard.
            overlay.linestrip(
                [
                    foot,
                    head,
                    head + Vec3::new(0.28, -0.13, -0.28),
                    head - Vec3::Y * 0.29,
                ],
                PIN.with_alpha(strength),
            );
        }
        shown.push(route);
        if shown.len() == 4 {
            break;
        }
    }
}

fn same_orders(a: &UnitRoute, b: &UnitRoute) -> bool {
    a.tail == b.tail
        && a.queued == b.queued
        && a.has_current == b.has_current
        && a.points.len() == b.points.len()
        && a.points
            .iter()
            .zip(&b.points)
            .enumerate()
            .all(|(i, (a_pos, b_pos))| {
                // Current slots in the same formation have different offsets.
                (i == 0 && a.has_current && a.tail.is_some()) || a_pos == b_pos
            })
}

fn openings(ink: &mut Gizmos<PlacementGizmos>, field: &BattlefieldMap, access: &PlotAccess) {
    for &tile in access.narrow.iter().chain(&access.blocked) {
        let center = tile.as_vec2() + 0.5;
        let at = |x, z| on_ground(field, center.x + x, center.y + z);
        if access.blocked.contains(&tile) {
            // No barred seal: the plot is legal; it closes this mouth.
            for side in [-1., 1.] {
                ink.line(at(-0.29, -0.29 * side), at(0.29, 0.29 * side), PINCH);
            }
        } else {
            for side in [-1., 1.] {
                ink.linestrip(
                    [
                        at(side * 0.30, -0.22),
                        at(side * 0.11, 0.),
                        at(side * 0.30, 0.22),
                    ],
                    PINCH,
                );
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exit_marks_first_tile_outside_turned_rectangles_not_the_flag_or_doorstep() {
        let route = Rally {
            from: Vec2::new(3., 1.5),
            half: Vec2::new(2., 1.5),
            flag: Vec2::new(8., 1.5),
            ground: true,
        };
        assert_eq!(mouth(route), Some((Vec2::new(5.5, 1.5), Vec2::X)));
        let turned = Rally {
            from: route.from.yx(),
            half: route.half.yx(),
            flag: route.flag.yx(),
            ..route
        };
        assert_eq!(mouth(turned), Some((Vec2::new(1.5, 5.5), Vec2::Y)));
        assert_eq!(
            mouth(Rally {
                flag: route.from,
                ..route
            }),
            None
        );
    }

    #[test]
    fn order_hints_expire_without_restarting_on_every_snapshot() {
        let mut state = Clipboard::default();
        assert_eq!(state.strength(&[1], Some(1), 0.), 1.);
        assert_eq!(state.strength(&[1], Some(1), 3.), 0.);
        assert_eq!(state.strength(&[1], Some(2), 3.1), 1.);
        assert_eq!(state.strength(&[1], Some(2), 6.), 0.);
        assert_eq!(state.strength(&[2], Some(2), 6.1), 1.);
    }

    #[test]
    fn shared_queue_has_one_pennon_but_a_different_turn_keeps_its_line() {
        let a = UnitRoute {
            points: vec![Vec2::X, Vec2::Y, Vec2::ONE],
            queued: 2,
            has_current: true,
            tail: Some(Vec2::ONE),
        };
        let mut b = a.clone();
        b.points[0] = Vec2::ZERO;
        assert!(same_orders(&a, &b));
        b.points[1] = Vec2::X;
        assert!(!same_orders(&a, &b));
    }
}
