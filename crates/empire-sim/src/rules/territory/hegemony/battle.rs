//! Field victories require both real combat and a defensible lead. No
//! private casualties, scores or flag locations enter an opponent's view.
use super::{BTreeSet, StateHasher, World, sovereign};
use empire_contracts::generated::EntityKind;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct BattleRule {
    pub unit: i32,
    pub building: i32,
    pub flag: i32,
    pub target: i32,
    pub region_permille: i32,
    pub hold_ticks: i32,
}

impl BattleRule {
    pub(in crate::rules::territory) fn valid(self) -> bool {
        [
            self.unit,
            self.building,
            self.flag,
            self.target,
            self.hold_ticks,
        ]
        .into_iter()
        .all(|x| x > 0)
            && (1..=1000).contains(&self.region_permille)
    }
    pub(in crate::rules::territory) fn hash(self, hash: &mut StateHasher) {
        hash.write_string("battlefield_conquest");
        for x in [
            self.unit,
            self.building,
            self.flag,
            self.target,
            self.region_permille,
            self.hold_ticks,
        ] {
            hash.write_int(x);
        }
    }
}

#[derive(Clone, Default, Deserialize, Serialize)]
pub(super) struct Campaign {
    troops: i32,
    buildings: i32,
    // Recapturing the same flag never prints more points.
    flags: BTreeSet<usize>,
    held: i32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BattleReport {
    pub troops: i32,
    pub buildings: i32,
    pub flags: i32,
    pub points: i32,
    pub held: i32,
    pub leading: bool,
}

impl Campaign {
    pub(super) fn empty(&self) -> bool {
        self.troops == 0 && self.buildings == 0 && self.flags.is_empty() && self.held == 0
    }
    fn points(&self, r: BattleRule) -> i32 {
        self.troops
            .saturating_mul(r.unit)
            .saturating_add(self.buildings.saturating_mul(r.building))
            .saturating_add((self.flags.len() as i32).saturating_mul(r.flag))
    }
    pub(super) fn step(
        &mut self,
        rule: Option<BattleRule>,
        credit: i64,
        rival: i64,
        regions: usize,
    ) -> bool {
        let Some(r) = rule else {
            self.held = 0;
            return false;
        };
        // Neither trading empty flags nor camping at home is a battlefield victory.
        let qualifies = self.troops > 0
            && (self.buildings > 0 || !self.flags.is_empty())
            && self.points(r) >= r.target
            && credit > rival
            && credit >= regions as i64 * i64::from(r.region_permille);
        self.held = super::advance(self.held, qualifies.then_some(r.hold_ticks));
        self.held == r.hold_ticks
    }
    pub(super) fn countdown(&self, rule: Option<BattleRule>) -> Option<i32> {
        super::remaining(self.held, rule.map(|r| r.hold_ticks))
    }
    pub(super) fn hash(&self, hash: &mut StateHasher) {
        if !self.empty() {
            hash.write_string("campaign");
            for x in [
                self.troops,
                self.buildings,
                self.held,
                self.flags.len() as i32,
            ] {
                hash.write_int(x);
            }
            for &flag in &self.flags {
                hash.write_int(flag as i32);
            }
        }
    }
}

impl World {
    /// Called only for an actual hostile destruction (not sell, surrender,
    /// demolition, attrition, a foundation or a civilian).
    pub(crate) fn record_battle_loss(&mut self, attacker: i32, victim: u32) {
        if !self.allows_hegemony()
            || self
                .territory
                .as_ref()
                .and_then(|t| t.battle_rule())
                .is_none()
        {
            return;
        }
        let Some(e) = self.entities.get(victim) else {
            return;
        };
        let def = self.get_def_for_entity(e);
        let military = def.tags.iter().any(|tag| tag == "military");
        let eligible = match def.kind {
            EntityKind::Unit => military,
            // Armed strongholds (including the town centre) use the
            // defensive/economic tags, unlike recruitment buildings.
            EntityKind::Building => e.is_complete && (military || def.combat.is_some()),
            _ => false,
        };
        if !eligible || !self.battle_rivals(attacker, e.owner_id) {
            return;
        }
        let kind = def.kind;
        let Some(t) = self.territory.as_mut() else {
            return;
        };
        let c = &mut t.hegemony.seats.entry(attacker).or_default().campaign;
        match kind {
            EntityKind::Unit => c.troops = c.troops.saturating_add(1),
            EntityKind::Building => c.buildings = c.buildings.saturating_add(1),
            _ => {}
        }
    }

    fn battle_rivals(&self, seat: i32, victim: i32) -> bool {
        let Some(a) = self.players.get(&seat) else {
            return false;
        };
        let Some(b) = self.players.get(&victim) else {
            return false;
        };
        !a.defeated
            && !b.defeated
            && a.team != b.team
            && sovereign(self, seat) != sovereign(self, victim)
            && !self.mutually_allied(seat, victim)
            && super::super::hostile(a, b)
            && !super::super::has_truce(a, victim, self.tick)
    }

    pub fn battle_report(&self, viewer: i32) -> Option<BattleReport> {
        let t = self.territory.as_ref()?;
        let rule = t.battle_rule().filter(|_| self.allows_hegemony())?;
        let p = self.players.get(&viewer)?;
        let Some(s) = t.hegemony.seats.get(&viewer) else {
            return Some(BattleReport::default());
        };
        let c = &s.campaign;
        let mut restored;
        let claims = if s.reading.lead.is_empty() {
            restored = super::Claims::default();
            restored.tally(
                self,
                &t.regions,
                t.config.hegemony.as_ref(),
                t.config.occupation.occupied_value_permille,
            );
            &restored
        } else {
            &t.hegemony.claims
        };
        let (credit, rival, _) = claims.compare(self, viewer, p.team);
        Some(BattleReport {
            troops: c.troops,
            buildings: c.buildings,
            flags: c.flags.len() as i32,
            points: c.points(rule),
            held: c.held,
            leading: credit > rival,
        })
    }
}

impl super::Territory {
    pub(in crate::rules::territory) fn battle_rule(&self) -> Option<BattleRule> {
        self.config.hegemony.as_ref()?.battle
    }
}

impl super::Hegemony {
    pub(in crate::rules::territory) fn record_assault(
        &mut self,
        world: &World,
        seat: i32,
        flag: usize,
        previous: i32,
    ) {
        if world.allows_hegemony() && world.battle_rivals(seat, previous) {
            self.seats
                .entry(seat)
                .or_default()
                .campaign
                .flags
                .insert(flag);
        }
    }
}
