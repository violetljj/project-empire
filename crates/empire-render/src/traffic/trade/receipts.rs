//! A short, click-through world receipt. Group simultaneous arrivals by
//! desk, include the actual bonus (also for a food cargo), never the route's
//! forecast. Amounts are copied from the public statement, not recomputed.
use super::{BattleReports, ResourceType, WorldView, point};
use crate::survey::lettering;
use bevy::prelude::*;
use std::collections::BTreeMap;

#[derive(Default)]
struct Credit {
    amounts: [i64; 4],
    cart: u32,
}

impl Credit {
    fn accept(&mut self, cart: u32, kind: ResourceType, amount: i32, food: i32) {
        self.cart = cart;
        let slot = match kind {
            ResourceType::Gold => 0,
            ResourceType::Food => 1,
            ResourceType::Wood => 2,
            ResourceType::Stone => 3,
        };
        self.amounts[slot] += i64::from(amount);
        self.amounts[1] += i64::from(food);
    }

    fn text(&self) -> String {
        self.amounts
            .iter()
            .zip(['金', '粮', '木', '石'])
            .filter(|&(&n, _)| n > 0)
            .map(|(n, c)| format!("+{n} {c}"))
            .collect::<Vec<_>>()
            .join("  ")
    }
}

struct Line {
    label: Entity,
    age: f32,
    at: Vec3,
    desk: u32,
    inset: f32,
}

#[derive(Default)]
pub(super) struct Notices {
    seen: Option<(i32, bool, u32)>,
    lines: Vec<Line>,
}

impl Notices {
    fn issued(&mut self, view: &WorldView, reload: bool) -> Option<u32> {
        let id = view.player_view.as_ref()?.player_id;
        let (was, watching, tick) = self.seen.replace((id, view.observing, view.tick))?;
        (!reload
            && id == was
            && watching == view.observing
            && (tick..=tick.saturating_add(2 * super::SIM_TPS)).contains(&view.tick))
        .then_some(tick)
    }
}

const LIFE: f32 = 1.56;

#[derive(Component)]
pub(super) struct Tally;

type Labels<'w, 's> = Query<
    'w,
    's,
    (
        &'static mut Node,
        &'static mut ImageNode,
        &'static mut BackgroundColor,
        &'static mut BorderColor,
    ),
    With<Tally>,
>;

fn place(label: &mut Node, p: Vec2, size: Vec2, inset: f32) {
    if p.min_element() < 0. || p.cmpgt(size).any() {
        label.display = Display::None;
        return;
    }
    let left = (inset + 3.).min(size.x * 0.5);
    label.display = Display::Flex;
    label.left = px(p.x.clamp(left, size.x - left));
    label.top = px(p.y.max(31.));
}

pub(super) fn show(
    mut commands: Commands,
    reports: Res<BattleReports>,
    (time, reduced): (Res<Time>, Res<crate::ReducedEffects>),
    mut notices: Local<Notices>,
    mut images: ResMut<Assets<Image>>,
    mut labels: Labels,
    camera: Query<(&Camera, &GlobalTransform), With<Camera3d>>,
) {
    let view = reports.sample.as_ref().map(|s| s.current.as_ref());
    let last = view.and_then(|v| notices.issued(v, reports.reloaded));
    let setup = view.and_then(|view| {
        let (camera, eye) = camera.single().ok()?;
        Some((
            view,
            view.player_view.as_ref()?,
            camera,
            eye,
            camera.logical_viewport_size()?,
        ))
    });
    let (Some(last), Some((view, seat, camera, eye, size))) = (last, setup) else {
        for l in notices.lines.drain(..) {
            commands.entity(l.label).try_despawn();
        }
        if setup.is_none() {
            notices.seen = None;
        }
        return;
    };
    let project = |at: Vec3| {
        let tile = at.xz().floor().as_ivec2();
        if !seat.is_visible(tile.x, tile.y) {
            return None;
        }
        camera.world_to_viewport(eye, at).ok()
    };
    let mut payments = BTreeMap::<u32, Credit>::new();
    for trip in &view.deliveries {
        if (last..view.tick).contains(&trip.tick) {
            payments.entry(trip.home).or_default().accept(
                trip.cart,
                trip.resource,
                trip.amount,
                trip.bonus_food,
            );
        }
    }
    let ink = |a| Color::srgba(0.115, 0.078, 0.051, 0.83 * a);
    let gilt = |a| Color::srgba(0.99, 0.71, 0.24, a);
    let mut stack: BTreeMap<u32, f32> = BTreeMap::new();
    for (desk, credit) in payments {
        let caption = credit.text();
        let Some(base) = point(view, credit.cart).or_else(|| point(view, desk)) else {
            continue;
        };
        let at = base + Vec3::Y * 1.47;
        let Some(p) = project(at) else { continue };
        if caption.is_empty() || p.min_element() < 0. || p.cmpgt(size).any() {
            continue;
        }
        let mut label = Node {
            position_type: PositionType::Absolute,
            border: UiRect {
                left: px(3.),
                ..default()
            },
            border_radius: BorderRadius::all(px(4.)),
            ..default()
        };
        let mut icon = ImageNode::new(images.add(lettering::strip()));
        let inset = lettering::set(&mut images, &mut icon, &mut label, &caption);
        place(&mut label, p, size, inset);
        let id = commands
            .spawn((
                Tally,
                Pickable::IGNORE,
                bevy::ui::FocusPolicy::Pass,
                label,
                icon,
                UiTransform::from_translation(Val2::percent(-50., -100.)),
                BackgroundColor(ink(1.)),
                BorderColor::all(gilt(1.)),
            ))
            .id();
        stack.insert(desk, 32.);
        notices.lines.push(Line {
            label: id,
            desk,
            age: 0.,
            at,
            inset,
        });
        debug!(target:"empire_client::render::trade", "desk={desk} tick={} {caption}",view.tick);
    }
    let mut dead = Vec::new();
    for line in notices.lines.iter_mut().rev() {
        let Ok((mut label, mut text, mut bg, mut edge)) = labels.get_mut(line.label) else {
            continue;
        };
        if !view.paused {
            line.age += time.delta_secs();
        }
        let pos = project(line.at);
        if line.age >= LIFE || pos.is_none() {
            dead.push(line.label);
            commands.entity(line.label).try_despawn();
            continue;
        }
        let lift = if reduced.0 {
            0.
        } else {
            20. * (1. - (-2.6 * line.age).exp())
        };
        let offset = stack.entry(line.desk).or_default();
        if let Some(p) = pos {
            place(&mut label, p - Vec2::Y * (lift + *offset), size, line.inset);
        }
        *offset += 32.;
        let alpha = ((LIFE - line.age) * 2.8).clamp(0., 1.);
        text.color = Color::srgba(1., 0.945, 0.82, alpha);
        bg.0 = ink(alpha);
        *edge = BorderColor::all(gilt(alpha));
    }
    if !dead.is_empty() {
        notices.lines.retain(|l| !dead.contains(&l.label));
    }
}

#[test]
fn multiple_wagons_and_a_food_bonus_make_one_exact_receipt() {
    let mut till = Credit::default();
    till.accept(4, ResourceType::Food, 8, 1);
    till.accept(5, ResourceType::Gold, 19, 3);
    till.accept(6, ResourceType::Gold, 14, 0);
    till.accept(7, ResourceType::Stone, 0, 0);
    assert_eq!(till.text(), "+33 金  +12 粮");
}
