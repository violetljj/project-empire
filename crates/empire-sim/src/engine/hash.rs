use super::hash_entity::entity;
use super::{Player, World};
use crate::math::StateHasher;
use empire_contracts::generated::*;
use serde::Serialize;
pub(super) fn ints(h: &mut StateHasher, v: &[i32]) {
    for &i in v {
        h.write_int(i)
    }
}
pub(super) fn tag(h: &mut StateHasher, t: impl Serialize) {
    let wire = t
        .serialize(super::hash_tag::WireTag)
        .expect("unit enum wire name");
    h.write_string(wire);
}
pub(super) fn string(h: &mut StateHasher, s: &Option<String>) {
    h.write_string(s.as_deref().unwrap_or(""))
}
pub(super) fn id(v: Option<u32>) -> i32 {
    v.map_or(-1, |i| i as i32)
}
pub(super) fn point(h: &mut StateHasher, p: Option<&Vec2i>) {
    ints(h, &[p.map_or(-1, |p| p.x), p.map_or(-1, |p| p.y)])
}
pub(super) fn resources(h: &mut StateHasher, r: &ResourceBundle) {
    ints(h, &[r.food, r.wood, r.gold, r.stone])
}
fn player(h: &mut StateHasher, p: &Player, w: &World) {
    h.write_int(p.player_id);
    resources(h, &p.resources);
    h.write_int(p.population);
    tag(h, p.age);
    ints(h, &[p.defeated as i32, p.auto_reseed_farms as i32]);
    if p.auto_shelter_villagers {
        h.write_string("auto_shelter");
        crate::economy::hash_auto_shelter(h, w.shelter_watches.get(&p.player_id))
    }
    h.write_int(p.autopilot_enabled as i32);
    tag(h, p.autopilot_difficulty);
    tag(h, p.autopilot_mode.unwrap_or(AutopilotMode::Full));
    if let Some(d) = &p.campaign_directive {
        h.write_string("campaign_directive");
        tag(h, d.kind);
        ints(
            h,
            &[
                d.x,
                d.y,
                d.radius_tiles,
                d.retreat_loss_pct,
                d.avoid_castles as i32,
                d.issued_tick,
                d.initial_army_count,
            ],
        );
    }
    h.write_int(p.civ_kill_counter);
    for (k, &n) in &p.civ_kill_progress {
        h.write_string("kill_rule");
        h.write_string(k);
        h.write_int(n)
    }
    ints(
        h,
        &[
            p.civ_attack_buff_ticks,
            p.civ_attack_buff_pct,
            p.market_fee_percent.unwrap_or(-1),
            p.prestige,
        ],
    );
    string(h, &p.active_edict_id);
    ints(h, &[p.active_edict_ticks, p.edict_cooldown_ticks]);
    string(h, &p.economic_policy_id);
    h.write_int(p.policy_cooldown_ticks);
    string(h, &p.doctrine_id);
    ints(h, &[p.prosperity_score, p.prosperity_tier]);
    for age in ["dark", "feudal", "castle", "imperial"] {
        h.write_string(p.chosen_age_branches.get(age).map_or("", String::as_str))
    }
    for &id in w.players.keys() {
        tag(h, p.stance(id))
    }
    h.write_int(p.researched_tech_ids.len() as i32);
    for t in &p.researched_tech_ids {
        h.write_string(t)
    }
}
pub fn state_hash(w: &World) -> u32 {
    let mut h = StateHasher::default();
    ints(
        &mut h,
        &[
            w.tick as i32,
            w.entities.next_id() as i32,
            w.next_projectile_seq as i32,
        ],
    );
    tag(
        &mut h,
        w.config.victory_mode.unwrap_or(VictoryMode::Standard),
    );
    h.write_int(w.config.diplomacy_locked.unwrap_or(false) as i32);
    endgame(&mut h, w);
    ints(
        &mut h,
        &[
            w.game_over.is_some() as i32,
            w.market_prices.food,
            w.market_prices.wood,
            w.market_prices.stone,
            w.last_attack_alert_tick.len() as i32,
        ],
    );
    if !w.recent_flares.is_empty() {
        h.write_string("flares");
        h.write_int(w.recent_flares.len() as i32);
        for (f, ids) in &w.recent_flares {
            ints(&mut h, &[f.tick as i32, f.player_id, f.x, f.y]);
            tag(&mut h, f.intent);
            h.write_int(
                f.note
                    .as_ref()
                    .map_or(-1, |s| s.encode_utf16().count() as i32),
            );
            if let Some(n) = &f.note {
                h.write_string(n)
            }
            h.write_int(ids.len() as i32);
            for &id in ids {
                h.write_int(id)
            }
        }
    }
    if let Some(s) = &w.season {
        s.write_hash(&mut h)
    }
    if let Some(city) = &w.residents {
        h.write_string("desktop_v1");
        city.write_hash(&mut h);
    }
    if let Some(mechanics) = &w.mechanics {
        mechanics.write_hash(&mut h);
    }
    if let Some(regiments) = &w.regiments {
        regiments.write_hash(&mut h);
    }
    if let Some(territory) = &w.territory {
        territory.write_hash(w, &mut h);
    }
    w.delegation.write_hash(&mut h);
    if w.treaty_remaining_ticks > 0 {
        h.write_string("treaty");
        h.write_int(w.treaty_remaining_ticks)
    }
    if let Some(mode) = w.config.reveal_mode
        && mode != RevealMode::Normal
    {
        tag(&mut h, mode)
    }
    for (area, &t) in &w.last_attack_alert_tick {
        h.write_string(area);
        h.write_int(t as i32)
    }
    tag(&mut h, w.victory_countdown.as_ref().map(|c| c.kind));
    if let Some(c) = &w.victory_countdown {
        ints(
            &mut h,
            &[
                c.owner_player_id,
                c.owner_team,
                c.remaining_ticks,
                c.total_ticks,
            ],
        );
    }
    if w.flags.instant_build || w.flags.reveal_mode != RevealMode::Normal {
        h.write_string("debug_set_flags");
        h.write_int(w.flags.instant_build as i32);
        tag(&mut h, w.flags.reveal_mode);
    }
    for p in w.players.values() {
        player(&mut h, p, w)
    }
    for e in w.entities.iter() {
        if e.action != EntityActionState::Dead {
            entity(&mut h, e, w)
        }
    }
    h.write_int(w.projectiles.len() as i32);
    for s in &w.projectiles {
        if s.siege {
            h.write_string("siege-shot")
        }
        if s.ambush || s.flank_bonus {
            h.write_string("tactical-shot");
            ints(&mut h, &[s.ambush as i32, s.flank_bonus as i32])
        }
        h.write_int(s.id as i32);
        h.write_string(&s.kind);
        ints(
            &mut h,
            &[
                s.owner_id,
                s.source_entity_id as i32,
                id(s.target_entity_id),
                s.start_x,
                s.start_y,
                s.charge_bonus,
                s.target_x,
                s.target_y,
                s.elapsed_ticks,
                s.total_ticks,
                s.splash_radius_milli,
                s.source_elevation,
                s.friendly_fire as i32,
                s.damage_by_class.len() as i32,
            ],
        );
        for (k, &v) in &s.damage_by_class {
            h.write_string(k);
            h.write_int(v);
        }
    }
    if w.carried_farm_ids.is_empty() {
        return h.digest();
    }
    let mut farm = StateHasher::default();
    farm.write_int(h.digest() as i32);
    for (&worker, &site) in &w.carried_farm_ids {
        ints(&mut farm, &[worker as i32, site as i32]);
    }
    farm.digest()
}
fn endgame(h: &mut StateHasher, w: &World) {
    if w.next_terms_offer_id != 1 {
        h.write_string("terms");
        ints(h, &[w.next_terms_offer_id, w.terms_offers.len() as i32]);
        for (&id, o) in &w.terms_offers {
            ints(
                h,
                &[
                    o.id,
                    o.from_player_id,
                    o.to_player_id,
                    o.subject_id,
                    o.expires_tick,
                ],
            );
            tag(h, o.kind);
            ints(
                h,
                &[
                    o.tribute_rate_pct.unwrap_or(0),
                    w.human_terms_offer_ids.contains(&id) as i32,
                ],
            );
            let r = o.tribute.as_ref();
            ints(
                h,
                &[
                    r.and_then(|a| a.food).unwrap_or(0),
                    r.and_then(|a| a.wood).unwrap_or(0),
                    r.and_then(|a| a.gold).unwrap_or(0),
                    r.and_then(|a| a.stone).unwrap_or(0),
                ],
            );
        }
    }
    for p in w.players.values() {
        if p.war_weariness == 0
            && p.overlord_id.is_none()
            && p.last_hostile_killer_id.is_none()
            && p.truces.is_empty()
            && p.last_war_contact.is_empty()
            && p.vassal_tax_remainders.is_none()
        {
            continue;
        }
        h.write_string("war");
        ints(
            h,
            &[
                p.player_id,
                p.war_weariness,
                p.overlord_id.unwrap_or(-1),
                p.last_hostile_killer_id.unwrap_or(-1),
            ],
        );
        for m in [&p.truces, &p.last_war_contact] {
            h.write_int(m.len() as i32);
            for (&id, &n) in m {
                ints(h, &[id, n])
            }
        }
        if let Some(r) = &p.vassal_tax_remainders {
            resources(h, r)
        } else {
            ints(h, &[0; 4])
        }
    }
}
