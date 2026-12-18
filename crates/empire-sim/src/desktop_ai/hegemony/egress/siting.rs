//! Keep ordinary foundations out of working streets without moving a
//! specialised project away from the very feature that made it useful.
mod arcade;

use super::{
    Egress, EntityDef, EntityKind, Footprint, PlayerView, Roads, SimCommand, Vec2i, preparation,
    town_center,
};
use crate::desktop_ai::economy::arsenal::{can_muster_from_plan, roomy, yard};
use crate::engine::{muster::Yard, plots};

fn routine(view: &PlayerView, def: &EntityDef) -> bool {
    let has = |tag| def.tags.iter().any(|t| t == tag);
    if def.kind != EntityKind::Building
        || def.footprint.is_gate
        || def.footprint.placement_rule.is_some()
        || def.footprint.variable_span.is_some()
        || !(has("military") || has("economic") || has("tech"))
        || [
            "defense",
            "wall",
            "gate",
            "bridge",
            "tower",
            "landmark",
            "town_center",
            "market",
            "trade_post",
            "neutral_objective",
            "pasture",
            "district",
        ]
        .into_iter()
        .any(has)
    {
        return false;
    }
    let Some(rules) = view.desktop_city.as_ref().and_then(|c| c.rules.as_ref()) else {
        return true;
    };
    // The mine connection is planned together with the furnace. After the
    // furnace is in place, its armoury may move to a different *side*.
    !(rules
        .chain
        .as_ref()
        .is_some_and(|c| c.foundry_def_id == def.id)
        || rules.herd.as_ref().is_some_and(|h| {
            h.pastures
                .iter()
                .any(|p| p.slaughter_site_def_ids.contains(&def.id))
        })
        || rules.estate.as_ref().is_some_and(|e| {
            e.manor_def_id == def.id
                || e.tithe
                    .as_ref()
                    .is_some_and(|t| t.collector_def_id == def.id)
        })
        || rules
            .network
            .as_ref()
            .is_some_and(|n| def.tags.iter().any(|t| n.building_tags.contains(t)))
        || rules.ward.as_ref().is_some_and(|w| {
            w.combinations.iter().any(|recipe| {
                recipe
                    .required_tags
                    .iter()
                    .any(|t| def.tags.contains(t) && t != "house")
            })
        }))
}

fn furnace(view: &PlayerView, def: &EntityDef, site: Footprint) -> Option<Footprint> {
    let chain = view.desktop_city.as_ref()?.rules.as_ref()?.chain.as_ref()?;
    if def.id != chain.armory_def_id {
        return None;
    }
    view.own_entities.iter().find_map(|e| {
        if e.hp <= 0 || e.def_id != chain.foundry_def_id {
            return None;
        }
        let foundry = Footprint::of(e, view.resolved_defs.get(&e.def_id)?);
        foundry.rim().any(|p| site.covers(p)).then_some(foundry)
    })
}

fn recruits(def: &EntityDef) -> bool {
    def.production
        .as_ref()
        .is_some_and(|p| !p.trainable_ids.is_empty())
}

// Remember only usable, nearby military fronts. A later wood camp shouldn't
// undo the barracks siting decision, nor must a cramped old yard block housing.
fn fronts(view: &PlayerView, plot: Footprint, map: &Roads, all: bool) -> Vec<Yard> {
    if !view.inward_muster {
        return Vec::new();
    }
    let near = plot.padded(9); // six tiles of alternatives + three for the exit
    view.own_entities
        .iter()
        .filter_map(|actor| {
            let def = view.resolved_defs.get(&actor.def_id)?;
            if actor.hp <= 0
                || def.kind != EntityKind::Building
                || !recruits(def)
                || !all && !def.tags.iter().any(|t| t == "military")
            {
                return None;
            }
            let p = Footprint::of(actor, def);
            let front = yard(
                view,
                (p.x, p.y),
                (p.width, p.height),
                actor.rally_point.as_ref(),
            );
            (near.covers(front.apron(0, 0)) && roomy(front, |cell| map.open(cell))).then_some(front)
        })
        .collect()
}

impl Egress {
    pub(super) fn site(
        &self,
        view: &PlayerView,
        order: &mut SimCommand,
        chart: &mut Option<(Footprint, Roads)>,
        batch: &mut Vec<(Footprint, bool)>,
    ) -> bool {
        let SimCommand::Build {
            player_id,
            builder_ids,
            building_def_id,
            tile_x,
            tile_y,
            footprint_tiles_x,
            footprint_tiles_y,
            ..
        } = order
        else {
            return true;
        };
        let Some(def) = view.resolved_defs.get(building_def_id) else {
            return true;
        };
        if *player_id != view.player_id {
            return true;
        }
        let width = def.footprint.tiles_x.unwrap_or(1);
        let height = def.footprint.tiles_y.unwrap_or(1);
        let mut plot = Footprint {
            x: *tile_x,
            y: *tile_y,
            width: footprint_tiles_x.unwrap_or(width),
            height: footprint_tiles_y.unwrap_or(height),
        };
        let solid = def.footprint.blocks_movement;
        let can_span = def.footprint.arcade_width.is_some();
        // An assigned trade expedition has already registered the precise
        // centre of its destination. Do not move it or override an explicit plan.
        let movable = if can_span {
            builder_ids.is_empty()
                && footprint_tiles_x.is_none()
                && footprint_tiles_y.is_none()
                && arcade::flexible(view, def)
        } else {
            solid && routine(view, def)
        };
        if (movable || can_span)
            && chart.is_none()
            && view.regions.is_some()
            && let Some(town) = town_center(view)
        {
            let town = Footprint::of(town, &view.resolved_defs[&town.def_id]);
            let mut map = Roads::new(view, town);
            for &(planned, blocks) in batch.iter() {
                if blocks {
                    map.mark(planned, false);
                }
            }
            *chart = Some((town, map));
        }
        if movable && let Some((town, map)) = chart.as_ref() {
            let Some(next) = self.place(view, def, plot, *town, map, batch) else {
                return false;
            };
            if (next.width, next.height) != (plot.width, plot.height) {
                (*footprint_tiles_x, *footprint_tiles_y) = (Some(next.width), Some(next.height));
            }
            plot = next;
            (*tile_x, *tile_y) = (plot.x, plot.y);
        } else if chart.as_ref().is_some_and(|(_, map)| map.leased(plot)) {
            return false;
        }
        if solid && let Some((_, map)) = chart {
            map.plan(plot, def);
        }
        batch.push((plot, solid));
        true
    }

    fn place(
        &self,
        view: &PlayerView,
        def: &EntityDef,
        plot: Footprint,
        town: Footprint,
        map: &Roads,
        batch: &[(Footprint, bool)],
    ) -> Option<Footprint> {
        let reserved = |p: Footprint| {
            self.openings.iter().any(|&b| b.overlaps(p))
                || map.leased(p)
                || batch.iter().any(|&(b, _)| b.overlaps(p))
        };
        let exit = map.path(town.rim(), None).unwrap_or_default();
        let fronts = fronts(view, plot, map, def.footprint.arcade_width.is_some());
        if let Some(span) = def.footprint.arcade_width {
            let street = arcade::Street {
                town,
                map,
                exit: &exit,
                fronts: &fronts,
            };
            if let Some(next) = street.choose(view, def, plot, span, reserved) {
                return Some(next);
            }
        }
        let crosses = |p: Footprint| exit.iter().any(|&t| p.covers(t));
        let turn = plot.width != plot.height
            && def.footprint.quarter_turn == Some(true)
            && plots::accepts(&def.footprint, plot.width, plot.height);
        let obstructed = turn
            && plot
                .tiles()
                .any(|cell| view.is_explored(cell.0, cell.1) && !map.open(cell));
        let hard = obstructed
            || reserved(plot)
            || crosses(plot) && map.path(town.rim(), Some(plot)).is_none();
        // Busy towns already supporting passing traffic should not squeeze it
        // into single file. Never hold up construction to *create* a wider road.
        let busy = view.population >= 16;
        let wide = if busy && town.padded(12).overlaps(plot) {
            map.boulevard(town, &exit, None).unwrap_or_default()
        } else {
            Vec::new()
        };
        let narrows = |p: Footprint| wide.iter().any(|&(x, y)| p.intersects(x, y, 2, 2));
        let narrower = narrows(plot) && map.boulevard(town, &exit, Some(plot)).is_none();
        let producer = recruits(def);
        let workers: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && super::tagged(view, &e.def_id, "villager")
            })
            .map(|e| (e.x.div_euclid(1000), e.y.div_euclid(1000)))
            .collect();
        let cost = |p: Footprint, tight: bool| {
            let clear = |cell| !p.covers(cell) && map.open(cell);
            let blocked = producer
                && view.inward_muster
                && !roomy(yard(view, (p.x, p.y), (p.width, p.height), None), clear)
                || fronts
                    .iter()
                    .any(|&front| p.padded(3).covers(front.apron(0, 0)) && !roomy(front, clear));
            // Prefer a worker's only way out over the cart lane, passing
            // space and muster apron. None is a new veto on construction.
            8 * u32::from(map.traps(p, &workers))
                + 4 * u32::from(map.cuts_street(p))
                + 2 * u32::from(tight)
                + u32::from(blocked)
        };
        let original = cost(plot, narrower);
        if !hard && original == 0 {
            return Some(plot);
        }

        let link = furnace(view, def, plot);
        let origin = Vec2i {
            x: plot.x,
            y: plot.y,
        };
        let search = |width, height, first| {
            let mut adjusted;
            let def = if width != def.footprint.tiles_x.unwrap_or(1)
                || height != def.footprint.tiles_y.unwrap_or(1)
            {
                adjusted = def.clone();
                adjusted.footprint.tiles_x = Some(width);
                adjusted.footprint.tiles_y = Some(height);
                &adjusted
            } else {
                def
            };
            let chosen = preparation::build_matching(view, def, &origin, first..=6, |cx, cy| {
                let p = Footprint {
                    x: cx - width / 2,
                    y: cy - height / 2,
                    width,
                    height,
                };
                if reserved(p)
                    || def.footprint.arcade_width.is_some() && !arcade::same_ward(view, plot, p)
                    || hard && (p.x, p.y) != (plot.x, plot.y) && crosses(p)
                    || link.is_some_and(|forge| !forge.rim().any(|t| p.covers(t)))
                    || !p
                        .tiles()
                        .all(|(x, y)| view.is_visible(x, y) && map.open((x, y)))
                {
                    return None;
                }
                let cost = cost(p, narrows(p));
                (hard || cost < original).then_some(cost)
            });
            if let Some(SimCommand::Build {
                tile_x: x,
                tile_y: y,
                ..
            }) = chosen
            {
                let p = Footprint {
                    x,
                    y,
                    width,
                    height,
                };
                // Recheck only the shortlisted replacement. Moving a worksite may
                // redirect the same road around the next side of a furnace.
                if (!crosses(p) || map.path(town.rim(), Some(p)).is_some())
                    && (!producer || can_muster_from_plan(view, def, x + width / 2, y + height / 2))
                {
                    let shift = (x - plot.x).abs().max((y - plot.y).abs());
                    return Some(((cost(p, narrows(p)), shift), p));
                }
            }
            None
        };
        // A quarter turn may release the road without moving the foundation.
        // Only survey a second orientation for an already compromised site.
        let rotated = if turn {
            search(plot.height, plot.width, 0)
        } else {
            None
        };
        if let Some(((0, 0), p)) = rotated {
            return Some(p);
        }
        search(plot.width, plot.height, 1)
            .into_iter()
            .chain(rotated)
            .min_by_key(|&(key, _)| key)
            .map(|(_, p)| p)
            .or_else(|| (!hard).then_some(plot))
    }
}
