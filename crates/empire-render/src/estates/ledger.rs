//! Credit a delivery once, as in empire_sim::mechanics::estate::delivery.
//! Only the final snapped site and the local seat's finished buildings enter
//! the comparison. A proposed manor cannot grant a second bonus to a farm.
use bevy::prelude::IVec2;
use empire_client_core::BuildPreview;
use empire_contracts::generated::EstateMechanic;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Role {
    Manor,
    Farm,
    Collector,
}

pub(super) fn role(estate: &EstateMechanic, def: &str) -> Option<Role> {
    if estate.manor_def_id == def {
        Some(Role::Manor)
    } else if estate.beneficiary_def_ids.iter().any(|s| s == def) {
        Some(Role::Farm)
    } else if estate
        .tithe
        .as_ref()
        .is_some_and(|t| t.collector_def_id == def)
    {
        // A manor collecting its own tithe already matched Manor above.
        Some(Role::Collector)
    } else {
        None
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Focus {
    Selection,
    Preview(Role, IVec2),
}

pub(super) fn focus(
    rules: Option<&EstateMechanic>,
    pending: Option<&str>,
    sites: &[BuildPreview],
    selected: &[u32],
) -> Option<Focus> {
    let estate = rules?;
    let Some(def) = pending else {
        return (!selected.is_empty()).then_some(Focus::Selection);
    };
    let [preview] = sites else { return None };
    if preview.issue.is_some() {
        return None;
    }
    let site = preview.site;
    let center = site.tile * 1000 + site.size * 500;
    Some(Focus::Preview(
        role(estate, def)?,
        IVec2::new(center.x, center.y),
    ))
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) struct Plot {
    pub id: u32,
    pub at: IVec2,
}

fn distance(a: IVec2, b: IVec2) -> i64 {
    (i64::from(a.x) - i64::from(b.x)).pow(2) + (i64::from(a.y) - i64::from(b.y)).pow(2)
}

fn nearest(sites: &[Plot], at: IVec2, limit: i64) -> Option<Plot> {
    sites
        .iter()
        .map(|m| (distance(m.at, at), *m))
        .filter(|(d, _)| *d <= limit)
        .min_by_key(|(d, m)| (*d, m.id))
        .map(|(_, m)| m)
}

#[derive(Default)]
pub(super) struct Ledger {
    stamp: Option<(u32, i32)>,
    manors: Vec<Plot>,
    fields: Vec<Plot>,
    collectors: Vec<Plot>,
    limit: i64,
    focus: Option<Focus>,
    selection: Vec<u32>,
    pub rings: Vec<IVec2>,
    pub bright: Vec<IVec2>,
    pub overlap: Vec<IVec2>,
    pub link: Option<(IVec2, IVec2)>,
    /// Manor to separate collector, always measured from the manor, never the farm.
    pub tithe_link: Option<(IVec2, IVec2)>,
}

impl Ledger {
    // Refresh from the already viewer-filtered snapshot only while a
    // relevant tool/selection is active. Moving the cursor between frames
    // need not touch hundreds of unrelated troops or resource nodes.
    pub(super) fn survey(
        &mut self,
        stamp: (u32, i32),
        radius_tiles: i32,
        sites: impl Iterator<Item = (Role, Plot)>,
    ) {
        if self.stamp == Some(stamp) {
            return;
        }
        self.stamp = Some(stamp);
        self.focus = None;
        self.limit = (i64::from(radius_tiles) * 1000).pow(2);
        self.manors.clear();
        self.fields.clear();
        self.collectors.clear();
        for (role, plot) in sites {
            match role {
                Role::Manor => self.manors.push(plot),
                Role::Farm => self.fields.push(plot),
                Role::Collector => self.collectors.push(plot),
            }
        }
    }

    fn trace_tithe(&mut self, manor: IVec2) {
        self.tithe_link = nearest(&self.collectors, manor, self.limit).map(|c| (manor, c.at));
    }

    fn trace(&mut self, at: IVec2, manor: Plot, single: bool) {
        if !self.rings.contains(&manor.at) {
            self.rings.push(manor.at);
        }
        self.bright.push(at);
        if single {
            self.link = Some((at, manor.at));
        }
    }

    pub(super) fn project(&mut self, focus: Option<Focus>, ids: &[u32]) {
        let ids = if focus == Some(Focus::Selection) {
            ids
        } else {
            &[]
        };
        if self.focus == focus && self.selection == ids && focus.is_some() {
            return;
        }
        self.focus = focus;
        self.selection.clear();
        self.selection.extend_from_slice(ids);
        self.rings.clear();
        self.bright.clear();
        self.overlap.clear();
        self.link = None;
        self.tithe_link = None;
        match focus {
            None => {}
            Some(Focus::Preview(role @ (Role::Manor | Role::Collector), at)) => {
                self.rings.push(at);
                let (targets, existing) = if role == Role::Manor {
                    self.trace_tithe(at);
                    (&self.fields, &self.manors)
                } else {
                    (&self.manors, &self.collectors)
                };
                for target in targets {
                    if distance(at, target.at) > self.limit {
                        continue;
                    }
                    if nearest(existing, target.at, self.limit).is_some() {
                        self.overlap.push(target.at);
                    } else {
                        self.bright.push(target.at);
                    }
                }
            }
            Some(Focus::Preview(Role::Farm, at)) => {
                if let Some(manor) = nearest(&self.manors, at, self.limit) {
                    self.trace(at, manor, true);
                }
            }
            Some(Focus::Selection) => {
                let selected = |p: Plot| ids.binary_search(&p.id).is_ok();
                if ids.len() == 1
                    && let Some(c) = self.collectors.iter().find(|c| selected(**c))
                {
                    self.rings.push(c.at);
                    for manor in &self.manors {
                        if nearest(&self.collectors, manor.at, self.limit).is_some_and(selected) {
                            self.bright.push(manor.at);
                        }
                    }
                    return;
                }
                self.rings
                    .extend(self.manors.iter().filter(|m| selected(**m)).map(|m| m.at));
                let show_manors = !self.rings.is_empty();
                for i in 0..self.fields.len() {
                    let farm = self.fields[i];
                    if !show_manors && !selected(farm) {
                        continue;
                    }
                    let Some(manor) = nearest(&self.manors, farm.at, self.limit) else {
                        continue;
                    };
                    if selected(farm) {
                        self.trace(farm.at, manor, ids.len() == 1);
                    } else if selected(manor) {
                        self.bright.push(farm.at);
                    }
                }
                if ids.len() == 1
                    && let Some(&manor) = self.rings.first()
                {
                    self.trace_tithe(manor);
                }
            }
        }
    }
}

pub(super) fn usable(owner: i32, viewer: i32, hp: i32, complete: bool) -> bool {
    owner == viewer && hp > 0 && complete
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::generated::{EstateMechanicTithe, ResourceType};
    use empire_host::input::placement::{BuildIssue, Site};

    fn at(x: i32) -> IVec2 {
        IVec2::new(x, 3000)
    }

    fn manor(id: u32, x: i32) -> (Role, Plot) {
        (Role::Manor, Plot { id, at: at(x) })
    }

    fn farm(id: u32, x: i32) -> (Role, Plot) {
        (Role::Farm, Plot { id, at: at(x) })
    }

    fn collector(id: u32, x: i32) -> (Role, Plot) {
        (Role::Collector, Plot { id, at: at(x) })
    }

    #[test]
    fn only_a_separate_tithe_building_can_act_as_collector() {
        let mut estate = EstateMechanic {
            manor_def_id: "villa".into(),
            beneficiary_def_ids: vec!["grove".into()],
            radius_tiles: 6,
            gather_bonus_bps: 2500,
            tithe: None,
        };
        assert_eq!(role(&estate, "abbey"), None);
        estate.tithe = Some(EstateMechanicTithe {
            collector_def_id: "abbey".into(),
            source_resource: ResourceType::Food,
            target_resource: ResourceType::Gold,
            share_bps: 800,
        });
        assert_eq!(role(&estate, "abbey"), Some(Role::Collector));
        estate.manor_def_id = "abbey".into();
        assert_eq!(role(&estate, "abbey"), Some(Role::Manor));
    }

    #[test]
    fn collector_credits_the_nearest_manor_chain_once_and_clears_old_links() {
        let mut l = Ledger::default();
        let plots = [
            collector(13, 3000),
            manor(5, 9000),
            farm(9, 6000),
            manor(4, 21000),
            manor(3, 21001),
        ];
        l.survey((1, 0), 6, plots.into_iter());
        l.project(Some(Focus::Preview(Role::Collector, at(15000))), &[]);
        assert_eq!(l.rings, [at(15000)]);
        assert_eq!(l.bright, [at(21000)]);
        assert_eq!(l.overlap, [at(9000)]);
        l.survey((2, 0), 6, plots.into_iter().chain([collector(8, 15000)]));
        // Both collectors are 6 tiles from the manor. The lower ID wins
        // even though the farm is closer to the other collector.
        for id in [5, 9] {
            l.project(Some(Focus::Selection), &[id]);
            assert_eq!(l.tithe_link, Some((at(9000), at(15000))));
        }
        assert_eq!(l.link, Some((at(6000), at(9000))));
        l.project(Some(Focus::Selection), &[8]);
        assert_eq!(l.bright, [at(9000), at(21000)]);
        assert!(l.tithe_link.is_none() && l.link.is_none() && l.overlap.is_empty());
        l.project(Some(Focus::Selection), &[13]);
        assert!(l.bright.is_empty());
        let draft = Some(Focus::Preview(Role::Manor, at(18000)));
        l.project(draft, &[]);
        assert_eq!(l.tithe_link, Some((at(18000), at(15000))));
        l.survey((3, 0), 6, plots.into_iter());
        l.project(draft, &[]);
        assert!(l.tithe_link.is_none());
    }

    #[test]
    fn preview_uses_snapped_footprint_and_excludes_blocked_cancelled_and_unsupported() {
        let estate = EstateMechanic {
            manor_def_id: "villa".into(),
            beneficiary_def_ids: vec!["grove".into()],
            radius_tiles: 5,
            gather_bonus_bps: 300,
            tithe: None,
        };
        let mut candidate = BuildPreview {
            site: Site::new(IVec2::new(3, 2), IVec2::new(3, 2)),
            issue: None,
        };
        let rules = Some(&estate);
        let draft = focus(rules, Some("villa"), &[candidate], &[1]);
        assert_eq!(draft, Some(Focus::Preview(Role::Manor, at(4500))));
        assert_eq!(focus(None, Some("villa"), &[candidate], &[1]), None);
        assert_eq!(focus(rules, Some("house"), &[candidate], &[1]), None);
        candidate.issue = Some(BuildIssue::Blocked);
        assert_eq!(focus(rules, Some("villa"), &[candidate], &[1]), None);
        let mut l = Ledger::default();
        l.project(draft, &[]);
        assert_eq!(l.rings, [at(4500)]);
        l.project(focus(rules, None, &[], &[]), &[]);
        assert!(l.rings.is_empty() && l.bright.is_empty() && l.link.is_none());
    }

    #[test]
    fn only_new_coverage_is_bright_and_owner_changes_do_not_stack() {
        let mut l = Ledger::default();
        let plots = [
            manor(2, 3000),
            farm(3, 9000),
            farm(4, 15000),
            farm(5, 15001),
        ];
        l.survey((10, 0), 6, plots.into_iter());
        l.project(Some(Focus::Preview(Role::Manor, at(9000))), &[]);
        assert_eq!(l.bright, [at(15000)]);
        assert_eq!(l.overlap, [at(9000)]);
        // The pointer moved in this tick. Reuse the index without reading the seat again.
        l.survey(
            (10, 0),
            6,
            std::iter::from_fn(|| panic!("same snapshot rescanned")),
        );
        l.project(Some(Focus::Preview(Role::Farm, at(9001))), &[]);
        assert!(l.link.is_none() && l.rings.is_empty());
        l.survey((11, 0), 6, plots.into_iter().chain([manor(6, 11000)]));
        l.project(Some(Focus::Selection), &[2]);
        assert!(l.bright.is_empty());
        l.project(Some(Focus::Selection), &[2, 6]);
        assert_eq!(l.bright, [at(9000), at(15000), at(15001)]);
    }

    #[test]
    fn both_directions_choose_lowest_id_on_a_tie_and_ignore_wrong_or_unfinished_sites() {
        assert!(!usable(1, 0, 100, true));
        assert!(!usable(0, 0, 0, true));
        assert!(!usable(0, 0, 100, false));
        assert!(usable(0, 0, 1, true));
        let mut l = Ledger::default();
        l.survey(
            (3, 0),
            6,
            [manor(8, 3000), manor(1, 15000), farm(6, 9000)].into_iter(),
        );
        for mode in [Focus::Preview(Role::Farm, at(9000)), Focus::Selection] {
            l.project(Some(mode), &[6]);
            assert_eq!(l.link, Some((at(9000), at(15000))));
            assert_eq!(l.rings, [at(15000)]);
        }
        l.project(Some(Focus::Selection), &[8]);
        assert!(l.bright.is_empty());
        l.project(Some(Focus::Selection), &[1]);
        assert_eq!(l.bright, [at(9000)]);
    }
}
