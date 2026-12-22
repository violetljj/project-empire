//! What the HUD's civilisation ledger needs besides `DesktopHudMechanics` (main agent): the local
//! civilisation's mechanic rules (bonuses, rank names, solar phases, recipes), where each building or
//! unit the mechanics name stands so a row can jump the camera to it, and the display names of the
//! units those rows mention. Only the local seat's own entities are placed.
mod settlement;
pub(super) use settlement::Settlement;
use std::collections::BTreeMap;
use std::sync::Arc;

use empire_contracts::generated::{
    CivMechanics, CivilizationDef, DesktopHudMechanics, DesktopHudStateInfluenceAnchorState as Anchor,
};
use empire_sim::engine::PlayerView;

#[derive(Clone, Debug)]
pub(super) struct Realm {
    civilization: Option<Arc<CivilizationDef>>,
    pub(super) settlement: Option<Settlement>,
    /// Entity id → its tile position, for the mechanic rows that name a building or a unit.
    places: BTreeMap<u32, [f32; 2]>,
}

impl Realm {
    pub(super) fn new(
        frame: &crate::runner::WorldView,
        view: &PlayerView,
        selected: &[u32],
    ) -> Self {
        let mut ids = Vec::new();
        if let Some(m) = &frame.mechanics {
            ids.extend(m.officials.iter().flatten().map(|o| o.entity_id));
            ids.extend(m.temples.iter().flatten().map(|t| t.entity_id));
            ids.extend(m.captives.iter().flatten().filter_map(|c| c.target_entity_id));
            ids.extend(m.districts.iter().flatten().map(|d| d.entity_id));
            ids.extend(m.rails.iter().flatten().map(|r| r.building_id));
            ids.extend(m.networks.iter().flatten().filter_map(|n| n.entity_ids.first().copied()));
            ids.extend(m.veterans.iter().flatten().map(|v| v.entity_id));
            if let Some(chain) = &m.chain {
                ids.extend(chain.foundries.iter().map(|f| f.entity_id));
            }
        }
        ids.sort_unstable();
        ids.dedup();
        let places = view
            .own_entities
            .iter()
            .filter(|e| ids.binary_search(&e.id).is_ok())
            .map(|e| (e.id, [e.x as f32 / 1000.0, e.y as f32 / 1000.0]))
            .collect();
        Self {
            civilization: frame.local_civilization.clone(),
            settlement: Settlement::new(frame, view, selected),
            places,
        }
    }

    pub(super) fn rules(&self) -> Option<&CivMechanics> {
        self.civilization.as_ref()?.mechanics.as_ref()
    }

    pub(super) fn anchor_state(&self, view: &PlayerView) -> Option<Anchor> {
        let rule = self.rules()?.influence.as_ref()?;
        let mut state = Anchor::Missing;
        for entity in &view.own_entities {
            if entity.hp <= 0 || !rule.anchors.iter().any(|a| a.building_def_id == entity.def_id) {
                continue;
            }
            if entity.is_complete {
                return Some(Anchor::Ready);
            }
            state = Anchor::Building;
        }
        Some(state)
    }

    pub(super) fn places(&self) -> &BTreeMap<u32, [f32; 2]> {
        &self.places
    }

    /// The units a mercenary offer brings, named so the ledger can list them.
    pub(super) fn unit_names(&self, mechanics: Option<&DesktopHudMechanics>, view: &PlayerView, names: &mut BTreeMap<String, String>) {
        let offers = mechanics.and_then(|m| m.mercenary.as_ref()).map(|m| m.offers.as_slice()).unwrap_or_default();
        for unit in offers.iter().flat_map(|offer| &offer.units) {
            if let Some(def) = view.resolved_defs.get(&unit.unit_def_id) {
                names.entry(unit.unit_def_id.clone()).or_insert_with(|| def.display_name.clone());
            }
        }
        if let Some(rules) = self.rules() {
            let recipes = rules.refit.iter().flat_map(|r| &r.recipes).flat_map(|r| [&r.from_def_id, &r.to_def_id]);
            // Describe the live alternatives, not every possible age or
            // guessed rewards. Once the choice is made no extra names travel.
            let pending = mechanics.and_then(|m| m.pending_age_branch.as_ref());
            let unlocks = rules.age_branch.iter().flat_map(|r| &r.transitions)
                .filter(|stage| pending.is_some_and(|p| p.target_age == stage.target_age))
                .flat_map(|stage| &stage.choices)
                .flat_map(|choice| &choice.unlock_entity_def_ids);
            let hunters = rules.capture.iter().flat_map(|c| &c.captor_def_ids);
            for id in recipes.chain(rules.fame.as_ref().map(|f| &f.hero_def_id)).chain(unlocks).chain(hunters) {
                if let Some(def) = view.resolved_defs.get(id) {
                    names.entry(id.clone()).or_insert_with(|| def.display_name.clone());
                }
            }
        }
    }
}
