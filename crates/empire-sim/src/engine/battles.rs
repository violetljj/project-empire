use super::{
    Entity, World,
    chronicle::{Chronicle, entry, name, resource},
    heroes::distance_sq,
};
use empire_contracts::generated::*;
use std::collections::{BTreeMap, BTreeSet};
#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Battles {
    battles: Vec<Battle>,
    raids: Vec<Raid>,
    cargo: BTreeMap<u32, (ResourceType, i32)>,
    pub sites: Vec<HistoricalLandmark>,
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Raid {
    tick: u32,
    x: i32,
    y: i32,
    sides: [i32; 2],
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Battle {
    start: u32,
    last: u32,
    sides: [i32; 2],
    losses: [i32; 2],
    x: i32,
    y: i32,
    sum_x: i64,
    sum_y: i64,
    frozen: i32,
    marked: bool,
    crossing: bool,
    entry: Option<u32>,
}
impl Battle {
    fn open(&self, tick: u32) -> bool {
        tick - self.last <= 240 && tick - self.start <= 700
    }
}
fn mark(
    sites: &mut Vec<HistoricalLandmark>,
    w: &World,
    kind: HistoricalLandmarkKind,
    x: i32,
    y: i32,
    players: Vec<i32>,
) {
    if sites.len() >= 12
        || sites
            .iter()
            .any(|s| s.kind == kind && distance_sq(x, y, s.x, s.y) < 196_000_000)
    {
        return;
    }
    let (tx, ty) = (x.div_euclid(1000), y.div_euclid(1000));
    let (m, n) = (w.map.width, w.map.height);
    let index = (ty * m + tx) as usize;
    let ground = w
        .map
        .terrain
        .get(index)
        .copied()
        .unwrap_or(TerrainType::Grass);
    let (dx, dy) = ((2 * tx + 1 - m) * n, (2 * ty + 1 - n) * m);
    let bearing = if dx.abs() * 5 < m * n && dy.abs() * 5 < m * n {
        "中"
    } else if dx.abs() >= dy.abs() {
        if dx < 0 { "西" } else { "东" }
    } else if dy < 0 {
        "北"
    } else {
        "南"
    };
    let terrain = if w.map.elevation.get(index).is_some_and(|v| *v >= 3) {
        "岭"
    } else {
        match ground {
            TerrainType::Grass => "原",
            TerrainType::Meadow => "甸",
            TerrainType::Dirt => "陌",
            TerrainType::Sand => "沙",
            TerrainType::Rock => "岩",
            TerrainType::ShallowWater => "津",
            TerrainType::DeepWater => "浦",
            TerrainType::Snow => "雪岭",
        }
    };
    use HistoricalLandmarkKind as K;
    let (key, endings) = match kind {
        K::Battlefield => ("battlefield", ["断戟台", "古战场", "埋锋岗"]),
        K::FallenCitadel => ("fallen_citadel", ["孤城旧垒", "残堞台", "遗壁关"]),
        K::TradeCrossroad => ("trade_crossroad", ["断商古道", "劫金驿口", "失辎亭"]),
        K::WinterCrossing
            if matches!(ground, TerrainType::ShallowWater | TerrainType::DeepWater) =>
        {
            ("winter_crossing", ["冰河渡", "寒江津", "折戟渡"])
        }
        K::WinterCrossing => ("winter_crossing", ["霜刃关", "寒锋营", "折戟隘"]),
    };
    let serial = sites.len() + 1;
    let mut name = format!("{bearing}{terrain}{}", endings[(serial - 1) % 3]);
    if sites.iter().any(|s| s.name == name) {
        let stem = "甲乙丙丁戊己庚辛壬癸子丑"
            .chars()
            .nth(serial - 1)
            .expect("limited archive");
        name = format!("{name}·{stem}址");
    }
    sites.push(HistoricalLandmark {
        id: format!("{key}-{serial}"),
        tick: w.tick,
        name,
        kind,
        x,
        y,
        player_ids: players,
    });
}
impl Battles {
    pub fn before_combat(&mut self, w: &World) {
        self.cargo.clear();
        for e in w.entities.iter().filter(|e| {
            e.trade_gold_carried > 0 && w.get_def_for_entity(e).tags.iter().any(|t| t == "trade")
        }) {
            let kind = e.trade_cargo_resource.unwrap_or(ResourceType::Gold);
            let value = if kind == ResourceType::Stone {
                e.trade_gold_carried * 75 / 100
            } else {
                e.trade_gold_carried
            };
            let loot = value / 2;
            if loot > 0 {
                self.cargo.insert(e.id, (kind, loot));
            }
        }
    }
    pub fn expire(&mut self, tick: u32) {
        self.battles.retain(|b| b.open(tick));
    }
    fn raid(&mut self, w: &World, e: &Entity, sides: [i32; 2]) {
        if self.sites.len() >= 12 {
            return;
        }
        self.raids.retain(|r| w.tick - r.tick <= 3600);
        let mut players = BTreeSet::from(sides);
        let mut count = 0;
        for r in self
            .raids
            .iter()
            .filter(|r| distance_sq(e.x, e.y, r.x, r.y) <= 81_000_000)
        {
            count += 1;
            players.extend(r.sides);
        }
        self.raids.push(Raid {
            tick: w.tick,
            x: e.x,
            y: e.y,
            sides,
        });
        if count >= 2 {
            mark(
                &mut self.sites,
                w,
                HistoricalLandmarkKind::TradeCrossroad,
                e.x,
                e.y,
                players.into_iter().collect(),
            );
        }
    }
    pub fn kill(&mut self, c: &mut Chronicle, w: &World, attacker: i32, v: &Entity, hostile: bool) {
        let def = w.get_def_for_entity(v);
        let owner = v.owner_id;
        let opposed = attacker != owner
            && w.players
                .get(&attacker)
                .is_some_and(|p| p.stance(owner) != DiplomaticStance::Ally);
        if let Some(&(kind, loot)) = self.cargo.get(&v.id)
            && opposed
            && v.trade_gold_carried == 0
            && def.tags.iter().any(|t| t == "trade")
        {
            let details = format!(
                "{}截获{}的商车，夺取 {loot} {}。",
                name(w, attacker),
                name(w, owner),
                resource(kind)
            );
            c.keep(
                entry(
                    w.tick,
                    ChronicleEntryKind::Raid,
                    vec![attacker, owner],
                    "商道劫掠",
                    details,
                    Some((v.x, v.y)),
                ),
                1,
            );
            self.raid(w, v, [attacker, owner]);
        }
        if opposed
            && def.kind == EntityKind::Building
            && v.is_complete
            && def
                .tags
                .iter()
                .any(|t| matches!(t.as_str(), "town_center" | "castle" | "landmark" | "wonder"))
        {
            let details = format!(
                "{}攻陷了{}的{}。",
                name(w, attacker),
                name(w, owner),
                def.display_name
            );
            c.keep(
                entry(
                    w.tick,
                    ChronicleEntryKind::Landmark,
                    vec![attacker, owner],
                    format!("{}陷落", def.display_name),
                    details,
                    Some((v.x, v.y)),
                ),
                4,
            );
            mark(
                &mut self.sites,
                w,
                HistoricalLandmarkKind::FallenCitadel,
                v.x,
                v.y,
                vec![attacker, owner],
            );
        }
        if hostile && def.kind == EntityKind::Unit {
            self.casualty(w, c, attacker, v);
        }
    }
    fn casualty(&mut self, w: &World, c: &mut Chronicle, attacker: i32, v: &Entity) {
        let sides = [attacker.min(v.owner_id), attacker.max(v.owner_id)];
        let i = self
            .battles
            .iter()
            .position(|b| {
                b.sides == sides && b.open(w.tick) && distance_sq(v.x, v.y, b.x, b.y) <= 81_000_000
            })
            .unwrap_or_else(|| {
                self.battles.push(Battle {
                    start: w.tick,
                    last: w.tick,
                    sides,
                    losses: [0; 2],
                    x: v.x,
                    y: v.y,
                    sum_x: 0,
                    sum_y: 0,
                    frozen: 0,
                    marked: false,
                    crossing: false,
                    entry: None,
                });
                self.battles.len() - 1
            });
        let b = &mut self.battles[i];
        b.last = w.tick;
        b.sum_x += i64::from(v.x);
        b.sum_y += i64::from(v.y);
        b.frozen += i32::from(w.nav.water_frozen);
        b.losses[usize::from(v.owner_id != sides[0])] += 1;
        let total = b.losses[0] + b.losses[1];
        if total < 6 || b.losses.contains(&0) {
            return;
        }
        let xy = (
            (b.sum_x / i64::from(total)) as i32,
            (b.sum_y / i64::from(total)) as i32,
        );
        let details = format!(
            "{}阵亡 {} 人，{}阵亡 {} 人。",
            name(w, sides[0]),
            b.losses[0],
            name(w, sides[1]),
            b.losses[1]
        );
        if total >= 10 && !b.marked {
            mark(
                &mut self.sites,
                w,
                HistoricalLandmarkKind::Battlefield,
                xy.0,
                xy.1,
                sides.to_vec(),
            );
            b.marked = true;
        }
        if b.frozen >= 6 && w.nav.water_frozen && !b.crossing {
            mark(
                &mut self.sites,
                w,
                HistoricalLandmarkKind::WinterCrossing,
                xy.0,
                xy.1,
                sides.to_vec(),
            );
            b.crossing = true;
        }
        if let Some(id) = b.entry {
            c.update_battle(id, details, xy.0, xy.1);
        } else {
            b.entry = c.keep(
                entry(
                    b.start,
                    ChronicleEntryKind::Battle,
                    sides.to_vec(),
                    "关键战役",
                    details,
                    Some(xy),
                ),
                3,
            );
        }
    }
}
