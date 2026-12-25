use std::collections::{BTreeSet, VecDeque};

use empire_contracts::generated::{DiplomaticStance, EntityKind};
use empire_sim::economy::{can_gather_resource, is_trade_post, resource_name};

use super::frame::{Actor, Frame};

const GAIA: i32 = -1;

#[derive(Clone, Copy, PartialEq)]
pub(super) enum Action {
    Trade,
    Escort,
    Repair,
    Garrison,
    Work(Work),
    Prayer(Prayer),
    Attack,
    Move,
}

#[derive(Clone, Copy, PartialEq)]
pub(super) enum Work {
    Build,
    Gather,
    Deposit,
}

#[derive(Clone, Copy, PartialEq)]
pub(super) enum Prayer {
    Heal,
    Relic,
    Convert,
}

pub(super) struct Target<'a> {
    actor: Actor<'a>,
    local: i32,
    pub(super) outward: DiplomaticStance,
    mutual: bool,
    region_blocker: bool,
}

impl<'a> Target<'a> {
    pub(super) fn new(actor: Actor<'a>, frame: &Frame<'_>) -> Self {
        let local = frame.local_id();
        let owner = actor.view.owner_id;
        let outward = frame.stance(local, owner);
        Self {
            actor,
            local,
            outward,
            region_blocker: frame.view.region_blockers.contains(&actor.view.id),
            mutual: outward == DiplomaticStance::Ally
                && frame.stance(owner, local) == DiplomaticStance::Ally,
        }
    }

    pub(super) fn allows(&self, action: Action, unit: Actor<'_>) -> bool {
        let actor = self.actor;
        match action {
            Action::Trade => actor.complete() && unit.tags("trade") && self.market(),
            Action::Escort => {
                self.mutual
                    && actor.kind() == EntityKind::Unit
                    && actor.tags("trade")
                    && unit.tags("military")
                    && unit.view.id != actor.view.id
                    && !unit.mounted()
                    && unit.def.is_some_and(|def| {
                        def.locomotion.is_some()
                            && def
                                .combat
                                .as_ref()
                                .is_some_and(|combat| !combat.weapons.is_empty())
                    })
            }
            Action::Repair => {
                actor.complete()
                    && self.mutual
                    && actor.damaged()
                    && (actor.kind() == EntityKind::Building || actor.tags("siege"))
                    && unit.tags("villager")
            }
            Action::Garrison => can_board(unit, actor),
            Action::Work(action) => economic(unit, actor) == Some(action),
            Action::Prayer(action) => monk(unit, self) == Some(action),
            Action::Attack | Action::Move => true,
        }
    }

    fn market(&self) -> bool {
        let actor = self.actor;
        let Some(def) = actor.def else {
            return false;
        };
        match actor.view.owner_id {
            GAIA => is_trade_post(def),
            owner if owner == self.local => {
                is_trade_post(def)
                    || def
                        .building_aura
                        .as_ref()
                        .is_some_and(|aura| aura.is_domestic_trade_hub == Some(true))
            }
            _ => self.mutual && actor.tags("market"),
        }
    }

    pub(super) fn threatening(&self) -> bool {
        self.actor.view.owner_id == GAIA
            && (self.region_blocker || self.actor.tags("predator") || self.actor.enraged())
    }

    fn attackable(&self) -> bool {
        self.actor.view.owner_id >= 0 && self.outward != DiplomaticStance::Ally
    }

    pub(super) fn choose(&self, units: &[Actor<'_>], shift: bool, preview: bool) -> Action {
        let can = |action| units.iter().any(|unit| self.allows(action, *unit));
        if self.threatening() && !preview {
            return Action::Attack;
        }
        let civic = if preview {
            [Action::Trade, Action::Escort]
        } else {
            [Action::Escort, Action::Trade]
        };
        if let Some(action) = civic.into_iter().find(|&action| can(action)) {
            return action;
        }
        if shift {
            if can(Action::Repair) {
                return Action::Repair;
            }
            if can(Action::Work(Work::Deposit)) {
                return Action::Work(Work::Deposit);
            }
        }
        for action in [Action::Garrison, Action::Repair] {
            if can(action) {
                return action;
            }
        }
        if self.threatening() {
            return Action::Attack;
        }
        if let Some(work) = units.iter().find_map(|unit| economic(*unit, self.actor)) {
            return Action::Work(work);
        }
        if let Some(prayer) = units.iter().find_map(|unit| {
            monk(*unit, self).filter(|prayer| preview || *prayer != Prayer::Convert)
        }) {
            return Action::Prayer(prayer);
        }
        if self.attackable() {
            Action::Attack
        } else {
            Action::Move
        }
    }
}

pub(super) fn economic(unit: Actor<'_>, target: Actor<'_>) -> Option<Work> {
    let boat = unit.tags("fishing_boat");
    let villager = unit.tags("villager");
    let specialist = !boat && !villager;
    if specialist && unit.def?.gatherer.is_none() {
        return None;
    }
    let own = unit.view.owner_id == target.view.owner_id;
    let building = target.kind() == EntityKind::Building;
    if !target.complete() {
        return (villager && !boat && own && building).then_some(Work::Build);
    }
    let def = target.def?;
    if let Some(node) = &def.resource_node
        && target.has_resources()
        && if boat {
            target.tags("fish")
        } else if specialist {
            // A dedicated gatherer is not a builder. Only offer nodes
            // with a positive rate; the simulation still validates orders.
            let worker = unit.def?;
            can_gather_resource(worker, def)
                && worker
                    .gatherer
                    .as_ref()?
                    .gather_per_tick_milli
                    .get(resource_name(node.resource_type))
                    .is_some_and(|rate| *rate > 0)
        } else {
            !target.tags("deep_fish")
        }
    {
        return Some(Work::Gather);
    }
    let cargo = unit.carrying()?;
    (own && building
        && (!boat || target.tags("dock"))
        && def
            .drop_off_resources
            .as_ref()
            .is_some_and(|resources| resources.contains(&cargo)))
    .then_some(Work::Deposit)
}

pub(super) fn monk(unit: Actor<'_>, target: &Target<'_>) -> Option<Prayer> {
    let actor = target.actor;
    let monk = unit.tags("monk");
    if unit.view.id == actor.view.id || (!monk && !unit.tags("healer")) {
        return None;
    }
    let foot_unit = actor.kind() == EntityKind::Unit && !actor.tags("siege");
    if actor.view.owner_id == unit.view.owner_id
        && foot_unit
        && actor.damaged()
        && !actor.tags("ship")
    {
        Some(Prayer::Heal)
    } else if monk && actor.view.owner_id == GAIA && actor.tags("relic") {
        Some(Prayer::Relic)
    } else if monk && target.outward == DiplomaticStance::Enemy && foot_unit && !actor.tags("king")
    {
        Some(Prayer::Convert)
    } else {
        None
    }
}

pub(super) fn can_board(unit: Actor<'_>, target: Actor<'_>) -> bool {
    let Some(carrier) = target.def.and_then(|def| def.garrison.as_ref()) else {
        return false;
    };
    target.complete()
        && matches!(target.kind(), EntityKind::Unit | EntityKind::Building)
        && unit.view.owner_id == target.view.owner_id
        && unit.view.id != target.view.id
        && unit.passengers() == 0
        && !unit.mounted()
        && !unit.tags("ship")
        && (!target.tags("wall")
            || (unit.tags("archer")
                && !unit.tags("cavalry")
                && !unit.tags("camel")
                && !unit.tags("siege")))
        && carrier.allowed_tags.iter().any(|tag| unit.tags(tag))
}

pub(super) fn free_seats(target: Actor<'_>) -> i32 {
    target
        .def
        .and_then(|def| def.garrison.as_ref())
        .map_or(0, |carrier| {
            let extra = target
                .def
                .and_then(|def| def.footprint.variable_span.as_ref())
                .map_or(0, |span| {
                    let now = target.shape();
                    let base = &target.def.expect("span belongs to definition").footprint;
                    if (now.width_tiles, now.height_tiles)
                        == (base.tiles_x.unwrap_or(1), base.tiles_y.unwrap_or(1))
                    {
                        0
                    } else {
                        (now.width_tiles.max(now.height_tiles) - 1) * span.extra_garrison_per_tile
                    }
                });
            (carrier.capacity + extra - target.passengers()).max(0)
        })
}

pub(super) fn adjacent_wall_seats(frame: &Frame<'_>, target: Actor<'_>) -> bool {
    let cell = |unit: Actor<'_>| (unit.view.x.div_euclid(1_000), unit.view.y.div_euclid(1_000));
    let start = cell(target);
    let walls: std::collections::BTreeMap<_, _> = frame
        .actors()
        .filter(|actor| {
            actor.view.owner_id == target.view.owner_id
                && actor.live()
                && actor.complete()
                && actor.tags("wall")
                && actor.def.is_some_and(|def| def.garrison.is_some())
        })
        .map(|actor| (cell(actor), free_seats(actor) > 0))
        .collect();
    let mut seen = BTreeSet::from([start]);
    let mut queue = VecDeque::from([start]);
    while let Some((x, y)) = queue.pop_front() {
        for (nx, ny) in [(x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)] {
            if (nx - start.0).abs() + (ny - start.1).abs() <= 10 && seen.insert((nx, ny)) {
                match walls.get(&(nx, ny)) {
                    Some(true) => return true,
                    Some(false) => queue.push_back((nx, ny)),
                    None => {}
                }
            }
        }
    }
    false
}
