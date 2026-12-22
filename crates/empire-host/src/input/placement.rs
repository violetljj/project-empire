use empire_contracts::generated::{
    DesktopCampStatePhase, EffectHookEvent, EntityDef, EntityKind, ResourceBundle, SimCommand,
    Vec2i,
};
use glam::{IVec2, Vec2, Vec3};

mod arcade;
pub use arcade::Arcade;
#[cfg(test)]
mod arcade_tests;
#[cfg(test)]
mod turn_tests;

use super::{
    frame::{Actor, Frame},
    placement_grid::PlacementGrid,
    placement_shapes::{farm_snap, gate_site, wall_path},
};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum BuildIssue {
    Blocked,
    Cliff,
    OutsideInfluence,
    Funds,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Site {
    pub tile: IVec2,
    pub size: IVec2,
}

impl Site {
    pub fn new(tile: IVec2, size: IVec2) -> Self {
        Self { tile, size }
    }

    pub(super) fn cells(self) -> impl Iterator<Item = IVec2> {
        (self.tile.y..self.tile.y + self.size.y).flat_map(move |y| {
            (self.tile.x..self.tile.x + self.size.x).map(move |x| IVec2::new(x, y))
        })
    }

    pub(super) fn includes(self, tile: IVec2) -> bool {
        tile.cmpge(self.tile).all() && tile.cmplt(self.tile + self.size).all()
    }

    pub(super) fn contains(self, other: Self) -> bool {
        self.includes(other.tile) && (other.tile + other.size).cmple(self.tile + self.size).all()
    }

    pub(super) fn expanded(self, margin: i32) -> Self {
        Self::new(
            self.tile - IVec2::splat(margin),
            self.size + IVec2::splat(2 * margin),
        )
    }
}

#[derive(Clone, Copy, Debug)]
pub struct BuildPreview {
    pub site: Site,
    pub issue: Option<BuildIssue>,
}

#[derive(Clone)]
pub enum BuildRequest {
    Construct(String),
    Landmark { def_id: String, advance: SimCommand },
    UnpackCamp { entity_id: u32, def_id: String },
}

impl BuildRequest {
    pub fn def_id(&self) -> &str {
        match self {
            Self::Construct(id)
            | Self::Landmark { def_id: id, .. }
            | Self::UnpackCamp { def_id: id, .. } => id,
        }
    }
}

#[derive(Clone, Copy)]
enum Drag {
    Wall {
        start: IVec2,
        horizontal: Option<bool>,
    },
    Gate {
        start: IVec2,
    },
}

#[derive(Default)]
pub struct Placement {
    pub request: Option<BuildRequest>,
    pub preview: Vec<BuildPreview>,
    drag: Option<Drag>,
    gate_horizontal: Option<bool>,
    plan: arcade::Plan,
}

impl Placement {
    pub fn start(&mut self, request: BuildRequest) {
        self.cancel();
        self.request = Some(request);
    }

    pub fn cancel(&mut self) {
        self.request = None;
        self.preview.clear();
        self.drag = None;
        self.gate_horizontal = None;
        self.plan = arcade::Plan::default();
    }

    pub fn clear_drag(&mut self) {
        self.drag = None;
    }

    pub fn can_rotate(&self, frame: &Frame<'_>) -> bool {
        if matches!(self.request, Some(BuildRequest::UnpackCamp { .. })) {
            return false;
        }
        self.request
            .as_ref()
            .and_then(|r| frame.definition(r.def_id()))
            .is_some_and(|def| {
                let mut plan = self.plan;
                plan.rotate(&def.footprint) || gate(def)
            })
    }

    pub fn rotate(&mut self, frame: &Frame<'_>) -> bool {
        if matches!(self.request, Some(BuildRequest::UnpackCamp { .. })) {
            return false;
        }
        let Some(def) = self
            .request
            .as_ref()
            .and_then(|request| frame.definition(request.def_id()))
        else {
            return false;
        };
        if self.plan.rotate(&def.footprint) {
            return true;
        }
        if !gate(def) {
            return false;
        }
        let horizontal = self.preview.first().map_or_else(
            || {
                self.gate_horizontal
                    .unwrap_or(def.footprint.tiles_y.unwrap_or(1) == 1)
            },
            |preview| preview.site.size.y == 1,
        );
        self.gate_horizontal = Some(!horizontal);
        true
    }

    pub fn begin(&mut self, frame: &Frame<'_>, ground: Vec3) {
        if matches!(self.request, Some(BuildRequest::UnpackCamp { .. })) {
            return;
        }
        let Some(def) = self
            .request
            .as_ref()
            .and_then(|request| frame.definition(request.def_id()))
        else {
            return;
        };
        let point = board(ground);
        self.drag = if gate(def) {
            Some(Drag::Gate { start: tile(point) })
        } else if wall(def) {
            Some(Drag::Wall {
                start: tile(point - Vec2::splat(0.5)),
                horizontal: None,
            })
        } else {
            None
        };
    }

    pub fn update(&mut self, frame: &Frame<'_>, ground: Option<Vec3>, shift: bool) {
        self.preview.clear();
        let Some(def) = self
            .request
            .as_ref()
            .and_then(|request| frame.definition(request.def_id()))
        else {
            return;
        };
        let Some(ground) = ground else {
            return;
        };
        let point = board(ground);
        if let Some(BuildRequest::UnpackCamp { entity_id, def_id }) = &self.request {
            let size = IVec2::new(
                def.footprint.tiles_x.unwrap_or(1),
                def.footprint.tiles_y.unwrap_or(1),
            );
            let site = Site::new(tile(point - size.as_vec2() * 0.5), size);
            let issue =
                (!can_unpack(frame, *entity_id, def_id, site.tile)).then_some(BuildIssue::Blocked);
            self.preview.push(BuildPreview { site, issue });
            return;
        }
        let grid = PlacementGrid::new(frame);
        if let Some(Drag::Wall { start, horizontal }) = &mut self.drag {
            let end = tile(point - Vec2::splat(0.5));
            if *start != end && horizontal.is_none() {
                *horizontal = Some((end.x - start.x).abs() >= (end.y - start.y).abs());
            }
            self.preview.extend(
                wall_path(*start, end, horizontal.unwrap_or(true))
                    .into_iter()
                    .map(|cell| {
                        let site = Site::new(cell, IVec2::ONE);
                        BuildPreview {
                            site,
                            issue: grid.issue(site, def),
                        }
                    }),
            );
            return;
        }
        let site = if gate(def) {
            let end = tile(point);
            let start = match self.drag {
                Some(Drag::Gate { start }) => start,
                _ => end,
            };
            let policy = def.footprint.variable_span.as_ref();
            let direction = self.gate_horizontal.or_else(|| {
                (start == end)
                    .then(|| grid.connected_walls(start, policy.map_or(3, |p| p.default_span)))
            });
            gate_site(start, end, direction, policy)
        } else {
            let size = self.plan.size(&def.footprint);
            let ordinary = Site::new(tile(point - size.as_vec2() * 0.5), size);
            if !shift && def.resource_node.as_ref().is_some_and(|node| node.is_farm) {
                farm_snap(frame, &grid, def, point, ordinary)
            } else {
                ordinary
            }
        };
        let site = match (
            &self.request,
            frame
                .local_civilization()
                .and_then(|civ| civ.mechanics.as_ref()?.ward.as_ref()),
        ) {
            (Some(BuildRequest::Construct(_)), Some(rule)) => {
                let (x, y) =
                    empire_sim::mechanics::ward::snap_tile(rule, def, site.tile.x, site.tile.y);
                Site::new(IVec2::new(x, y), site.size)
            }
            _ => site,
        };
        let mut issue = grid.issue(site, def);
        // Shift keeps the tool active after a purchase. Re-read the local
        // seat's resolved cost, not the catalog price or the initial quote.
        // Gate and wall replacements can receive credit for dismantling.
        let may_refund = if gate(def) {
            grid.has_gate_replacement(site)
        } else {
            wall(def)
        };
        if issue.is_none()
            && matches!(self.request, Some(BuildRequest::Construct(_)))
            && !may_refund
            && frame
                .resources()
                .is_some_and(|resources| affordable(resources, site_cost(def, site.size)) == 0)
        {
            issue = Some(BuildIssue::Funds);
        }
        self.preview.push(BuildPreview { site, issue });
    }

    pub fn commit(
        &mut self,
        frame: &Frame<'_>,
        selected: &[Actor<'_>],
        shift: bool,
    ) -> Vec<SimCommand> {
        let Some(request) = self.request.as_ref() else {
            return Vec::new();
        };
        if let BuildRequest::UnpackCamp { entity_id, def_id } = request {
            let order = self
                .preview
                .first()
                .filter(|preview| {
                    preview.issue.is_none()
                        && can_unpack(frame, *entity_id, def_id, preview.site.tile)
                })
                .map(|preview| SimCommand::UnpackBuilding {
                    player_id: frame.local_id(),
                    entity_id: *entity_id,
                    tile_x: preview.site.tile.x,
                    tile_y: preview.site.tile.y,
                    queued: None,
                });
            if order.is_some() {
                self.cancel();
            }
            return order.into_iter().collect();
        }
        let Some(def) = frame.definition(request.def_id()) else {
            return Vec::new();
        };
        let Some(resources) = frame.resources() else {
            return Vec::new();
        };
        let builders: Vec<_> = selected
            .iter()
            .copied()
            .filter(|actor| can_build(frame, def, *actor))
            .map(|actor| actor.view.id)
            .collect();
        let planning = frame.view.city_player.is_some()
            && selected.iter().all(|actor| {
                actor.view.owner_id == frame.local_id() && actor.kind() == EntityKind::Building
            });
        let commands = if let BuildRequest::Landmark { advance, .. } = request {
            landmark_order(frame, def, advance, &self.preview, builders)
        } else if builders.is_empty() && !planning {
            Vec::new()
        } else {
            self.construction_orders(frame, def, resources, builders, shift)
        };
        self.clear_drag();
        if !commands.is_empty()
            && (!shift || matches!(self.request, Some(BuildRequest::Landmark { .. })))
        {
            self.cancel();
        }
        commands
    }

    fn construction_orders(
        &self,
        frame: &Frame<'_>,
        def: &EntityDef,
        resources: &ResourceBundle,
        builders: Vec<u32>,
        shift: bool,
    ) -> Vec<SimCommand> {
        let wall_drag = matches!(self.drag, Some(Drag::Wall { .. }));
        let multiple = wall_drag && self.preview.len() > 1;
        let grid = multiple.then(|| PlacementGrid::new(frame));
        let budget = if wall_drag {
            affordable(resources, quantities(def.cost.as_ref()))
        } else if wall(def) || gate(def) {
            1
        } else {
            affordable(resources, quantities(def.cost.as_ref())).min(1)
        };
        self.preview
            .iter()
            .filter(|preview| preview.issue.is_none())
            .filter(|preview| {
                !grid
                    .as_ref()
                    .and_then(|grid| grid.friendly_building(preview.site.tile))
                    .is_some_and(|actor| {
                        actor.def_id.ends_with("_gate")
                            || actor.def_id == def.id
                            || (def.id == "palisade_wall" && actor.def_id == "stone_wall")
                    })
            })
            .take(budget)
            .enumerate()
            .map(|(index, preview)| {
                let site = preview.site;
                let explicit = gate(def)
                    || def.footprint.quarter_turn == Some(true)
                    || site.arcade(&def.footprint).is_some();
                SimCommand::Build {
                    player_id: frame.local_id(),
                    builder_ids: builders.clone(),
                    building_def_id: def.id.clone(),
                    tile_x: site.tile.x,
                    tile_y: site.tile.y,
                    footprint_tiles_x: explicit.then_some(site.size.x),
                    footprint_tiles_y: explicit.then_some(site.size.y),
                    queued: Some(shift || index > 0),
                }
            })
            .collect()
    }
}

fn can_unpack(frame: &Frame<'_>, id: u32, building: &str, tile: IVec2) -> bool {
    frame.can_submit()
        && frame.view.camps.get(&id).is_some_and(|camp| {
            camp.phase == DesktopCampStatePhase::Packed && camp.building_def_id == building
        })
        && frame.view.unpack_sites.get(&id).is_some_and(|sites| {
            sites.contains(&Vec2i {
                x: tile.x,
                y: tile.y,
            })
        })
}

fn board(ground: Vec3) -> Vec2 {
    Vec2::new(ground.x, ground.z)
}

fn tile(point: Vec2) -> IVec2 {
    point.floor().as_ivec2()
}

fn gate(def: &EntityDef) -> bool {
    def.footprint.is_gate || def.footprint.variable_span.is_some()
}

fn wall(def: &EntityDef) -> bool {
    def.tags.iter().any(|tag| tag == "wall" || tag == "stakes")
}

fn quantities(bundle: Option<&ResourceBundle>) -> [i32; 4] {
    bundle.map_or([0; 4], |r| [r.food, r.wood, r.gold, r.stone])
}

fn affordable(resources: &ResourceBundle, cost: [i32; 4]) -> usize {
    quantities(Some(resources))
        .into_iter()
        .zip(cost)
        .filter(|(_, price)| *price > 0)
        .map(|(available, price)| (available / price).max(0) as usize)
        .min()
        .unwrap_or(usize::MAX)
}

fn site_cost(def: &EntityDef, size: IVec2) -> [i32; 4] {
    let mut price = quantities(def.cost.as_ref());
    if let Some(rule) = &def.footprint.variable_span
        && size
            != IVec2::new(
                def.footprint.tiles_x.unwrap_or(1),
                def.footprint.tiles_y.unwrap_or(1),
            )
    {
        for (cost, extra) in price
            .iter_mut()
            .zip(quantities(Some(&rule.extra_tile_cost)))
        {
            *cost += (size.x.max(size.y) - 1) * extra;
        }
    }
    price
}

fn can_build(frame: &Frame<'_>, building: &EntityDef, unit: Actor<'_>) -> bool {
    if !unit.live() || unit.kind() != EntityKind::Unit || unit.view.owner_id != frame.local_id() {
        return false;
    }
    let matches_tag = |tag: &str| building.tags.iter().any(|candidate| candidate == tag);
    if unit.tags("villager") && unit.def.is_some_and(|def| def.gatherer.is_some())
        || (matches_tag("stakes") && unit.tags("infantry"))
        || unit
            .def
            .and_then(|def| def.can_build_tags.as_ref())
            .is_some_and(|tags| tags.iter().any(|tag| matches_tag(tag)))
    {
        return true;
    }
    frame.local_civilization().is_some_and(|civ| {
        civ.hooks.iter().any(|hook| {
            hook.event == EffectHookEvent::OnMatchStart
                && hook
                    .params
                    .get("fieldBuilderTag")
                    .and_then(serde_json::Value::as_str)
                    .is_some_and(|tag| unit.tags(tag))
                && hook
                    .params
                    .get("fieldBuildableTags")
                    .and_then(serde_json::Value::as_array)
                    .is_some_and(|tags| {
                        tags.iter()
                            .filter_map(serde_json::Value::as_str)
                            .any(matches_tag)
                    })
        })
    })
}

fn landmark_order(
    frame: &Frame<'_>,
    def: &EntityDef,
    advance: &SimCommand,
    preview: &[BuildPreview],
    mut builders: Vec<u32>,
) -> Vec<SimCommand> {
    let Some(site) = preview
        .first()
        .filter(|p| p.issue.is_none())
        .map(|p| p.site)
    else {
        return Vec::new();
    };
    builders.retain(|id| frame.by_id(*id).is_some_and(|actor| actor.tags("villager")));
    if builders.is_empty() {
        let center = site.tile.as_vec2() + site.size.as_vec2() * 0.5;
        let nearby = frame
            .actors()
            .filter(|actor| actor.idle() && actor.tags("villager") && can_build(frame, def, *actor))
            .min_by_key(|actor| {
                let tile = Vec2::new(actor.view.x as f32, actor.view.y as f32) / 1_000.0;
                (
                    (center.distance_squared(tile) * 1_000_000.0) as i64,
                    actor.view.id,
                )
            });
        builders.extend(nearby.map(|actor| actor.view.id));
    }
    let mut advance = advance.clone();
    let SimCommand::AdvanceAge {
        builder_ids,
        landmark_tile,
        player_id,
        ..
    } = &mut advance
    else {
        return Vec::new();
    };
    if builders.is_empty() || *player_id != frame.local_id() {
        return Vec::new();
    }
    *builder_ids = Some(builders);
    *landmark_tile = Some(Vec2i {
        x: site.tile.x,
        y: site.tile.y,
    });
    vec![advance]
}
