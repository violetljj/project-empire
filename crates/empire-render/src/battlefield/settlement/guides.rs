//! The last choice before committing a footprint: can the player keep a
//! crossing? Use the live frontage solver, not an extra adjacency rule.
//! A caution is never a placement veto or a promise of pathfinding.
use super::lofts::{self, Portal};
use super::{Fronts, Lot, Plot, SurveyPlot, order_street};
use crate::actors::{ActorMark, v2_exists};
use crate::battlefield::{bridges, ground_height};
use crate::marks::PlacementGizmos;
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation};
use empire_contracts::map::MapDocument;

#[derive(PartialEq, Clone, Copy)]
struct Site {
    tile: IVec2,
    size: IVec2,
    owner: i32,
    store: bool,
}

impl Site {
    fn centre(self) -> Vec2 {
        self.tile.as_vec2() + 0.5 * self.size.as_vec2()
    }

    fn covers(self, p: IVec2) -> bool {
        p.cmpge(self.tile).all() && p.cmplt(self.tile + self.size).all()
    }

    fn read(runtime: &HostRuntime, input: &InputPresentation) -> Option<Self> {
        let [preview] = input.placement_sites() else {
            return None;
        };
        if preview.issue.is_some() {
            return None;
        }
        let (tile, size) = (preview.site.tile, preview.site.size);
        Some(Self {
            tile: IVec2::new(tile.x, tile.y),
            size: IVec2::new(size.x, size.y),
            store: input.placement_def_id()? == "granary",
            owner: runtime
                .sample_view()
                .current
                .player_view
                .as_ref()?
                .player_id,
        })
    }
}

#[derive(Default)]
pub(in crate::battlefield) struct Plan {
    site: Option<Site>,
    new: Vec<Portal>,
    lost: Vec<Portal>,
    mouths: Vec<(IVec2, IVec2)>,
}

impl Plan {
    fn survey(&mut self, site: Site, map: &MapDocument, doors: &[Portal]) {
        self.site = Some(site);
        self.new.clear();
        self.lost.clear();
        self.mouths.clear();
        self.mouths.extend(
            map.bridges
                .iter()
                .flatten()
                .flat_map(bridges::mouths)
                .filter(|&(p, _)| site.covers(p)),
        );
        if !doors.is_empty() {
            // The authorized tile bounds, even if no model is available.
            let footprint = Plot {
                id: u32::MAX,
                role: String::new(),
                owner: site.owner,
                half: site.size.as_vec2() * 0.5,
                passage: false,
                auto_front: false,
                ward: false,
                paving: super::Paving::Common,
            };
            let c = site.centre();
            let at = Transform::from_xyz(c.x, 0., c.y);
            let lot = Lot::new(Entity::PLACEHOLDER, &footprint, &at, false);
            self.lost.extend(
                doors
                    .iter()
                    .copied()
                    .filter(|p| p.owner == site.owner && p.interrupted(lot)),
            );
        }
    }
}

fn nearby_store(site: Site, l: Lot) -> bool {
    if !l.plot.ward || l.plot.owner != site.owner || !l.complete || l.plot.role != "granary" {
        return false;
    }
    let offset = (l.centre - site.centre()).abs();
    offset.min_element() < 0.026 && (2.975..=5.025).contains(&offset.max_element())
}

fn forecast(map: &MapDocument, lots: &mut [Lot], fixed: &[(Vec2, f32)], out: &mut Vec<Portal>) {
    order_street(lots);
    lofts::align(map, lots, fixed, |_, _| {});
    let Some(&planned) = lots.iter().find(|l| l.plot.id == u32::MAX) else {
        return;
    };
    for &l in lots.iter() {
        if !l.plot.ward || l.plot.role != "granary" || l.plot.id == planned.plot.id {
            continue;
        }
        if let Some((gap, frame)) = lofts::joins(map, lots, planned, l, fixed) {
            out.push(Portal {
                centre: frame.translation.xz(),
                front: planned.front,
                owner: planned.plot.owner,
                gap,
            });
        }
    }
}

pub(in crate::battlefield) fn draw_guides(
    field: Option<Res<BattlefieldMap>>,
    (runtime, input): (Option<Res<HostRuntime>>, Option<Res<InputPresentation>>),
    fronts: Res<Fronts>,
    plots: Query<SurveyPlot>,
    fixed: Query<(&ActorMark, &Transform), Without<Plot>>,
    mut plan: Local<Plan>,
    (mut ink, mut notes): (Gizmos<PlacementGizmos>, ResMut<crate::survey::Notes>),
) {
    let (Some(field), Some(runtime), Some(input)) = (field, runtime, input) else {
        return;
    };
    let Some(site) = Site::read(&runtime, &input) else {
        plan.site = None;
        return;
    };
    let map = &field.document;
    if plan.site != Some(site) || field.is_changed() || fronts.is_changed() {
        plan.survey(site, map, &fronts.lofts.doors);
        if site.store
            && plots
                .iter()
                .any(|(e, p, t, b, _)| nearby_store(site, Lot::new(e, p, t, !b)))
        {
            // The supporting warehouse is an actual ward kit. Try a copy
            // only, so moving/cancelling never rotates or builds anything.
            let mut proposed = Plot::new("granary", site.owner, u32::MAX, 1.);
            proposed.ward = true;
            proposed.auto_front = true;
            let at = site.centre();
            let base = Transform::from_xyz(at.x, 0., at.y)
                .with_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2));
            let mut lots: Vec<_> = plots
                .iter()
                .map(|(e, p, t, b, _)| Lot::new(e, p, t, !b))
                .collect();
            lots.push(Lot::new(Entity::PLACEHOLDER, &proposed, &base, true));
            let obstacles: Vec<_> = fixed
                .iter()
                .filter(|(m, _)| !m.unit && !m.building)
                .map(|(m, t)| (t.translation.xz(), m.radius.max(0.32)))
                .collect();
            forecast(map, &mut lots, &obstacles, &mut plan.new);
            plan.new
                .retain(|p| v2_exists(&format!("patina/assets/models/cross-{}.glb", p.gap)));
        }
        debug!(target:"empire_client::render::battlefield",
            "plan: {:?} at {} opens={} interrupts={} bridge_tiles={}",
            input.placement_def_id(), site.tile, plan.new.len(), plan.lost.len(), plan.mouths.len());
    }
    notes.spans = plan.new.len();
    notes.interrupted = plan.lost.len();
    notes.exit_cells = plan.mouths.len();
    let at = |p: Vec2| Vec3::new(p.x, ground_height(map, p.x, p.y) + 0.08, p.y);
    let jade = Color::srgb(0.46, 0.98, 0.89);
    let amber = Color::srgb(1., 0.67, 0.23);
    for p in &plan.new {
        // Vault above, two outward chevrons on the street below.
        let half = p.front.perp() * (p.gap as f32 * 0.5);
        let sill = at(p.centre);
        let spring = Vec3::Y * 0.74;
        let span = Vec3::new(half.x, 0., half.y);
        let arc = (0..=12).map(|i| {
            let angle = std::f32::consts::PI * i as f32 / 12.;
            sill + spring + span * angle.cos() + Vec3::Y * (0.51 * angle.sin())
        });
        ink.linestrip(
            [sill + span].into_iter().chain(arc).chain([sill - span]),
            jade,
        );
        for dir in [p.front, -p.front] {
            let side = dir.perp() * 0.26;
            let tail = p.centre + dir * 0.64;
            ink.linestrip([tail - side, p.centre + dir, tail + side].map(at), jade);
        }
    }
    // Two transverse bars across an existing crossing, not the red cross
    // reserved for denied sites. At a bridge mark only the affected lanes.
    for p in &plan.lost {
        let side = p.front.perp() * (p.gap as f32 * 0.45);
        for d in [-0.13, 0.13] {
            let c = p.centre + p.front * d;
            ink.line(at(c - side), at(c + side), amber);
        }
    }
    for &(cell, exit) in &plan.mouths {
        let dir = exit.as_vec2();
        let side = dir.perp() * 0.45;
        for d in [0.15, 0.36] {
            let c = cell.as_vec2() + 0.5 - dir * d;
            ink.line(at(c - side), at(c + side), amber);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::tests::valley;
    use super::*;
    use empire_contracts::map::{MapBridge, MapBridgeStyle};

    #[test]
    fn a_legal_plot_can_close_a_passage_without_a_build_veto() {
        let mut plan = Plan::default();
        let site = Site {
            tile: IVec2::new(5, 5),
            size: IVec2::splat(2),
            owner: 2,
            store: false,
        };
        let p = Portal {
            centre: Vec2::splat(6.),
            front: Vec2::Y,
            owner: 2,
            gap: 2,
        };
        let map = valley();
        plan.survey(site, &map, &[p, Portal { owner: 0, ..p }]);
        assert_eq!(plan.lost.len(), 1);
        plan.survey(
            Site {
                tile: IVec2::new(5, 8),
                ..site
            },
            &map,
            &[p],
        );
        assert!(plan.lost.is_empty());
    }

    #[test]
    fn reversing_a_wide_bridge_keeps_the_same_exit_cells() {
        let mut map = valley();
        let mut plan = Plan::default();
        let site = Site {
            tile: IVec2::new(10, 6),
            size: IVec2::splat(2),
            owner: 1,
            store: false,
        };
        let mut bridge = MapBridge {
            id: "r".into(),
            style: MapBridgeStyle::Wood,
            width_tiles: 2,
            start_tile_x: 9,
            end_tile_x: 4,
            start_tile_y: 5,
            end_tile_y: 5,
            deck_height_offset: 0.2,
        };
        for _ in 0..2 {
            map.bridges = Some(vec![bridge.clone()]);
            plan.survey(site, &map, &[]);
            assert_eq!(plan.mouths, [(site.tile, IVec2::X)]);
            std::mem::swap(&mut bridge.start_tile_x, &mut bridge.end_tile_x);
        }
        bridge.start_tile_x = 10;
        bridge.end_tile_x = 10;
        bridge.end_tile_y = 2;
        map.bridges = Some(vec![bridge]);
        plan.survey(site, &map, &[]);
        assert_eq!(plan.mouths.len(), 2);
        assert!(plan.mouths.iter().all(|&(_, d)| d == IVec2::Y));
    }

    #[test]
    fn a_candidate_can_connect_both_sides_but_not_through_a_tree_or_to_an_unfinished_store() {
        let mut plots = [3, u32::MAX, 4].map(|id| Plot::new("granary", 1, id, 1.));
        for p in &mut plots {
            p.ward = true;
            p.auto_front = p.id == u32::MAX;
        }
        let lots = [0, 1, 2].map(|i| {
            let pos = Transform::from_xyz(4. + 4. * i as f32, 0., 6.).with_rotation(
                Quat::from_rotation_y(if i == 1 {
                    std::f32::consts::FRAC_PI_2
                } else {
                    0.
                }),
            );
            Lot::new(Entity::PLACEHOLDER, &plots[i], &pos, true)
        });
        let mut out = Vec::new();
        let map = valley();
        let mut ready = lots;
        forecast(&map, &mut ready, &[], &mut out);
        assert_eq!(out.len(), 2);
        assert_eq!(out[0].centre, Vec2::new(6., 6.));
        assert_eq!(out[1].centre, Vec2::new(10., 6.));
        let mut broken = lots;
        broken[2].complete = false;
        out.clear();
        forecast(&map, &mut broken, &[(Vec2::splat(6.), 0.42)], &mut out);
        assert!(out.is_empty());
    }
}
