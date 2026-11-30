use super::{StrategicOperation, operation, soldiers, unavailable_target};
use crate::ai::battlefield::movement_speed;
use crate::ai::scout_memory::position;
use crate::ai::{TacticalFrame, can_storm, has_tag, primary_weapon};
use crate::engine::VisibleEntityView as Unit;
use crate::math::dist_milli;
use empire_contracts::generated::{
    AgeId, CampaignDirectiveKind as Directive, EntityKind, ResourceType,
    StrategicIntentGoal as Goal, Vec2i,
};

struct Choice<'a> {
    goal: Goal,
    score: i64,
    reason: String,
    site: Option<&'a Unit>,
    owner: Option<i32>,
    breach: bool,
}

pub(super) fn ordinary<'a>(
    frame: &'a TacticalFrame<'_>,
    sees: &impl Fn(&Vec2i) -> bool,
    known: Option<&'a Unit>,
) -> StrategicOperation {
    let view = frame.view;
    let origin = frame.home.or_else(|| frame.army.first().copied());
    let fit: Vec<_> = frame
        .army
        .iter()
        .copied()
        .filter(|u| i64::from(u.hp) * 2 >= i64::from(u.max_hp))
        .collect();
    let ready = fit.len() as i64;
    let mobile = fit
        .iter()
        .filter(|u| {
            frame
                .definition(u)
                .is_some_and(|def| movement_speed(def) >= 100)
        })
        .count() as i64;
    let mut best = Choice {
        goal: Goal::FortifyFrontier,
        score: 30 + (5 - ready).max(0) * 4,
        reason: "外线机会不足以承担出兵风险，留守集结点并持续侦察。".into(),
        site: None,
        owner: None,
        breach: false,
    };
    let mut offer = |goal, mut score, reason, site: Option<&'a Unit>, owner| {
        let mut breach = false;
        if let Some(site) = site {
            let Some(origin) = origin else {
                return;
            };
            let (from, to) = (position(origin), position(site));
            if !sees(&to) && known.is_none_or(|known| !std::ptr::eq(known, site)) {
                return;
            }
            if !frame.safe_leg(&from, &to) {
                let storm = goal == Goal::ImperialPush
                    && frame.enemy_definition(site).is_some_and(|def| {
                        def.kind == EntityKind::Building && primary_weapon(def).is_some()
                    })
                    && can_storm(frame, &fit, site)
                    && frame.forts.safe_leg(&from, &to, Some(site.id));
                if !storm {
                    return;
                }
                breach = true;
            }
            let guards = soldiers(frame, site, 6500).len();
            if guards >= 4.max((fit.len() * 3).div_ceil(4)) {
                return;
            }
            score -= (dist_milli(from.x, from.y, to.x, to.y) / 2000).min(30)
                + guards as i64 * if goal == Goal::RaidTrade { 12 } else { 6 };
        }
        if score > best.score
            || score == best.score
                && site
                    .zip(best.site)
                    .is_some_and(|(new, old)| new.id < old.id)
        {
            best = Choice {
                goal,
                score,
                reason,
                site,
                owner,
                breach,
            };
        }
    };
    let gold = i64::from(view.resources.gold);
    if gold < 180 {
        let urgency = 55 + (180 - gold) / 3;
        offer(
            Goal::SecureGold,
            urgency - 25,
            format!("国库仅余{gold}金，先侦察可投入开采的矿区。"),
            None,
            None,
        );
        for mine in frame.resources.reports() {
            let Some(def) = frame.definition(mine) else {
                continue;
            };
            if def
                .resource_node
                .as_ref()
                .is_some_and(|r| r.resource_type == ResourceType::Gold)
                && mine.resource_remaining.is_some_and(|n| n != 0)
            {
                offer(
                    Goal::SecureGold,
                    urgency + if has_tag(def, "rich_resource") { 12 } else { 0 },
                    format!("国库仅余{gold}金，掩护已侦察的矿区开采。"),
                    Some(mine),
                    None,
                );
            }
        }
    }
    let memory = known.filter(|known| !view.visible_enemies.iter().any(|e| e.id == known.id));
    for site in view
        .visible_objectives
        .iter()
        .chain(&view.visible_enemies)
        .chain(memory)
    {
        let Some(def) = frame.enemy_definition(site) else {
            continue;
        };
        let owner = site
            .waystation_owner_id
            .or(site.sacred_owner_id)
            .unwrap_or(site.owner_id);
        if view.mutually_allied(owner) || owner >= 0 && unavailable_target(frame, owner, false) {
            continue;
        }
        if def.is_trade_waystation == Some(true)
            || has_tag(def, "sacred_site")
            || def.footprint.is_gate
        {
            offer(
                Goal::SeizeChoke,
                54 + (3 * ready).min(24),
                "争夺已侦察的通道，掩护后续部队。".into(),
                Some(site),
                Some(owner),
            );
        }
        if site.owner_id < 0 {
            continue;
        }
        if ready >= 2 && has_tag(def, "trade") {
            offer(
                Goal::RaidTrade,
                77 + (8 * mobile).min(32),
                "敌方商车已暴露，调动分队截断运货路线。".into(),
                Some(site),
                Some(owner),
            );
        }
        let town = def.kind == EntityKind::Building;
        if (ready >= 10 || ready >= 6 && view.age == AgeId::Imperial)
            && (primary_weapon(def).is_some() && def.gatherer.is_none()
                || town && def.production.is_some())
        {
            let reason = if town {
                "敌方生产设施已经暴露，集结主力逐段推进。"
            } else {
                "前线已确认敌军位置，依托现有军团逐段推进。"
            };
            offer(
                Goal::ImperialPush,
                45 + (ready * 2).min(45) + if town { 15 } else { 0 },
                reason.into(),
                Some(site),
                Some(owner),
            );
        }
    }
    let (title, action) = match best.goal {
        Goal::SecureGold => ("优先保障矿区供金", Some(Directive::SeizeHold)),
        Goal::RaidTrade => ("截断敌方商道", Some(Directive::RaidEconomy)),
        Goal::SeizeChoke => ("控制边境要冲", Some(Directive::SeizeHold)),
        Goal::ImperialPush => ("集结主力向前线推进", Some(Directive::SeizeHold)),
        _ => ("稳住本阵，侦察前线", None),
    };
    let point = best
        .site
        .or_else(|| frame.home.filter(|_| best.goal == Goal::FortifyFrontier))
        .map(position);
    let mut next = operation(
        view.tick,
        best.goal,
        title,
        &best.reason,
        "若目标区被重兵封锁或主城告急，收兵回防。",
        point,
        best.owner,
    );
    next.site = best.site.cloned();
    next.breach_target = best.site.filter(|_| best.breach).cloned();
    next.field_kind = best.site.and(action);
    next
}
