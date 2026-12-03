use super::World;
use empire_contracts::generated::*;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Chronicle {
    records: Vec<Record>,
    serial: u32,
    stances: BTreeMap<(i32, i32), DiplomaticStance>,
    defeated: BTreeSet<i32>,
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Record {
    id: u32,
    entry: ChronicleEntry,
    weight: i32,
    tribute: Option<(ResourceType, u32, i32)>,
}
pub(super) fn realm(w: &World, id: i32) -> String {
    w.players
        .get(&id)
        .and_then(|p| w.table_row("civilizations", &p.civ_id))
        .and_then(|c| c["displayName"].as_str())
        .unwrap_or("帝国")
        .to_owned()
}
pub(super) fn name(w: &World, id: i32) -> String {
    match w
        .players
        .get(&id)
        .and_then(|p| w.table_row("civilizations", &p.civ_id))
        .and_then(|c| c["displayName"].as_str())
    {
        Some(n) => format!("{} 号 · {}", id + 1, n),
        None => format!("{} 号势力", id + 1),
    }
}
pub(super) fn entry(
    tick: u32,
    kind: ChronicleEntryKind,
    players: Vec<i32>,
    title: impl Into<String>,
    detail: impl Into<String>,
    xy: Option<(i32, i32)>,
) -> ChronicleEntry {
    ChronicleEntry {
        tick,
        kind,
        player_ids: players,
        title: title.into(),
        detail: detail.into(),
        x: xy.map(|p| p.0),
        y: xy.map(|p| p.1),
    }
}
pub(super) fn resource(kind: ResourceType) -> &'static str {
    match kind {
        ResourceType::Food => "食物",
        ResourceType::Wood => "木材",
        ResourceType::Gold => "黄金",
        ResourceType::Stone => "石料",
    }
}
impl Chronicle {
    pub fn new(w: &World) -> Self {
        let mut c = Self::default();
        for p in w.players.values() {
            for &other in w.players.keys() {
                c.stances.insert((p.player_id, other), p.stance(other));
            }
            if p.defeated {
                c.defeated.insert(p.player_id);
            }
        }
        c
    }
    pub fn keep(&mut self, e: ChronicleEntry, weight: i32) -> Option<u32> {
        if self.records.len() >= 60 {
            let i = self
                .records
                .iter()
                .enumerate()
                .min_by_key(|(_, r)| r.weight)
                .expect("full archive")
                .0;
            if weight < self.records[i].weight {
                return None;
            }
            if self.records[i].weight < 6 {
                self.records.remove(i);
            }
        }
        self.serial += 1;
        self.records.push(Record {
            id: self.serial,
            entry: e,
            weight,
            tribute: None,
        });
        Some(self.serial)
    }
    pub fn update_battle(&mut self, id: u32, detail: String, x: i32, y: i32) {
        if let Some(r) = self.records.iter_mut().find(|r| r.id == id) {
            r.entry.detail = detail;
            r.entry.x = Some(x);
            r.entry.y = Some(y);
        }
    }
    pub fn report(&self) -> Vec<ChronicleEntry> {
        let mut rows: Vec<_> = self.records.iter().map(|r| r.entry.clone()).collect();
        rows.sort_by_key(|r| r.tick);
        rows
    }
    fn bilateral(&mut self, a: i32, b: i32, s: DiplomaticStance) {
        self.stances.insert((a, b), s);
        self.stances.insert((b, a), s);
    }
    fn diplomacy(&mut self, w: &World, a: i32, b: i32, stance: DiplomaticStance) {
        let Some(old) = self.stances.insert((a, b), stance) else {
            return;
        };
        if stance == old {
            return;
        }
        let mutual = self.stances.get(&(b, a)) == Some(&stance);
        let betray = old == DiplomaticStance::Ally && stance == DiplomaticStance::Enemy;
        let proposal = match stance {
            DiplomaticStance::Ally => "结盟提议",
            DiplomaticStance::Neutral => "停战宣告",
            DiplomaticStance::Enemy => "宣战",
        };
        let (a_name, b_name) = (name(w, a), name(w, b));
        let (title, detail) = match (stance, mutual, betray) {
            (DiplomaticStance::Ally, true, _) => {
                ("缔结同盟", format!("{a_name}与{b_name}正式结盟。"))
            }
            (DiplomaticStance::Ally, false, _) => {
                (proposal, format!("{a_name}向{b_name}表达结盟意愿。"))
            }
            (DiplomaticStance::Neutral, true, _) => {
                ("达成停战", format!("{a_name}与{b_name}达成停战。"))
            }
            (DiplomaticStance::Neutral, false, _) => {
                (proposal, format!("{a_name}对{b_name}宣布停战。"))
            }
            (DiplomaticStance::Enemy, _, true) => (
                "背盟宣战",
                format!("{a_name}撕毁对{b_name}的同盟承诺，正式宣战。"),
            ),
            _ => (proposal, format!("{a_name}向{b_name}宣战。")),
        };
        if mutual
            && stance != DiplomaticStance::Enemy
            && let Some(r) = self.records.iter_mut().find(|r| {
                r.entry.tick == w.tick
                    && r.entry.kind == ChronicleEntryKind::Diplomacy
                    && r.entry.title == proposal
                    && r.entry.player_ids == [b, a]
            })
        {
            r.entry.title = title.into();
            r.entry.detail = detail;
            return;
        }
        self.keep(
            entry(
                w.tick,
                ChronicleEntryKind::Diplomacy,
                vec![a, b],
                title,
                detail,
                None,
            ),
            if betray { 5 } else { 2 },
        );
    }
    fn tribute(&mut self, w: &World, a: i32, b: i32, stock: ResourceType, net: i32) {
        let describe = |n: i32| {
            format!(
                "{}向{}进贡，实收 {n} {}。",
                name(w, a),
                name(w, b),
                resource(stock)
            )
        };
        if let Some(r) = self.records.iter_mut().rev().find(|r| {
            r.entry.player_ids == [a, b]
                && w.tick - r.entry.tick <= 1200
                && r.tribute
                    .is_some_and(|(k, t, _)| k == stock && w.tick - t <= 400)
        }) {
            let (_, _, old) = r.tribute.expect("matching tribute");
            r.tribute = Some((stock, w.tick, old + net));
            r.entry.detail = describe(old + net);
            return;
        }
        if self
            .keep(
                entry(
                    w.tick,
                    ChronicleEntryKind::Tribute,
                    vec![a, b],
                    "进贡",
                    describe(net),
                    None,
                ),
                1,
            )
            .is_some()
        {
            self.records.last_mut().expect("just inserted").tribute = Some((stock, w.tick, net));
        }
    }
    pub fn event(&mut self, w: &World, event: &SimEvent) {
        use ChronicleEntryKind as K;
        let tick = w.tick;
        match event {
            SimEvent::AgeAdvanced {
                player_id, new_age, ..
            } => {
                let age = ["dark", "feudal", "castle", "imperial"][*new_age as usize];
                let age = w
                    .table_row("ages", age)
                    .and_then(|d| d["displayName"].as_str())
                    .unwrap_or(age);
                self.keep(
                    entry(
                        tick,
                        K::Age,
                        vec![*player_id],
                        format!("晋升{age}"),
                        format!("{}迈入{age}。", name(w, *player_id)),
                        None,
                    ),
                    3,
                );
            }
            SimEvent::DiplomacyChanged {
                player_id,
                target_player_id,
                stance,
                ..
            } => self.diplomacy(w, *player_id, *target_player_id, *stance),
            SimEvent::TermsResolved {
                subject_id,
                other_id,
                accepted: true,
                kind,
                ..
            } => {
                let (a, b) = (*subject_id, *other_id);
                let (aa, bb) = (name(w, a), name(w, b));
                let (category, title, details) = match kind {
                    TermsKind::Surrender => {
                        self.defeated.insert(a);
                        (
                            K::Capitulation,
                            "举国投降",
                            format!("{aa}向{bb}投降，交出了国库。"),
                        )
                    }
                    TermsKind::Vassalage => {
                        self.bilateral(a, b, DiplomaticStance::Ally);
                        (
                            K::Capitulation,
                            "宣誓称臣",
                            format!("{aa}向{bb}称臣，自此与宗主共进退。"),
                        )
                    }
                    TermsKind::Peace => {
                        self.bilateral(a, b, DiplomaticStance::Neutral);
                        (
                            K::Diplomacy,
                            "签订和约",
                            format!("{aa}与{bb}议和，双方进入停战期。"),
                        )
                    }
                };
                self.keep(entry(tick, category, vec![a, b], title, details, None), 6);
            }
            SimEvent::VassalRebelled {
                vassal_id,
                overlord_id,
                ..
            } => {
                self.bilateral(*vassal_id, *overlord_id, DiplomaticStance::Enemy);
                self.keep(
                    entry(
                        tick,
                        K::Independence,
                        vec![*vassal_id, *overlord_id],
                        "宣布自立",
                        format!(
                            "{}脱离{}，与原宗主兵戎相见。",
                            name(w, *vassal_id),
                            name(w, *overlord_id)
                        ),
                        None,
                    ),
                    6,
                );
            }
            SimEvent::TributeSent {
                from_player_id,
                to_player_id,
                resource,
                net_amount,
                ..
            } => self.tribute(w, *from_player_id, *to_player_id, *resource, *net_amount),
            SimEvent::TreatyEnded { .. } => {
                self.keep(
                    entry(
                        tick,
                        K::Diplomacy,
                        vec![],
                        "停战期结束",
                        "各方进入交战阶段。",
                        None,
                    ),
                    3,
                );
            }
            SimEvent::VictoryCountdownStarted {
                owner_player_id,
                kind,
                total_ticks,
                ..
            } => {
                let objective = match kind {
                    SimEventVictoryCountdownStartedKind::Wonder => "帝国奇观",
                    SimEventVictoryCountdownStartedKind::Relics => "全圣物",
                    SimEventVictoryCountdownStartedKind::SacredSites => "圣地控制",
                };
                let xy = (*kind == SimEventVictoryCountdownStartedKind::Wonder)
                    .then(|| {
                        w.entities
                            .iter()
                            .find(|e| {
                                e.owner_id == *owner_player_id
                                    && e.is_complete
                                    && w.get_def_for_entity(e).tags.iter().any(|t| t == "wonder")
                            })
                            .map(|e| (e.x, e.y))
                    })
                    .flatten();
                self.keep(
                    entry(
                        tick,
                        K::Wonder,
                        vec![*owner_player_id],
                        format!("{objective}倒计时"),
                        format!(
                            "{}需守住目标 {} 秒，即可赢得对局。",
                            name(w, *owner_player_id),
                            (total_ticks + 19) / 20
                        ),
                        xy,
                    ),
                    5,
                );
            }
            SimEvent::EdictEnacted {
                player_id,
                label,
                x,
                y,
                ..
            } => {
                if !self.records.iter().any(|r| {
                    r.entry.kind == K::Edict
                        && r.entry.player_ids.first() == Some(player_id)
                        && r.entry.title == *label
                        && tick - r.entry.tick < 600
                }) {
                    let mut e = entry(
                        tick,
                        K::Edict,
                        vec![*player_id],
                        label,
                        format!("{}颁布《{label}》。", name(w, *player_id)),
                        None,
                    );
                    e.x = *x;
                    e.y = *y;
                    self.keep(e, 1);
                }
            }
            SimEvent::SeasonChanged {
                season: SeasonId::Winter,
                ..
            } => {
                self.keep(
                    entry(
                        tick,
                        K::Season,
                        vec![],
                        "严冬降临",
                        "冰雪覆盖战场，远征与补给进入严冬。",
                        None,
                    ),
                    2,
                );
            }
            _ => {}
        }
    }
    pub fn observe_defeats(&mut self, w: &World) {
        for p in w.players.values() {
            if p.defeated && self.defeated.insert(p.player_id) {
                self.keep(
                    entry(
                        w.tick,
                        ChronicleEntryKind::Defeat,
                        vec![p.player_id],
                        "势力灭亡",
                        format!("{}退出了帝国争夺。", name(w, p.player_id)),
                        None,
                    ),
                    5,
                );
            }
        }
    }
}
