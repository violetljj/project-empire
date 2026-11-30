use crate::ai::battlefield::{distance_sq, distance_to_point, square};
use crate::ai::scout_memory::position;
use crate::ai::{SpatialBuckets, TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{MILLI_TILE, dist_sq_big_int, normalize_milli};
use crate::nav::WATER;
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityDefFootprintPlacementRule as Placement,
    EntityKind, ResourceType, Vec2i,
};

pub(super) const MARKET_SPACING: i32 = 14 * MILLI_TILE;

pub(super) fn length_squared(a: &Vec2i, b: &Vec2i) -> i128 {
    dist_sq_big_int(a.x, a.y, b.x, b.y)
}

pub(super) fn is_shore(def: &EntityDef) -> bool {
    matches!(
        def.footprint.placement_rule,
        Some(Placement::Coastal | Placement::ShoreLand)
    )
}

pub(super) struct Shore {
    pub aim: Vec2i,
    pub origin: Vec2i,
}

pub(super) fn shoreline(
    frame: &TacticalFrame<'_>,
    def: &EntityDef,
    anchor: Option<&Unit>,
    scouted_shore: Option<&Vec2i>,
    probe: usize,
) -> Option<Shore> {
    let home = frame.home?;
    let observed = || {
        frame
            .own
            .items()
            .iter()
            .copied()
            .chain(frame.resources.reports())
            .chain(frame.enemies.items().iter().copied())
            .chain(&frame.view.visible_objectives)
    };
    let wet = |unit: &Unit| {
        frame
            .definition(unit)
            .is_some_and(|def| has_tag(def, "fish") || has_tag(def, "ship"))
    };
    let port = |unit: &Unit| frame.definition(unit).is_some_and(coastal);
    let water = anchor.filter(|unit| wet(unit)).or_else(|| {
        observed()
            .filter(|unit| wet(unit))
            .min_by_key(|unit| (distance_sq(anchor.unwrap_or(home), unit), unit.id))
    });
    let harbor = anchor.filter(|unit| port(unit)).or_else(|| {
        frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|unit| {
                port(unit) && water.is_none_or(|water| distance_sq(unit, water) <= square(10_000))
            })
            .min_by_key(|unit| (distance_sq(water.unwrap_or(home), unit), unit.id))
    });
    let Some(landmark) = harbor.or(water) else {
        let coast = scouted_shore.filter(|_| coastal(def))?;
        return Some(Shore {
            aim: coast.clone(),
            origin: coast.clone(),
        });
    };
    let land = observed()
        .filter(|unit| {
            let Some(definition) = frame.definition(unit) else {
                return false;
            };
            if wet(unit) || is_shore(definition) {
                return false;
            }
            if unit.owner_id == frame.view.player_id {
                return definition.kind == EntityKind::Building || definition.gatherer.is_some();
            }
            definition
                .resource_node
                .as_ref()
                .is_some_and(|r| r.resource_type != ResourceType::Food)
                && frame
                    .workers
                    .iter()
                    .any(|worker| distance_sq(worker, unit) <= square(6000))
        })
        .min_by_key(|unit| (distance_sq(landmark, unit), unit.id))
        .unwrap_or(home);
    let (inland, seaward) = harbor.zip(water).unwrap_or((land, landmark));
    let (dx, dy) = (seaward.x - inland.x, seaward.y - inland.y);
    let span = MILLI_TILE.max(dx.abs()).max(dy.abs());
    let (nx, ny) = (MILLI_TILE * dx / span, MILLI_TILE * dy / span);
    let offset_from = |origin: &Vec2i, depth, lateral| Vec2i {
        x: origin.x + nx * depth - ny * lateral,
        y: origin.y + ny * depth + nx * lateral,
    };
    let shore_width = |def: &EntityDef| {
        def.footprint
            .tiles_x
            .unwrap_or(1)
            .max(def.footprint.tiles_y.unwrap_or(1))
    };
    let direction = if probe.is_multiple_of(2) { 1 } else { -1 };
    if coastal(def)
        && harbor.is_none()
        && probe < 2
        && water
            .and_then(|unit| frame.definition(unit))
            .is_some_and(|school| {
                has_tag(school, "fish") && school.footprint.passability_mask & WATER == 0
            })
    {
        let origin = position(landmark);
        let aim = offset_from(&origin, 1, direction * ((shore_width(def) + 1) / 2));
        return Some(Shore { aim, origin });
    }
    if let Some(port) = harbor.filter(|_| !coastal(def)) {
        let fp = frame.definition(port)?;
        let flank = (shore_width(fp) + shore_width(def) + 1) / 2 + 1;
        let depth = [1, 2, 0, 3, 4][probe / 2 % 5];
        let origin = position(port);
        let aim = offset_from(
            &origin,
            -depth,
            direction * (flank + 2 * (probe / 10 % 3) as i32),
        );
        return Some(Shore { aim, origin });
    }
    let across = [0, 1, -1, 3, -3, 5, -5];
    let along = [0, 3, -3, 6, -6];
    let depth = across[probe % across.len()] - if coastal(def) { 0 } else { 2 };
    let offset = along[probe / across.len() % along.len()];
    let origin = harbor.map_or_else(
        || Vec2i {
            x: (land.x + landmark.x) / 2,
            y: (land.y + landmark.y) / 2,
        },
        position,
    );
    let aim = offset_from(&origin, depth, offset);
    Some(Shore { aim, origin })
}

pub(super) fn coastal(def: &EntityDef) -> bool {
    def.footprint.placement_rule == Some(Placement::Coastal)
}

pub(super) fn capital(def: &EntityDef) -> bool {
    def.production
        .as_ref()
        .is_some_and(|line| line.can_advance_age)
}

pub(super) fn open_districts(
    frame: &TacticalFrame<'_>,
    home: &Unit,
    foci: &mut Vec<(Vec2i, Option<u32>)>,
) {
    for worker in &frame.workers {
        if foci.len() >= 6 {
            break;
        }
        if distance_sq(worker, home) <= square(24_000)
            && foci
                .iter()
                .all(|(p, _)| distance_to_point(worker, p) >= square(8000))
        {
            foci.push((position(worker), Some(worker.id)));
        }
    }
}

pub(super) fn expansion_district<'a>(frame: &TacticalFrame<'a>, home: &Unit) -> Option<&'a Unit> {
    if frame.rules.micro_depth < 2 {
        return None;
    }
    let centers: Vec<_> = frame
        .own
        .items()
        .iter()
        .copied()
        .filter(|unit| frame.definition(unit).is_some_and(capital))
        .collect();
    let working: Vec<_> = frame
        .workers
        .iter()
        .copied()
        .filter(|worker| matches!(worker.action, Action::Gathering | Action::Returning))
        .collect();
    let districts = SpatialBuckets::new(working, |worker| (worker.x, worker.y));
    districts
        .items()
        .iter()
        .copied()
        .filter_map(|worker| {
            let nearest = centers
                .iter()
                .map(|center| distance_sq(center, worker))
                .min()?;
            if !(square(6500)..=square(20_000)).contains(&nearest)
                || !frame.safe_leg(&position(home), &position(worker))
            {
                return None;
            }
            let crew = districts.near(&position(worker), 4500).len();
            let score = 2 * crew.min(8) as i128 + (nearest / 16_000_000).min(8);
            (crew >= 2).then_some((worker, score))
        })
        .min_by_key(|(worker, score)| (-*score, worker.id))
        .map(|(worker, _)| worker)
}

pub(super) struct MarketSite<'a> {
    pub hub: &'a Unit,
    pub target: Vec2i,
}

pub(super) fn domestic_market<'a>(
    frame: &TacticalFrame<'a>,
    def: &EntityDef,
    home: &Unit,
) -> Option<MarketSite<'a>> {
    if !has_tag(def, "market") || trade_hub(def) {
        return None;
    }
    let hub = frame.own.items().iter().copied().find(|unit| {
        unit.action != Action::Dead && frame.definition(unit).is_some_and(trade_hub)
    })?;
    let w = def.footprint.tiles_x.unwrap_or(2) * 500;
    let h = def.footprint.tiles_y.unwrap_or(2) * 500;
    let (dx, dy) = (home.x - hub.x, home.y - hub.y);
    let directions = [
        (dx, dy),
        (dx - dy, dx + dy),
        (dx + dy, dy - dx),
        (-dy, dx),
        (dy, -dx),
        (1, 0),
        (0, 1),
        (-1, 0),
        (0, -1),
    ];
    for (x, y) in directions {
        if x == 0 && y == 0 {
            continue;
        }
        let (x, y) = normalize_milli(x, y);
        let target = Vec2i {
            x: w.max((frame.view.map_width * MILLI_TILE - w).min(hub.x + 17 * x)),
            y: h.max((frame.view.map_height * MILLI_TILE - h).min(hub.y + 17 * y)),
        };
        if distance_to_point(hub, &target) >= square(MARKET_SPACING)
            && clear_road(frame, &position(hub), &target)
        {
            return Some(MarketSite { hub, target });
        }
    }
    Some(MarketSite {
        hub,
        target: position(home),
    })
}

pub(super) fn trade_hub(def: &EntityDef) -> bool {
    def.building_aura
        .as_ref()
        .is_some_and(|aura| aura.is_domestic_trade_hub == Some(true))
}

pub(super) fn clear_road(frame: &TacticalFrame<'_>, start: &Vec2i, end: &Vec2i) -> bool {
    if !frame.safe_leg(start, end) {
        return false;
    }
    let (dx, dy) = (i64::from(end.x - start.x), i64::from(end.y - start.y));
    let length = (dx * dx + dy * dy).max(1);
    !frame.enemies.items().iter().any(|enemy| {
        let Some(weapons) = frame
            .enemy_definition(enemy)
            .filter(|def| def.kind == EntityKind::Unit && def.gatherer.is_none())
            .and_then(|def| def.combat.as_ref())
            .map(|combat| &combat.weapons)
        else {
            return false;
        };
        let Some(reach) = weapons.iter().map(|w| w.max_range_milli + 1500).max() else {
            return false;
        };
        let (ex, ey) = (i64::from(enemy.x - start.x), i64::from(enemy.y - start.y));
        let t = (1000 * (ex * dx + ey * dy) / length).clamp(0, 1000);
        i128::from(ex - t * dx / 1000).pow(2) + i128::from(ey - t * dy / 1000).pow(2)
            <= square(reach.max(5000))
    })
}
