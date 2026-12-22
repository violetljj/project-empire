use std::collections::BTreeSet;

use empire_contracts::generated::{
    AgeId, DesktopHudNotice, DesktopHudNoticeKind as Kind, SimEvent, Vec2i,
};
use empire_sim::engine::World;

const LIMIT: usize = 5;

pub(super) struct Notices {
    next_id: i32,
    researched: BTreeSet<String>,
    pub recent: Vec<DesktopHudNotice>,
    pub last_under_attack: Option<Vec2i>,
}

impl Notices {
    pub(super) fn new(world: &World, seat: i32) -> Self {
        Self {
            next_id: 1,
            researched: world
                .players
                .get(&seat)
                .map(|p| p.researched_tech_ids.clone())
                .unwrap_or_default(),
            recent: Vec::with_capacity(LIMIT),
            last_under_attack: None,
        }
    }

    pub(super) fn observe(&mut self, world: &World, seat: i32, events: &[SimEvent]) {
        let Some(player) = world.players.get(&seat) else {
            return;
        };
        for event in events {
            match event {
                SimEvent::UnderAttack {
                    player_id, x, y, ..
                } if *player_id == seat => {
                    let at = Vec2i { x: *x, y: *y };
                    self.last_under_attack = Some(at.clone());
                    self.push(Kind::UnderAttack, "我方正在遭受攻击".into(), Some(at));
                }
                SimEvent::CommandRejected {
                    player_id, reason, ..
                } if *player_id == seat => {
                    let text = if reason == "outside_influence" {
                        outside_influence(world, seat)
                    } else {
                        rejection(reason).into()
                    };
                    self.push(Kind::Rejected, text, None);
                }
                SimEvent::AgeAdvanced {
                    player_id, new_age, ..
                } if *player_id == seat => {
                    let age = match new_age {
                        AgeId::Dark => "黑暗时代",
                        AgeId::Feudal => "封建时代",
                        AgeId::Castle => "城堡时代",
                        AgeId::Imperial => "帝王时代",
                    };
                    self.push(Kind::AgeUp, format!("已进入{age}"), None);
                }
                SimEvent::BuildingCompleted {
                    owner_id,
                    entity_id,
                    def_id,
                    ..
                } if *owner_id == seat => {
                    let name = world
                        .definition(seat, def_id)
                        .map_or("建筑", |def| def.display_name.as_str());
                    let at = world
                        .entities
                        .get(*entity_id)
                        .map(|e| Vec2i { x: e.x, y: e.y });
                    self.push(Kind::Built, format!("{name}已建成"), at);
                }
                _ => {}
            }
        }
        // Research completion is represented by the authoritative set of researched techs.
        if self.researched.len() != player.researched_tech_ids.len() {
            let completed: Vec<_> = player
                .researched_tech_ids
                .difference(&self.researched)
                .cloned()
                .collect();
            for id in completed {
                let name = world
                    .table_row("techs", &id)
                    .and_then(|tech| tech["displayName"].as_str())
                    .unwrap_or("科技");
                self.push(Kind::ResearchDone, format!("{name}研究完成"), None);
            }
            self.researched.clone_from(&player.researched_tech_ids);
        }
    }

    pub(super) fn continue_ids_from(&mut self, previous: &Self) {
        self.next_id = previous.next_id;
    }

    pub(super) fn push(&mut self, kind: Kind, text: String, at: Option<Vec2i>) {
        let id = self.next_id;
        let Some(next) = id.checked_add(1) else {
            return;
        };
        self.next_id = next;
        if self.recent.len() == LIMIT {
            // A simultaneous block of house completions can otherwise bury a
            // refusal or raid before the next WebView publication. Retire old
            // news eventually even in a town that only builds.
            let retire = if kind == Kind::Built && id - self.recent[0].id < (LIMIT * 2) as i32 {
                self.recent.iter().position(|row| row.kind == Kind::Built).unwrap_or(0)
            } else {
                0
            };
            self.recent.remove(retire);
        }
        self.recent.push(DesktopHudNotice { id, kind, text, at });
    }
}

fn outside_influence(world: &World, seat: i32) -> String {
    let Some(rule) = empire_sim::mechanics::civilization_mechanics(world, seat)
        .and_then(|rules| rules.influence)
    else {
        return "整座建筑都要在己方建设范围内".into();
    };
    let mut sources = rule
        .anchors
        .iter()
        .filter_map(|anchor| world.definition(seat, &anchor.building_def_id))
        .map(|def| def.display_name.as_str())
        .collect::<Vec<_>>();
    if rule.terrain_anchors.iter().flatten().next().is_some() {
        sources.push("水域");
    }
    if sources.is_empty() {
        return "整座建筑都要在己方建设范围内".into();
    }
    format!(
        "超出建设范围。请靠近{}，让整块地都在范围内",
        sources.join("或")
    )
}

fn rejection(reason: &str) -> &'static str {
    match reason {
        "treaty_zone" => "条约区域内禁止建造",
        "invalid_placement" => "此处无法放置建筑",
        "insufficient_resources" => "资源不足",
        "insufficient_fame" => "可用名望不足，无法招募英雄",
        "tribute_requires_temple" => "必须在己方神殿加建",
        "invalid_temple_stage" => "只能按顺序加建下一层神殿",
        "temple_busy" => "神殿已有生产或加建任务",
        "tribute_requires_captives" => "这座神殿收押的俘虏不足",
        "invalid_captive" | "captive_not_held" => "俘虏尚未押到或已不在己方祭坛",
        "invalid_market" => "请选择已完工的己方市场",
        "mercenary_offer_unavailable" => "这组雇佣兵已售出或报价已刷新",
        "population_limit" => "人口空间不足",
        "no_spawn_space" => "建筑周围没有足够的到场空间",
        "Reinforcement unavailable" => "编队暂时无法补员",
        "Residents are born in houses" => "居民由住宅自然增长",
        "This match does not use resident workplaces" => "本局未启用居民工位",
        "Invalid resident order, workplace or draft group" => {
            "居民指令不可用，请检查工位或征召队伍"
        }
        "Residents work and deliver through their workplaces" => "居民通过工位生产和运送物资",
        _ => "当前无法执行这条指令",
    }
}

#[cfg(test)]
#[test]
fn notices_localize_local_events_and_keep_only_the_last_five() {
    use std::sync::Arc;

    use crate::blackwood;
    use empire_sim::engine::Engine;

    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    let mut notices = Notices::new(engine.world(), 0);
    let world = engine.world_mut();
    let building = world
        .entities
        .iter()
        .find(|e| e.owner_id == 0 && e.def_id == "town_center")
        .unwrap()
        .id;
    notices.observe(
        world,
        0,
        &[
            SimEvent::UnderAttack {
                tick: 1,
                player_id: 0,
                entity_id: building,
                x: 900,
                y: 1700,
            },
            SimEvent::CommandRejected {
                tick: 1,
                player_id: 1,
                reason: "invalid_placement".into(),
            },
            SimEvent::CommandRejected {
                tick: 1,
                player_id: 0,
                reason: "insufficient_resources".into(),
            },
            SimEvent::AgeAdvanced {
                tick: 1,
                player_id: 0,
                new_age: AgeId::Feudal,
            },
            SimEvent::BuildingCompleted {
                tick: 1,
                owner_id: 0,
                entity_id: building,
                def_id: "town_center".into(),
            },
        ],
    );
    assert_eq!(
        notices.recent.iter().map(|n| n.kind).collect::<Vec<_>>(),
        [Kind::UnderAttack, Kind::Rejected, Kind::AgeUp, Kind::Built]
    );
    assert_eq!(notices.recent[1].text, "资源不足");
    assert_eq!(notices.recent[2].text, "已进入封建时代");
    world
        .players
        .get_mut(&0)
        .unwrap()
        .researched_tech_ids
        .insert("wheelbarrow".into());
    notices.observe(world, 0, &[]);
    assert_eq!(notices.recent.last().unwrap().kind, Kind::ResearchDone);
    notices.observe(
        world,
        0,
        &[SimEvent::CommandRejected {
            tick: 2,
            player_id: 0,
            reason: "unknown".into(),
        }],
    );
    assert_eq!(
        notices.recent.iter().map(|n| n.id).collect::<Vec<_>>(),
        [2, 3, 4, 5, 6]
    );
    assert_eq!(notices.last_under_attack, Some(Vec2i { x: 900, y: 1700 }));
    for _ in 0..7 {
        notices.push(Kind::Built, "民居已建成".into(), None);
    }
    assert!(notices.recent.iter().any(|row| row.id==6 && row.kind==Kind::Rejected));
    assert!(notices.recent.windows(2).all(|pair|pair[0].id<pair[1].id));
    assert_eq!(notices.recent.last().unwrap().id,13);
}
