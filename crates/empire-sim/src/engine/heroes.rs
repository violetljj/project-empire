use super::{
    Entity, World,
    chronicle::{entry, realm},
};
use empire_contracts::generated::*;
use std::{
    cmp::Reverse,
    collections::{BTreeMap, BTreeSet},
};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Heroes {
    living: BTreeMap<u32, HeroicDossier>,
    fallen: Vec<HeroicDossier>,
    first_castles: BTreeSet<i32>,
    ordinals: BTreeMap<(i32, String), usize>,
    engagements: BTreeMap<u32, Engagement>,
    guard_kills: BTreeMap<u32, i32>,
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Engagement {
    tick: u32,
    x: i32,
    y: i32,
    count: i32,
    site: Option<String>,
}
pub(super) fn distance_sq(x: i32, y: i32, other_x: i32, other_y: i32) -> i64 {
    let dx = i64::from(x) - i64::from(other_x);
    let dy = i64::from(y) - i64::from(other_y);
    dx * dx + dy * dy
}
fn location(sites: &[HistoricalLandmark], x: i32, y: i32) -> Option<&str> {
    sites
        .iter()
        .rev()
        .find(|s| distance_sq(x, y, s.x, s.y) <= 81_000_000)
        .map(|s| s.name.as_str())
}
fn deed(d: &mut HeroicDossier, tick: u32, title: impl Into<String>, detail: impl Into<String>) {
    if d.deeds.len() == 6 {
        d.deeds.remove(0);
    }
    d.deeds.push(HeroicDeed {
        tick,
        title: title.into(),
        detail: detail.into(),
    });
}
fn merit(d: &HeroicDossier) -> (Reverse<i32>, Reverse<i32>, i32, u32) {
    (
        Reverse(d.kills),
        Reverse(d.battles),
        d.founded_tick,
        d.entity_id,
    )
}
impl Heroes {
    fn award(&mut self, w: &World, e: &Entity, kind: HeroicDossierKind, title: String, kills: i32) {
        let battles = self.engagements.get(&e.id).map_or(0, |b| b.count);
        let mut d = HeroicDossier {
            entity_id: e.id,
            owner_id: e.owner_id,
            kind,
            title: title.clone(),
            founded_tick: w.tick as i32,
            fallen_tick: None,
            battles,
            kills,
            deeds: Vec::new(),
        };
        if kind == HeroicDossierKind::Citadel {
            deed(
                &mut d,
                w.tick,
                "勒石记功",
                format!("守军将「{title}」刻在门楼之上。"),
            );
        } else {
            deed(
                &mut d,
                w.tick,
                "受勋立号",
                format!(
                    "军中授予{}「{title}」之号。",
                    w.get_def_for_entity(e).display_name
                ),
            );
        }
        self.living.insert(e.id, d);
    }
    pub fn first_castle(&mut self, w: &World, e: &Entity) {
        if !e.is_complete
            || !w.players.contains_key(&e.owner_id)
            || self.first_castles.contains(&e.owner_id)
            || !w.get_def_for_entity(e).tags.iter().any(|t| t == "castle")
        {
            return;
        }
        self.first_castles.insert(e.owner_id);
        let title = format!("{}·帝国首堡", realm(w, e.owner_id));
        if let Some(d) = self.living.get_mut(&e.id) {
            d.title = title;
            deed(d, w.tick, "帝国首堡", "王庭授名，勒石城门。");
        } else {
            self.award(
                w,
                e,
                HeroicDossierKind::Citadel,
                title,
                self.guard_kills.get(&e.id).copied().unwrap_or(0),
            );
        }
    }
    fn engage(&mut self, id: u32, tick: u32, x: i32, y: i32) {
        let b = self.engagements.entry(id).or_insert(Engagement {
            tick,
            x,
            y,
            count: 0,
            site: None,
        });
        if b.count == 0 || tick - b.tick > 240 || distance_sq(x, y, b.x, b.y) > 81_000_000 {
            b.count += 1;
            b.x = x;
            b.y = y;
            b.site = None
        }
        b.tick = tick;
    }
    fn record(
        &mut self,
        sites: &[HistoricalLandmark],
        tick: u32,
        id: u32,
        kills: i32,
        x: i32,
        y: i32,
    ) {
        let Some(d) = self.living.get_mut(&id) else {
            return;
        };
        let b = self.engagements.get_mut(&id);
        let battles = b.as_ref().map_or(0, |b| b.count);
        let place = location(sites, x, y);
        if battles > d.battles
            || b.as_ref()
                .is_some_and(|b| place.is_some() && place != b.site.as_deref())
            || kills / 5 > d.kills / 5
        {
            let label = place.map_or_else(
                || {
                    if d.kind == HeroicDossierKind::Citadel {
                        "固守城关".into()
                    } else {
                        "临阵建功".into()
                    }
                },
                |p| format!("{p}战记"),
            );
            deed(
                d,
                tick,
                label,
                format!("历战 {battles} 场，累计斩敌 {kills}。"),
            );
            if let Some(b) = b {
                b.site = place.map(str::to_owned);
            }
        }
        d.kills = kills;
        d.battles = battles;
    }
    pub fn regiment(&mut self, w: &World, e: &Entity, sites: &[HistoricalLandmark]) {
        let fighting = e.last_combat_tick == Some(w.tick as i32);
        if !fighting
            && (e.kill_count < 4 && e.veteran_rank < 2
                || self
                    .living
                    .get(&e.id)
                    .is_some_and(|d| d.owner_id == e.owner_id && d.kills == e.kill_count))
        {
            return;
        }
        let def = w.get_def_for_entity(e);
        if def.kind != EntityKind::Unit
            || !def.tags.iter().any(|t| t == "military")
            || def.tags.iter().any(|t| t == "villager")
            || !w.players.contains_key(&e.owner_id)
        {
            return;
        }
        if fighting {
            self.engage(e.id, w.tick, e.x, e.y);
        }
        if e.kill_count < 4 && e.veteran_rank < 2 {
            return;
        }
        if !self.living.contains_key(&e.id) {
            let n = self
                .ordinals
                .entry((e.owner_id, def.display_name.clone()))
                .or_default();
            *n += 1;
            let serial = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
                .get(*n - 1)
                .map_or_else(|| n.to_string(), |s| s.to_string());
            let title = format!("{}第{serial}{}营", realm(w, e.owner_id), def.display_name);
            self.award(w, e, HeroicDossierKind::Regiment, title, e.kill_count);
        }
        let d = self.living.get_mut(&e.id).expect("decorated unit");
        d.owner_id = e.owner_id;
        if fighting || e.kill_count != d.kills {
            self.record(sites, w.tick, e.id, e.kill_count, e.x, e.y);
        }
    }
    pub fn fortress_kill(
        &mut self,
        w: &World,
        e: &Entity,
        victim: &Entity,
        sites: &[HistoricalLandmark],
    ) {
        if e.action == EntityActionState::Dead || !e.is_complete {
            return;
        }
        let def = w.get_def_for_entity(e);
        if def.kind != EntityKind::Building
            || !def.tags.iter().any(|t| t == "castle" || t == "defense")
        {
            return;
        }
        let kills = self.guard_kills.entry(e.id).or_default();
        *kills += 1;
        let kills = *kills;
        self.engage(e.id, w.tick, victim.x, victim.y);
        if kills >= 5 && !self.living.contains_key(&e.id) {
            self.award(
                w,
                e,
                HeroicDossierKind::Citadel,
                format!("{}·{}守垒", realm(w, e.owner_id), def.display_name),
                0,
            );
        }
        self.record(sites, w.tick, e.id, kills, victim.x, victim.y);
    }
    pub fn mourn(
        &mut self,
        w: &World,
        id: u32,
        x: i32,
        y: i32,
        sites: &[HistoricalLandmark],
    ) -> Option<ChronicleEntry> {
        if let Some(e) = w.entities.get(id) {
            self.regiment(w, e, sites);
        }
        self.guard_kills.remove(&id);
        self.engagements.remove(&id);
        let mut d = self.living.remove(&id)?;
        d.fallen_tick = Some(w.tick as i32);
        let castle = d.kind == HeroicDossierKind::Citadel;
        let detail = if castle {
            format!(
                "门楼倾圮，守军曾在此击退 {} 名敌兵；石上旧名犹存。",
                d.kills
            )
        } else {
            format!(
                "战旗最后一次落下。历战 {} 场、斩敌 {} 的名字留在了军册上。",
                d.battles, d.kills
            )
        };
        let full =
            location(sites, x, y).map_or_else(|| detail.clone(), |p| format!("{p}：{detail}"));
        deed(
            &mut d,
            w.tick,
            if castle {
                "城垣陷落"
            } else {
                "沙场殉阵"
            },
            full,
        );
        let elegy = entry(
            w.tick,
            if castle {
                ChronicleEntryKind::Landmark
            } else {
                ChronicleEntryKind::Battle
            },
            vec![d.owner_id],
            format!("{}·挽歌", d.title),
            detail,
            Some((x, y)),
        );
        self.fallen.push(d);
        self.fallen.sort_by_key(merit);
        self.fallen.truncate(24);
        Some(elegy)
    }
    pub fn visible(&self, id: i32, seen: &BTreeSet<u32>) -> Vec<HeroicDossier> {
        let mut rows: Vec<_> = self
            .living
            .values()
            .filter(|d| d.owner_id == id || seen.contains(&d.entity_id))
            .collect();
        rows.sort_by_key(|d| (d.owner_id != id, merit(d)));
        rows.into_iter().take(16).cloned().collect()
    }
    pub fn report(&self) -> Vec<HeroicDossier> {
        let mut rows: Vec<_> = self
            .living
            .values()
            .chain(self.fallen.iter())
            .cloned()
            .collect();
        rows.sort_by_key(merit);
        rows.truncate(24);
        if let Some(fallen) = self.fallen.first()
            && rows.iter().all(|d| d.fallen_tick.is_none())
            && let Some(last) = rows.last_mut()
        {
            *last = fallen.clone();
        }
        rows
    }
}
