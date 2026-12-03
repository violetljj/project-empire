use super::has_tag;
use super::{SightGrid, scout_memory::position};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::EntityDef;
use std::collections::BTreeSet;
use std::sync::Arc;

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
struct Interests(u8);

impl Interests {
    const FISH: u8 = 1;
    const ANIMALS: u8 = 2;
    const SACRED: u8 = 4;

    fn of(definition: &EntityDef) -> Self {
        let fish = u8::from(has_tag(definition, "fish")) * Self::FISH;
        let animals =
            u8::from(definition.wildlife_behavior.is_some() || has_tag(definition, "herdable"))
                * Self::ANIMALS;
        let sacred = u8::from(has_tag(definition, "relic") || has_tag(definition, "sacred_site"))
            * Self::SACRED;
        Self(fish | animals | sacred)
    }
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Deposit {
    #[serde(with = "crate::engine::save::arc")]
    report: Arc<VisibleEntityView>,
    interests: Interests,
}

#[derive(Default)]
pub struct ResourceObservations {
    reports: Vec<Arc<VisibleEntityView>>,
    fish: Vec<usize>,
    animals: Vec<usize>,
    sacred: Vec<usize>,
}

impl ResourceObservations {
    fn clear(&mut self) {
        self.reports.clear();
        self.fish.clear();
        self.animals.clear();
        self.sacred.clear();
    }

    fn push(&mut self, report: Arc<VisibleEntityView>, interests: Interests) {
        let index = self.reports.len();
        if interests.0 & Interests::FISH != 0 {
            self.fish.push(index);
        }
        if interests.0 & Interests::ANIMALS != 0 {
            self.animals.push(index);
        }
        if interests.0 & Interests::SACRED != 0 {
            self.sacred.push(index);
        }
        self.reports.push(report);
    }

    pub fn reports(&self) -> impl ExactSizeIterator<Item = &VisibleEntityView> {
        self.reports.iter().map(Arc::as_ref)
    }

    pub fn fish(&self) -> impl ExactSizeIterator<Item = &VisibleEntityView> {
        self.fish.iter().map(|&i| self.reports[i].as_ref())
    }

    pub fn animals(&self) -> impl ExactSizeIterator<Item = &VisibleEntityView> {
        self.animals.iter().map(|&i| self.reports[i].as_ref())
    }

    pub fn sacred(&self) -> impl ExactSizeIterator<Item = &VisibleEntityView> {
        self.sacred.iter().map(|&i| self.reports[i].as_ref())
    }
}

/// Keep only the last resource stock this seat could observe. Mobile animals
/// need live sight. Stationary deposits from a human's explored map can seed a
/// new seat on the first decision of an autopilot handoff.
#[derive(Default, serde::Deserialize, serde::Serialize)]
pub struct ResourceMemory {
    deposits: Vec<Deposit>,
    #[serde(skip)]
    next: Vec<Deposit>,
    #[serde(skip)]
    visible: ResourceObservations,
    initialized: bool,
}

impl ResourceMemory {
    pub(super) fn capture_save(&self) -> Self {
        Self {
            deposits: self.deposits.clone(),
            initialized: self.initialized,
            ..Self::default()
        }
    }

    pub fn observe(
        &mut self,
        view: &PlayerView,
        sight: &SightGrid,
        seed_on_handoff: bool,
    ) -> &ResourceObservations {
        let takeover = !self.initialized && seed_on_handoff;
        self.initialized = true;
        self.visible.clear();
        let mut next = std::mem::take(&mut self.next);
        let owned: BTreeSet<_> = view.own_entities.iter().map(|e| e.id).collect();
        let mut reports: Vec<_> = view.discovered_resources.iter().collect();
        if !reports.is_sorted_by_key(|r| r.id) {
            reports.sort_by_key(|r| r.id);
        }
        let mut old = self.deposits.drain(..).peekable();
        let retain =
            |old: Deposit, next: &mut Vec<Deposit>, observations: &mut ResourceObservations| {
                if !sight.sees(&position(&old.report)) && !owned.contains(&old.report.id) {
                    observations.push(Arc::clone(&old.report), old.interests);
                    next.push(old);
                }
            };
        for report in reports {
            while old.peek().is_some_and(|d| d.report.id < report.id) {
                let Some(previous) = old.next() else { break };
                retain(previous, &mut next, &mut self.visible);
            }
            let previous = if old.peek().is_some_and(|d| d.report.id == report.id) {
                old.next()
            } else {
                None
            };
            if owned.contains(&report.id) {
                continue;
            }
            let neutral = report.owner_id == -1;
            let visible = sight.sees(&position(report));
            if !takeover && neutral && !visible && report.resource_remaining.is_some() {
                if let Some(previous) = previous {
                    retain(previous, &mut next, &mut self.visible);
                }
                continue;
            }
            let def = view.resolved_defs.get(&report.def_id);
            let deposit = neutral && def.is_some_and(|d| d.resource_node.is_some());
            let stationary = deposit
                && def.is_some_and(|d| {
                    d.locomotion.is_none()
                        && d.wildlife_behavior.is_none()
                        && !has_tag(d, "herdable")
                        && !has_tag(d, "huntable")
                });
            if def.is_some_and(|d| d.wildlife_behavior.is_some()) && !visible
                || deposit
                    && (report.resource_remaining.unwrap_or(0) <= 0
                        || !visible && !(takeover && stationary))
            {
                if let Some(previous) = previous {
                    retain(previous, &mut next, &mut self.visible);
                }
                continue;
            }
            let interests = def.map_or(Interests(0), Interests::of);
            if stationary {
                let remembered = previous
                    .filter(|d| unchanged(&d.report, report))
                    .unwrap_or_else(|| Deposit {
                        report: Arc::new(report.clone()),
                        interests,
                    });
                self.visible
                    .push(Arc::clone(&remembered.report), remembered.interests);
                next.push(remembered);
            } else {
                next.extend(previous);
                self.visible.push(Arc::new(report.clone()), interests);
            }
        }
        for previous in old {
            retain(previous, &mut next, &mut self.visible);
        }
        self.next = std::mem::replace(&mut self.deposits, next);
        &self.visible
    }
}

fn unchanged(a: &VisibleEntityView, b: &VisibleEntityView) -> bool {
    a.def_id == b.def_id
        && a.owner_id == b.owner_id
        && a.x == b.x
        && a.y == b.y
        && a.hp == b.hp
        && a.max_hp == b.max_hp
        && a.action == b.action
        && a.resource_remaining == b.resource_remaining
        && a.is_complete == b.is_complete
        && (a.is_complete
            || a.construction_work_done == b.construction_work_done
                && a.construction_work_total == b.construction_work_total)
        && a.sacred_owner_id == b.sacred_owner_id
        && a.sacred_capture_progress == b.sacred_capture_progress
        && a.waystation_owner_id == b.waystation_owner_id
        && a.waystation_capture_progress == b.waystation_capture_progress
        && a.trade_cargo_resource == b.trade_cargo_resource
}
