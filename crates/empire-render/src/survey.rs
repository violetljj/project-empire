//! A single, click-through field caption. Anchor to the *snapped* plot,
//! not the pointer. Read the same forecasts that drew the ground marks;
//! never ask the world for another legality or income calculation.
use crate::battlefield::{deck_height, ground_height};
use bevy::{prelude::*, ui::UiSystems};
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation, OrderEchoKind};
use empire_contracts::generated::ResidentState;
use empire_host::input::placement::BuildIssue;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum Estate {
    Field(Option<i32>),
    Manor {
        new: usize,
        covered: usize,
        bonus: i32,
        converts: Option<i32>,
    },
    Chapter {
        new: usize,
        covered: usize,
        converts: i32,
    },
}

#[derive(Resource, Default, PartialEq, Eq, Clone, Copy)]
pub(crate) struct Notes {
    pub spans: usize,
    pub interrupted: usize,
    pub exit_cells: usize,
    pub estate: Option<Estate>,
    lane: Option<cartway::Lane>,
}

mod cartway;
pub(crate) mod lettering;
mod ribbon;

#[derive(Component)]
struct Ribbon;

pub(crate) fn install(app: &mut App) {
    app.init_resource::<Notes>()
        .add_systems(Startup, setup)
        // The planning systems in Update contribute only while their tool
        // is active. No leftover warnings on a cancel, rejected site or load.
        .add_systems(PreUpdate, |mut notes: ResMut<Notes>| {
            *notes = Notes::default()
        })
        .add_systems(PostUpdate, cartway::draw.before(present))
        .add_systems(PostUpdate, present.before(UiSystems::Prepare));
}

fn setup(mut commands: Commands, mut images: ResMut<Assets<Image>>) {
    commands.spawn((
        Ribbon,
        Pickable::IGNORE,
        bevy::ui::FocusPolicy::Pass,
        Node {
            position_type: PositionType::Absolute,
            display: Display::None,
            border: UiRect {
                left: px(3.),
                ..default()
            },
            border_radius: BorderRadius::all(px(3.)),
            ..default()
        },
        UiTransform::from_translation(Val2::percent(-50., -100.)),
        BackgroundColor(Color::srgba(0.075, 0.085, 0.088, 0.94)),
        BorderColor::all(GOLD),
        ImageNode::new(images.add(lettering::strip())),
    ));
}

const GOLD: Color = Color::srgb(0.98, 0.8, 0.45);
const JADE: Color = Color::srgb(0.45, 0.92, 0.82);
const AMBER: Color = Color::srgb(1., 0.61, 0.24);
const RED: Color = Color::srgb(1., 0.39, 0.27);

fn percent_value(bps: i32) -> String {
    format!("{}%", f64::from(bps) / 100.)
}

#[derive(PartialEq, Eq, Copy, Clone)]
enum Plan {
    Compact,
    Through(i32),
    Turn(i32, i32),
}

#[derive(PartialEq, Eq, Copy, Clone, Default)]
struct Reading {
    plan: Option<Plan>,
    notes: Notes,
    count: usize,
    denied: usize,
    issue: Option<BuildIssue>,
    suggest_outpost: bool,
}

impl Reading {
    fn caption(self, name: &str) -> (String, Color) {
        let mut label = name.to_owned();
        if self.count > 1 {
            label.push_str(&format!(" × {}", self.count));
        }
        if let Some(issue) = self.issue {
            let why = match issue {
                BuildIssue::Blocked => "位置受阻",
                BuildIssue::Funds => "资源不足",
                BuildIssue::Cliff => "地势过陡",
                BuildIssue::OutsideInfluence if self.suggest_outpost => "越界 · 先在界内建侦察哨站",
                BuildIssue::OutsideInfluence => "越界 · 整块地都要在界内",
            };
            return if self.denied == self.count {
                (format!("{label}  ·  {why}"), RED)
            } else {
                (format!("{label}  ·  {} 处不可建", self.denied), AMBER)
            };
        }
        match self.plan {
            Some(Plan::Compact) => label.push_str("  ·  R 改跨街"),
            Some(Plan::Through(width)) => {
                label.push_str(&format!("  ·  跨街留 {width} 格  ·  R 切换"))
            }
            Some(Plan::Turn(w, h)) => label.push_str(&format!("  ·  {w}×{h}  ·  R 转向")),
            None => {}
        }
        let n = self.notes;
        let mut color = GOLD;
        if n.spans > 0 {
            label.push_str(&format!("  ·  可接 {} 跨", n.spans));
            color = JADE;
        }
        if n.interrupted > 0 {
            label.push_str(&format!("  ·  将断开 {} 跨", n.interrupted));
            color = AMBER;
        }
        if n.exit_cells > 0 {
            label.push_str(&format!("  ·  占桥口 {} 格", n.exit_cells));
            color = AMBER;
        }
        if let Some(lane) = n.lane {
            label.push_str(match lane {
                cartway::Lane::Trade => "  ·  占商路",
                cartway::Lane::Gap => "  ·  占过道",
            });
            color = AMBER;
        }
        match n.estate {
            Some(Estate::Field(Some(rate))) => {
                label.push_str(&format!("  ·  庄园交付 +{}", percent_value(rate)))
            }
            Some(Estate::Field(None)) => label.push_str("  ·  庄园范围外"),
            Some(Estate::Manor {
                new,
                covered,
                bonus,
                converts,
            }) => {
                if new > 0 {
                    label.push_str(&format!("  ·  新增 {new} 块田 +{}", percent_value(bonus)));
                } else if covered == 0 {
                    label.push_str("  ·  范围内无农田");
                }
                if covered > 0 {
                    label.push_str(&format!("  ·  {covered} 块已覆盖"));
                }
                if let Some(rate) = converts {
                    label.push_str(&format!("  ·  粮转金 {}", percent_value(rate)));
                }
            }
            Some(Estate::Chapter {
                new,
                covered,
                converts,
            }) => {
                if new > 0 {
                    label.push_str(&format!(
                        "  ·  新增 {new} 座庄园  ·  粮转金 {}",
                        percent_value(converts)
                    ));
                } else if covered == 0 {
                    label.push_str("  ·  范围内无庄园");
                }
                if covered > 0 {
                    label.push_str(&format!("  ·  {covered} 座已覆盖"));
                }
            }
            None => {}
        }
        (label, color)
    }
}

#[derive(Default)]
struct Last {
    name: String,
    reading: Option<Reading>,
    seq: Option<u32>,
    returning: Option<(Vec2, f32, usize)>,
    shown: Option<usize>,
    logged: Option<u32>,
    half_width: f32,
}

impl Last {
    // Only a manual move prompts this note. Drafted people and ordinary
    // soldiers do not resume a civilian job on arrival.
    fn order(&mut self, input: &InputPresentation, runtime: &HostRuntime, now: f32) {
        let Some(echo) = input.order_echoes().last() else {
            return;
        };
        if self.seq == Some(echo.seq) {
            return;
        }
        self.seq = Some(echo.seq);
        self.returning = None;
        if echo.kind != OrderEchoKind::Move || input.selected_ids().is_empty() {
            return;
        }
        let sample = runtime.sample_view();
        let people = &sample.current.city_entities;
        let workers = input
            .selected_ids()
            .iter()
            .filter(|id| {
                matches!(
                    people.get(id).and_then(|p| p.resident_state),
                    Some(ResidentState::Working | ResidentState::Hauling)
                )
            })
            .count();
        if workers > 0 {
            self.returning = Some((echo.point, now + 1.65, workers));
        }
    }
}

type Label<'a> = (&'a mut Node, &'a mut ImageNode, &'a mut BorderColor);

fn present(
    field: Option<Res<BattlefieldMap>>,
    (host, input): (Option<Res<HostRuntime>>, Option<Res<InputPresentation>>),
    time: Res<Time>,
    notes: Res<Notes>,
    camera: Query<(&Camera, &GlobalTransform), With<Camera3d>>,
    mut label: Query<Label, With<Ribbon>>,
    (mut last, mut images): (Local<Last>, ResMut<Assets<Image>>),
) {
    let Ok((mut node, mut sprite, mut edge)) = label.single_mut() else {
        return;
    };
    let hide = |node: &mut Mut<Node>| {
        if node.display != Display::None {
            node.display = Display::None;
        }
    };
    let (Some(field), Some(host), Some(input), Ok((camera, view))) =
        (field, host, input, camera.single())
    else {
        hide(&mut node);
        return;
    };
    let now = time.elapsed_secs();
    if field.is_changed() {
        *last = Last::default();
    }
    if bevy::log::tracing::enabled!(bevy::log::Level::TRACE) && !input.selected_ids().is_empty() {
        let sample = host.sample_view();
        let frame = &sample.current;
        if last.logged != Some(frame.tick)
            && let Some(v) = &frame.player_view
        {
            last.logged = Some(frame.tick);
            for &id in input.selected_ids() {
                if let Ok(i) = v.own_entities.binary_search_by_key(&id, |a| a.id) {
                    let e = &v.own_entities[i];
                    let role = frame.city_entities.get(&id).and_then(|a| a.resident_state);
                    trace!(
                        "selection tick={} id={} {} at {},{} {:?} {:?} load={}",
                        frame.tick, id, e.def_id, e.x, e.y, e.action, role, e.carry_amount
                    );
                }
            }
        }
    }
    last.order(&input, &host, now);
    let sites = input.placement_sites();
    let mut caption = None;
    let (at, height) = if let Some(def) = input.placement_def_id() {
        last.returning = None;
        last.shown = None;
        let Some(site) = sites.last().map(|p| p.site) else {
            hide(&mut node);
            return;
        };
        let sample = host.sample_view();
        let Some(model) = sample
            .current
            .player_view
            .as_ref()
            .and_then(|v| v.resolved_defs.get(def))
        else {
            hide(&mut node);
            return;
        };
        // Reuse the snapped host plan. A rectangular training court has no
        // public passage even when its outline matches that of a market.
        let plan = if let Some(open) = site.arcade(&model.footprint) {
            Some(Plan::Through(open.passage.size.min_element()))
        } else if model.footprint.arcade_width.is_some() {
            Some(Plan::Compact)
        } else if model.footprint.quarter_turn == Some(true) {
            Some(Plan::Turn(site.size.x, site.size.y))
        } else {
            None
        };
        let issue = sites.iter().find_map(|s| s.issue);
        let suggest_outpost = issue == Some(BuildIssue::OutsideInfluence)
            && def != "outpost"
            && sample
                .current
                .local_civilization
                .as_ref()
                .and_then(|c| c.mechanics.as_ref()?.influence.as_ref())
                .is_some_and(|r| r.anchors.iter().any(|a| a.building_def_id == "outpost"));
        let reading = Reading {
            plan,
            notes: *notes,
            count: sites.len(),
            denied: sites.iter().filter(|s| s.issue.is_some()).count(),
            issue,
            suggest_outpost,
        };
        if last.name != model.display_name || last.reading != Some(reading) {
            last.name.clone_from(&model.display_name);
            last.reading = Some(reading);
            let (line, ink) = reading.caption(&model.display_name);
            caption = Some(line);
            *edge = BorderColor::all(ink);
        }
        let half = Vec2::new(site.size.x as f32, site.size.y as f32) * 0.5;
        (
            Vec2::new(site.tile.x as f32, site.tile.y as f32) + half,
            half,
        )
    } else if let Some((point, _, count)) = last.returning.filter(|(_, end, _)| now < *end) {
        if last.shown != Some(count) {
            caption = Some(format!("{count} 名居民  ·  到达后返岗"));
            *edge = BorderColor::all(GOLD);
            last.reading = None;
            last.shown = Some(count);
        }
        (point, Vec2::splat(0.65))
    } else {
        hide(&mut node);
        return;
    };
    if let Some(line) = caption {
        last.half_width = lettering::set(&mut images, &mut sprite, &mut node, &line);
    }
    let doc = &field.document;
    let floor = deck_height(doc, at.x, at.y).unwrap_or_else(|| ground_height(doc, at.x, at.y));
    let project = |p: Vec2| {
        camera
            .world_to_viewport(view, Vec3::new(p.x, floor, p.y))
            .ok()
    };
    let (Some(pos), Some(size)) = (project(at), camera.logical_viewport_size()) else {
        hide(&mut node);
        return;
    };
    if pos.min_element() < 0. || pos.cmpgt(size).any() {
        hide(&mut node);
        return;
    }
    let gap = project(at - height).map_or(32., |p| (p.y - pos.y).abs()) + 15.;
    let inset = last.half_width.min(size.x * 0.5);
    let side =
        project(at + Vec2::new(height.x, -height.y)).map_or(gap, |p| (p.x - pos.x).abs() + 6.);
    let centres = sites
        .iter()
        .take(sites.len().saturating_sub(1))
        .filter_map(|s| {
            let p = s.site.tile;
            let a = Vec2::new(p.x as f32, p.y as f32) + height;
            let z = deck_height(doc, a.x, a.y).unwrap_or_else(|| ground_height(doc, a.x, a.y));
            camera.world_to_viewport(view, Vec3::new(a.x, z, a.y)).ok()
        });
    let Vec2 { x, y } = ribbon::anchor(pos, size, inset, Vec2::new(side, gap), centres);
    let (left, top) = (px(x.round()), px(y.min(size.y - 5.).round()));
    if node.display == Display::None || node.left != left || node.top != top {
        node.left = left;
        node.top = top;
        node.display = Display::Flex;
    }
}

#[cfg(test)]
mod tests;
