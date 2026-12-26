use super::World;
use empire_contracts::generated::PlayerPowerBreakdown;
use std::collections::BTreeMap;
pub(super) fn overlord_theatre(
    w: &World,
    viewer: i32,
) -> Option<empire_contracts::generated::CampaignDirective> {
    use empire_contracts::generated::{
        CampaignDirective, CampaignDirectiveKind, EntityActionState,
    };
    let lord = w.players.get(&w.players.get(&viewer)?.overlord_id?)?;
    if let Some(directive) = &lord.campaign_directive {
        return Some(directive.clone());
    }
    // Endgame sectorTiles and campaignRetreatLossPct from the base pack's ENDGAME_RULES.
    let span = 8000;
    let cols = (w.map.width + 7) / 8;
    let mut sectors: BTreeMap<i32, i32> = BTreeMap::new();
    for e in w.entities.iter().filter(|e| {
        e.owner_id == lord.player_id
            && e.garrisoned_in_id.is_none()
            && w.is_visible(viewer, e.x / 1000, e.y / 1000)
            && w.get_def_for_entity(e).tags.iter().any(|t| t == "military")
    }) {
        let (x, y) = if let Some(t) = &e.attack_move_target {
            (t.x, t.y)
        } else if e.action == EntityActionState::Attacking {
            (e.x, e.y)
        } else {
            continue;
        };
        *sectors.entry(x / span + cols * (y / span)).or_default() += 1;
    }
    let (sector, _) = sectors
        .into_iter()
        .max_by_key(|&(sector, votes)| (votes, std::cmp::Reverse(sector)))?;
    Some(CampaignDirective {
        kind: CampaignDirectiveKind::SeizeHold,
        x: ((sector % cols) * span + span / 2).min(w.map.width * 1000 - 1),
        y: ((sector / cols) * span + span / 2).min(w.map.height * 1000 - 1),
        radius_tiles: 8,
        retreat_loss_pct: 35,
        avoid_castles: true,
        issued_tick: 0,
        initial_army_count: 0,
    })
}
impl World {
    /// Diplomatic resolution retains the complete terms. Only the displayed copy
    /// omits regions the recipient has never explored.
    pub fn visible_terms(
        &self,
        viewer: i32,
        mut offer: empire_contracts::generated::DiplomaticOffer,
    ) -> empire_contracts::generated::DiplomaticOffer {
        let (Some(map), Some(terms)) = (self.map.territory.as_ref(), offer.regional_terms.as_mut())
        else {
            return offer;
        };
        if viewer < 0 {
            return offer;
        }
        let known = |id: &str| {
            map.regions
                .iter()
                .find(|region| region.id == id)
                .is_some_and(|region| {
                    self.fog.grid(viewer)
                        [self.nav.index(region.capture_tile.x, region.capture_tile.y)]
                        != crate::rules::UNEXPLORED
                })
        };
        if let Some(ids) = &mut terms.cede_region_ids {
            ids.retain(|id| known(id));
            if ids.is_empty() {
                terms.cede_region_ids = None;
            }
        }
        if let Some(payments) = &mut terms.tribute_by_region {
            payments.retain(|payment| known(&payment.region_id));
            if payments.is_empty() {
                terms.tribute_by_region = None;
            }
        }
        if terms.cede_region_ids.is_none() && terms.tribute_by_region.is_none() {
            offer.regional_terms = None;
        }
        offer
    }

    pub fn render_visible(&self, viewer: i32, e: &super::Entity) -> bool {
        use empire_contracts::generated::{EntityActionState, EntityKind, RevealMode};
        if e.action == EntityActionState::Dead {
            return false;
        }
        if viewer == -1 {
            return true;
        }
        if !self.players.contains_key(&viewer)
            || (e.garrisoned_in_id.is_some() && e.mounted_on_wall_id.is_none())
        {
            return false;
        }
        if self.mutually_allied(viewer, e.owner_id) {
            return true;
        }
        if e.stealthed && !crate::combat::is_entity_visible(self, viewer, e) {
            return false;
        }
        let (x, y) = (e.x.div_euclid(1000), e.y.div_euclid(1000));
        if x < 0 || y < 0 || x >= self.map.width || y >= self.map.height {
            return false;
        }
        let f = self.fog.grid(viewer)[(y * self.map.width + x) as usize];
        if self.flags.reveal_mode == RevealMode::Visible || f == 2 {
            return true;
        }
        let d = self.get_def_for_entity(e);
        (f != 0 || self.flags.reveal_mode == RevealMode::Explored)
            && d.kind != EntityKind::Unit
            && (d.wildlife_behavior.is_none() || e.resource_felled)
    }
    pub fn is_visible(&self, id: i32, x: i32, y: i32) -> bool {
        self.fog.is_visible(id, x, y)
    }
    pub fn power_ratings(&self) -> BTreeMap<i32, PlayerPowerBreakdown> {
        super::power::ratings(self)
    }

    pub(crate) fn sight_radius(&self, owner: i32, e: &super::Entity) -> i32 {
        if owner == e.owner_id {
            // The indexed definition follows the seat's resolved rules. Footprint spans
            // only override footprint, build cost, health and garrison capacity.
            self.actor_profile(e).sight
        } else {
            self.definition(owner, &e.def_id)
                .map_or(0, |def| def.vision_radius_tiles)
        }
    }

    pub fn update_fog(&mut self) {
        crate::mechanics::network::refresh(self);
        let seats: Vec<_> = self
            .players
            .values()
            .map(|p| crate::rules::SightSeat {
                id: p.player_id,
                team: p.team,
                defeated: p.defeated,
                mutual_allies: self
                    .players
                    .keys()
                    .copied()
                    .filter(|&id| self.mutually_allied(id, p.player_id))
                    .collect(),
            })
            .collect();
        let mut sources = std::mem::take(&mut self.fog.sample);
        sources.clear();
        sources.extend(
            self.entities
                .roster(crate::engine::Roster::Sight)
                .filter_map(|e| {
                    if e.garrisoned_in_id.is_some() && e.mounted_on_wall_id.is_none() {
                        return None;
                    }
                    let owner = e.waystation_owner_id.unwrap_or(e.owner_id);
                    let p = self.players.get(&owner)?;
                    if p.defeated {
                        return None;
                    }
                    let radius = crate::mechanics::network::sight(self, e.id)
                        .unwrap_or_else(|| self.sight_radius(owner, e));
                    if radius <= 0 {
                        return None;
                    }
                    let x = e.x.div_euclid(1000);
                    let y = e.y.div_euclid(1000);
                    let z = self
                        .map
                        .elevation
                        .get((y * self.map.width + x) as usize)
                        .copied()
                        .unwrap_or(e.z / 750)
                        + i32::from(e.mounted_on_wall_id.is_some());
                    Some(crate::rules::SightSource {
                        id: e.id,
                        owner_id: owner,
                        tile_x: x,
                        tile_y: y,
                        radius: radius + i32::from(z >= 2) + i32::from(z >= 3),
                    })
                }),
        );
        self.fog.update(&seats, &sources);
        self.fog.sample = sources;
    }
}
