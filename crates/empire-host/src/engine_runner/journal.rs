//! A bounded, seat-private record. No recording a hidden battle at the time it
//! happened and then retroactively attributing that knowledge to the player.
use std::sync::Arc;

use empire_contracts::generated::{AgeId, EntityKind, SIM_TPS, SimEvent, TermsKind};
use empire_sim::{engine::World, rules::TradeBreak};
use serde::{Deserialize, Serialize};

mod flags;
use flags::Flag;

const CAPACITY: usize = 48;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
enum Kind {
    Home,
    Age,
    Attack,
    Loss,
    Cart,
    Gained,
    Lost,
    Deed,
    Lead,
    Receded,
    EnemyLead,
    Trade,
    Interrupted,
    EnemyTrade,
    Accord,
    Chapter,
    EscortPaused,
    EscortResumed,
    Defended,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Moment {
    tick: u32,
    kind: Kind,
    title: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    at: Option<[i32; 2]>,
}

impl Moment {
    /// Items not already present as a research, attack or correspondence notice.
    pub(crate) fn bulletin(&self) -> bool {
        matches!(
            self.kind,
            Kind::Loss
                | Kind::Cart
                | Kind::Lost
                | Kind::Gained
                | Kind::Defended
                | Kind::Deed
                | Kind::Lead
                | Kind::Receded
                | Kind::Interrupted
                | Kind::EnemyLead
                | Kind::EnemyTrade
                | Kind::Trade
        )
    }
}

#[derive(Default)]
pub(super) struct Journal {
    pub entries: Arc<Vec<Moment>>,
    flags: Vec<Flag>,
    // Own flag, own trade, hostile flag, hostile trade. Only public clocks.
    running: Option<[bool; 4]>,
    interruption: Option<u32>,
    // The film opened from a save can only seek to or beyond this tick.
    resumed_at: u32,
    pub watch: Option<super::watch::Watch>,
}

impl Journal {
    pub fn restore(&mut self, mut entries: Vec<Moment>, resumed_at: u32) {
        if entries.len() > CAPACITY {
            entries.drain(..entries.len() - CAPACITY);
        }
        self.resumed_at = resumed_at;
        self.interruption = entries
            .iter()
            .rev()
            .find(|m| m.kind == Kind::Interrupted)
            .map(|m| m.tick);
        self.entries = Arc::new(entries);
    }

    fn record(&mut self, tick: u32, kind: Kind, title: impl Into<String>, at: Option<[i32; 2]>) {
        let entries = Arc::make_mut(&mut self.entries);
        let recent = entries.iter().rev().find(|m| m.kind == kind);
        if let Some(previous) = recent {
            let cooldown = match kind {
                Kind::Home => return,
                Kind::Attack => 40,
                Kind::Loss | Kind::Cart => 10,
                Kind::Lead | Kind::Receded | Kind::EnemyLead | Kind::Trade | Kind::EnemyTrade => 12,
                _ => 0,
            };
            if tick.saturating_sub(previous.tick) < cooldown * SIM_TPS {
                return;
            }
        }
        // Keep the first interruption of each type in both the historical
        // and playable segments, and the latest event of every type. Only
        // previously witnessed entries are considered here.
        if entries.len() == CAPACITY {
            let resumed = |m: &Moment| m.tick >= self.resumed_at;
            let spare = entries
                .iter()
                .enumerate()
                .position(|(i, row)| {
                    let repeated = entries[i + 1..].iter().any(|m| m.kind == row.kind);
                    repeated
                        && (!matches!(row.kind, Kind::Interrupted | Kind::EscortPaused)
                            || entries[..i]
                                .iter()
                                .any(|m| m.kind == row.kind && resumed(m) == resumed(row)))
                })
                .unwrap_or(0);
            entries.remove(spare);
        }
        entries.push(Moment {
            tick,
            kind,
            title: title.into(),
            at,
        });
    }

    fn record_trade(&mut self, item: TradeBreak) {
        if self.interruption == Some(item.tick) {
            return;
        }
        self.interruption = Some(item.tick);
        let issue = match item.route {
            Some("queue") => "商车停留过久",
            Some("weight") => "护路权重不足",
            Some("guard") => "沿途守备中断",
            Some("stopped") => "商车停运",
            Some(_) => "有效线路中断",
            None => "库存跌破门槛",
        };
        let also = if item.stock && item.route.is_some() {
            "、库存不足"
        } else {
            ""
        };
        let seconds = item.lost_ticks as u32 / SIM_TPS;
        let title = if seconds > 0 {
            format!("{issue}{also}，失去 {seconds} 秒商贸进度")
        } else {
            format!("{issue}{also}，商贸计时归零")
        };
        self.record(item.tick, Kind::Interrupted, title, None);
    }

    fn clocks(&mut self, w: &World, seat: i32) {
        let mut now = [false; 4];
        for race in w.hegemony_countdowns() {
            let offset = if race.player_id == seat {
                0
            } else if !w.mutually_allied(seat, race.player_id) {
                2
            } else {
                continue;
            };
            now[offset] |= race.diplomacy.is_some();
            now[offset + 1] |= race.economy.is_some();
        }
        if let Some(before) = self.running.replace(now) {
            let tick = w.tick.saturating_sub(1);
            for (index, (kind, text)) in [
                (Kind::Lead, "我方开始累计控地进度"),
                (Kind::Trade, "库存与护路同时达标"),
                (Kind::EnemyLead, "对手开始累计控地进度"),
                (Kind::EnemyTrade, "对手商贸倒计时启动"),
            ]
            .into_iter()
            .enumerate()
            {
                if now[index] && !before[index] {
                    self.record(tick, kind, text, None);
                }
            }
            if before[0] && !now[0] {
                self.record(tick, Kind::Receded, "我方控地领先中断", None);
            }
        }
    }

    fn convoy(&mut self, w: &World, seat: i32) {
        use super::watch::Change;
        let Some((phase, credit, route)) = w.trial_watch(seat) else {
            return;
        };
        let tick = w.tick.saturating_sub(1);
        let watch = self.watch.get_or_insert_default();
        match watch.sample(tick, phase, credit, route) {
            Some(Change::Halt) if route => {
                let (why, at) = match w.trial_missing_post(seat) {
                    Some((name, at)) => (format!("{name}缺守"), Some(at)),
                    None => ("商路未通".into(), None),
                };
                watch.post = at;
                self.record(tick, Kind::EscortPaused, format!("{why} · 护商暂停"), at);
            }
            Some(Change::Resumed(delay)) if route => {
                let gap = watch.post.take();
                let event = if gap.is_some() {
                    "守军到位"
                } else {
                    "商路恢复"
                };
                let delay = delay / SIM_TPS;
                self.record(
                    tick,
                    Kind::EscortResumed,
                    format!("{event} · 停了 {delay} 秒后续行"),
                    gap,
                );
            }
            _ => {}
        }
    }

    fn observe_holdings(&mut self, w: &World, seat: i32) {
        if w.hegemony_targets().is_some() {
            self.clocks(w, seat);
            if let Some(stopped) = w.trade_interruption(seat) {
                self.record_trade(stopped);
            }
        }
        self.holdings(w, seat);
        self.convoy(w, seat);
        if let Some(title) = w.trial_transition(seat) {
            self.record(
                w.tick.saturating_sub(1),
                Kind::Chapter,
                format!("下篇 · {title}"),
                None,
            );
        }
    }

    pub fn observe(&mut self, w: &World, seat: i32, events: &[SimEvent]) {
        // Read receipts in order. A decisive hit *before* defeat counts; forced
        // loss of every garrison, title and building afterwards does not.
        if !w.players.get(&seat).is_some_and(|p| p.defeated) {
            self.observe_holdings(w, seat);
        }
        for event in events {
            match event {
                SimEvent::PlayerDefeated { player_id, .. } if *player_id == seat => break,
                SimEvent::UnderAttack {
                    tick,
                    player_id,
                    x,
                    y,
                    ..
                } if *player_id == seat => {
                    self.record(*tick, Kind::Attack, "我方遭袭", Some([*x, *y]));
                }
                SimEvent::BuildingCompleted {
                    tick,
                    entity_id,
                    def_id,
                    owner_id,
                } if *owner_id == seat => {
                    if let Some(def) = w.definition(seat, def_id) {
                        let at = w.entities.get(*entity_id).map(|e| [e.x, e.y]);
                        self.record(*tick, Kind::Home, format!("建成{}", def.display_name), at);
                    }
                }
                SimEvent::AgeAdvanced {
                    tick,
                    player_id,
                    new_age,
                } if *player_id == seat => {
                    let label = match new_age {
                        AgeId::Imperial => "帝王",
                        AgeId::Castle => "城堡",
                        AgeId::Feudal => "封建",
                        AgeId::Dark => "黑暗",
                    };
                    self.record(*tick, Kind::Age, format!("进入{label}时代"), None);
                }
                SimEvent::EntityDied {
                    tick,
                    owner_id,
                    def_id,
                    x,
                    y,
                    ..
                } if *owner_id == seat => {
                    let Some(def) = w.definition(seat, def_id) else {
                        continue;
                    };
                    let kind = if def.kind == EntityKind::Building {
                        Kind::Loss
                    } else if def.tags.iter().any(|tag| tag == "trade") {
                        Kind::Cart
                    } else {
                        continue;
                    };
                    self.record(
                        *tick,
                        kind,
                        format!("损失{}", def.display_name),
                        Some([*x, *y]),
                    );
                }
                SimEvent::TermsResolved {
                    tick,
                    subject_id,
                    other_id,
                    kind,
                    accepted: true,
                    ..
                } if *subject_id == seat || *other_id == seat => {
                    let label = match kind {
                        TermsKind::Peace => "双方签订和约",
                        TermsKind::Vassalage if *subject_id == seat => "我方成为藩属",
                        TermsKind::Vassalage => "对方向我方称臣",
                        TermsKind::Surrender if *subject_id == seat => "我方投降",
                        TermsKind::Surrender => "对方向我方投降",
                    };
                    self.record(*tick, Kind::Accord, label, None);
                }
                _ => {}
            }
        }
    }
}

#[test]
fn a_full_journal_keeps_the_first_playable_interruption_and_the_last_lost_flag() {
    let record = |journal: &mut Journal, ticks: std::ops::Range<u32>| {
        for tick in ticks {
            let kind = match tick % 3 {
                0 => Kind::Interrupted,
                1 => Kind::EscortPaused,
                _ => Kind::Lost,
            };
            journal.record(tick, kind, "本席已见", None);
        }
    };
    let mut source = Journal::default();
    record(&mut source, 0..72);
    let mut resumed = Journal::default();
    resumed.restore(source.entries.to_vec(), 72);
    assert_eq!(resumed.interruption, Some(69));
    record(&mut resumed, 72..240);
    assert_eq!(resumed.entries.len(), CAPACITY);
    for (kind, first, playable) in [(Kind::Interrupted, 0, 72), (Kind::EscortPaused, 1, 73)] {
        let mut events = resumed.entries.iter().filter(|m| m.kind == kind);
        assert_eq!(events.next().unwrap().tick, first);
        assert_eq!(events.find(|m| m.tick >= 72).unwrap().tick, playable);
    }
    let last = resumed
        .entries
        .iter()
        .rfind(|m| m.kind == Kind::Lost)
        .unwrap();
    assert_eq!(last.tick, 239);
}
