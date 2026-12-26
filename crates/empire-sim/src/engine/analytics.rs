mod siege;
mod treasury;
use super::{Phase, World, battles::Battles, chronicle::Chronicle, heroes::Heroes};
use empire_contracts::generated::*;
use std::collections::BTreeMap;

/// Recording-only scoreboard. Gameplay and replay checksums never read these samples.
#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub struct MatchTracker {
    /// Running HUD samples start afresh on load. Never a source of gameplay data.
    #[serde(skip)]
    treasuries: BTreeMap<i32, treasury::Treasury>,
    #[serde(skip)]
    impacts: Option<siege::Impacts>,
    players: BTreeMap<i32, PlayerMatchSummary>,
    finished_at: Option<u32>,
    battles: Battles,
    chronicle: Chronicle,
    heroes: Heroes,
}
impl MatchTracker {
    pub fn new(w: &World) -> Self {
        let mut tracker = Self {
            chronicle: Chronicle::new(w),
            ..Default::default()
        };
        for e in w.entities.iter() {
            tracker.heroes.first_castle(w, e);
        }
        for p in w.players.values() {
            tracker.players.insert(
                p.player_id,
                PlayerMatchSummary {
                    player_id: p.player_id,
                    name: p.name.clone(),
                    civ_id: p.civ_id.clone(),
                    team: p.team,
                    color_index: p.color_index,
                    units_killed: 0,
                    units_lost: 0,
                    buildings_destroyed: 0,
                    buildings_lost: 0,
                    resources_collected: ResourceBundle {
                        food: 0,
                        wood: 0,
                        gold: 0,
                        stone: 0,
                    },
                    trade_gold_earned: 0,
                    peak_population: 0,
                    age_reached_ticks: BTreeMap::new(),
                    timeline: Vec::new(),
                },
            );
        }
        tracker.capture(w, 0);
        tracker
    }
    fn seat(&mut self, id: i32) -> Option<&mut PlayerMatchSummary> {
        if self.finished_at.is_some() {
            None
        } else {
            self.players.get_mut(&id)
        }
    }
    /// Final HUD counters without copying the match timeline, chronicle or dossiers.
    pub fn seat_totals(&self, owner: i32) -> Option<&PlayerMatchSummary> {
        self.players.get(&owner)
    }
    pub fn record_loss(&mut self, id: i32, kind: EntityKind) {
        if let Some(s) = self.seat(id) {
            match kind {
                EntityKind::Unit => s.units_lost += 1,
                EntityKind::Building => s.buildings_lost += 1,
                _ => {}
            }
        }
    }
    pub fn record_kill(&mut self, id: i32, victim: i32, kind: EntityKind) {
        if victim != id
            && let Some(s) = self.seat(id)
        {
            match kind {
                EntityKind::Unit => s.units_killed += 1,
                EntityKind::Building => s.buildings_destroyed += 1,
                _ => {}
            }
        }
    }
    pub fn record_deposit(&mut self, id: i32, kind: ResourceType, amount: i32) {
        if let Some(s) = self.seat(id) {
            let r = &mut s.resources_collected;
            match kind {
                ResourceType::Food => r.food += amount,
                ResourceType::Wood => r.wood += amount,
                ResourceType::Gold => r.gold += amount,
                ResourceType::Stone => r.stone += amount,
            }
        }
    }
    pub(crate) fn record_veteran(
        &mut self,
        tick: u32,
        owner: i32,
        name: &str,
        x: i32,
        y: i32,
        fallen: bool,
    ) {
        let (title, detail) = if fallen {
            (format!("{name}阵亡"), "曾经并肩作战的三级老兵长眠于此。")
        } else {
            (format!("{name}受勋"), "凭战场协同升至三级，获授军名。")
        };
        self.chronicle.keep(
            super::chronicle::entry(
                tick,
                ChronicleEntryKind::Battle,
                vec![owner],
                title,
                detail,
                Some((x, y)),
            ),
            5,
        );
    }

    pub fn record_trade_gold(&mut self, id: i32, amount: i32) {
        if let Some(s) = self.seat(id) {
            s.trade_gold_earned += amount
        }
    }
    pub fn record_population(&mut self, id: i32, n: i32) {
        if let Some(s) = self.seat(id) {
            s.peak_population = s.peak_population.max(n)
        }
    }
    pub fn record_age(&mut self, id: i32, age: AgeId, tick: u32) {
        if let Some(s) = self.seat(id) {
            let key = ["dark", "feudal", "castle", "imperial"][age as usize];
            s.age_reached_ticks.entry(key.into()).or_insert(tick as i32);
        }
    }
    fn capture(&mut self, w: &World, tick: u32) {
        let mut counts: BTreeMap<i32, (i32, i32)> = BTreeMap::new();
        for e in w.entities.iter().filter(|e| e.is_complete) {
            let d = w.get_def_for_entity(e);
            if d.kind == EntityKind::Unit {
                let c = counts.entry(e.owner_id).or_default();
                c.0 += i32::from(d.tags.iter().any(|t| t == "villager"));
                c.1 += i32::from(d.tags.iter().any(|t| t == "military"));
            }
        }
        for (&id, p) in &w.players {
            self.record_age(id, p.age, tick);
            self.record_population(id, p.population);
            let r = &p.resources;
            let (villagers, military) = counts.get(&id).copied().unwrap_or_default();
            let sample = PlayerAnalyticsSample {
                tick,
                score: p.score,
                total_resources: r.food + r.wood + r.gold + r.stone,
                villagers,
                military,
                population: p.population,
            };
            let timeline = &mut self
                .players
                .get_mut(&id)
                .expect("initialized seat")
                .timeline;
            if timeline.last().is_some_and(|p| p.tick == tick) {
                timeline.pop();
            }
            timeline.push(sample);
        }
    }
    pub fn step(&mut self, w: &World) {
        if self.finished_at.is_some() {
            return;
        }
        if let Some(SimEvent::GameOver { tick, .. }) = w.game_over {
            self.capture(w, tick);
            self.finished_at = Some(tick);
        } else if (w.tick + 1).is_multiple_of(600) {
            self.capture(w, w.tick + 1);
        }
    }
    pub(super) fn observe_phase(&mut self, phase: Phase, w: &World) {
        if self.finished_at.is_some() {
            return;
        }
        match phase {
            Phase::BeforeCombat => self.battles.before_combat(w),
            Phase::Regiments => {
                for e in w
                    .entities
                    .roster(super::Roster::UnitsAndBuildings)
                    .filter(|e| {
                        e.last_combat_tick == Some(w.tick as i32)
                            || e.kill_count >= 4
                            || e.veteran_rank >= 2
                    })
                {
                    self.heroes.regiment(w, e, &self.battles.sites);
                }
            }
            Phase::ObserveTick => {
                let start = w.events.partition_point(|event| event_tick(event) < w.tick);
                for event in w.events[start..].iter().filter(|e| event_tick(e) == w.tick) {
                    match event {
                        SimEvent::EntitySpawned { entity_id, .. }
                        | SimEvent::BuildingCompleted { entity_id, .. } => {
                            if let Some(e) = w.entities.get(*entity_id) {
                                self.heroes.first_castle(w, e);
                            }
                        }
                        SimEvent::EntityDied {
                            entity_id, x, y, ..
                        } => {
                            if let Some(elegy) =
                                self.heroes
                                    .mourn(w, *entity_id, *x, *y, &self.battles.sites)
                            {
                                self.chronicle.keep(elegy, 5);
                            }
                        }
                        _ => self.chronicle.event(w, event),
                    }
                }
                self.battles.expire(w.tick);
                self.chronicle.observe_defeats(w);
            }
            _ => {}
        }
    }
    pub fn visible_dossiers(
        &self,
        player: i32,
        seen: &std::collections::BTreeSet<u32>,
    ) -> Vec<HeroicDossier> {
        self.heroes.visible(player, seen)
    }
    pub fn landmarks(&self) -> &[HistoricalLandmark] {
        &self.battles.sites
    }
    pub fn report(&self, tick: u32) -> MatchAnalytics {
        MatchAnalytics {
            final_tick: self.finished_at.unwrap_or(tick),
            sample_interval_ticks: 600,
            players: self.players.values().cloned().collect(),
            chronicle: Some(self.chronicle.report()),
            historical_landmarks: Some(self.battles.sites.clone()),
            heroic_dossiers: Some(self.heroes.report()),
        }
    }
}

fn event_tick(event: &SimEvent) -> u32 {
    match event {
        SimEvent::EntitySpawned { tick, .. }
        | SimEvent::EntityDied { tick, .. }
        | SimEvent::BuildingCompleted { tick, .. }
        | SimEvent::AgeAdvanced { tick, .. }
        | SimEvent::ResourceDepleted { tick, .. }
        | SimEvent::CommandRejected { tick, .. }
        | SimEvent::GameOver { tick, .. }
        | SimEvent::DiplomacyChanged { tick, .. }
        | SimEvent::PlayerDefeated { tick, .. }
        | SimEvent::TermsOffered { tick, .. }
        | SimEvent::TermsResolved { tick, .. }
        | SimEvent::VassalRebelled { tick, .. }
        | SimEvent::TributeSent { tick, .. }
        | SimEvent::MapFlare { tick, .. }
        | SimEvent::VictoryCountdownStarted { tick, .. }
        | SimEvent::UnitConverted { tick, .. }
        | SimEvent::CivBonusTriggered { tick, .. }
        | SimEvent::SacredSiteCaptured { tick, .. }
        | SimEvent::AbilityActivated { tick, .. }
        | SimEvent::EdictEnacted { tick, .. }
        | SimEvent::UnderAttack { tick, .. }
        | SimEvent::SeasonChanged { tick, .. }
        | SimEvent::TreatyEnded { tick, .. }
        | SimEvent::TurretUpgraded { tick, .. }
        | SimEvent::TacticalCallout { tick, .. }
        | SimEvent::EstateBonusApplied { tick, .. }
        | SimEvent::EstateTithePaid { tick, .. }
        | SimEvent::HerdBorn { tick, .. }
        | SimEvent::HerdSlaughtered { tick, .. }
        | SimEvent::HerdDrivenOff { tick, .. }
        | SimEvent::PlunderAwarded { tick, .. }
        | SimEvent::BuildingPacked { tick, .. }
        | SimEvent::BuildingUnpacked { tick, .. }
        | SimEvent::AgeBranchSelected { tick, .. }
        | SimEvent::MercenariesHired { tick, .. }
        | SimEvent::ChargeBlocked { tick, .. } => *tick,
    }
}

impl World {
    pub fn observe_combat_kill(
        &mut self,
        attacker: i32,
        victim: u32,
        hostile: bool,
        projectile_source: Option<u32>,
    ) {
        if hostile {
            crate::mechanics::plunder::record_kill(self, attacker, victim);
        }
        let Some(mut tracker) = self.analytics.take() else {
            return;
        };
        if tracker.finished_at.is_none()
            && self.players.contains_key(&attacker)
            && let Some(v) = self.entities.get(victim)
        {
            tracker
                .battles
                .kill(&mut tracker.chronicle, self, attacker, v, hostile);
            if hostile
                && self.get_def_for_entity(v).kind == EntityKind::Unit
                && let Some(e) = projectile_source.and_then(|id| self.entities.get(id))
                && e.owner_id == attacker
            {
                tracker
                    .heroes
                    .fortress_kill(self, e, v, &tracker.battles.sites);
            }
        }
        self.analytics = Some(tracker);
    }
}
