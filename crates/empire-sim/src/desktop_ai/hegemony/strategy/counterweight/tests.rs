use super::super::super::{
    Profiles,
    army::Task,
    objective_tests::{district_scene, enemy},
    objectives,
};
use super::*;
use crate::desktop_ai::diplomacy::Controller;
use empire_contracts::generated::{SIM_TPS, SimCommand, SimCommandProposeTermsKind};

fn frontier() -> (PlayerView, Personality) {
    let mut v = district_scene().world().desktop_player_view(0).unwrap();
    let policy = Profiles::default().for_civilization(&v.civ_id);
    v.team = 0;
    v.other_players = vec![enemy(1, None), enemy(2, None)];
    v.other_players[1].power = 200;
    v.tick = policy.mobilize_ticks + 2 * SIM_TPS;
    v.treaty_remaining_ticks = 0;
    v.diplomacy_locked = false;
    v.military_delegated = true;
    v.resources.gold = 2500;
    let border = &mut v.regions.as_mut().unwrap()[1];
    border.owner_player_id = Some(1);
    border.controller_player_id = Some(2);
    (v, policy)
}

#[test]
fn a_visible_invasion_changes_the_target_and_buys_one_flank() {
    let (v, policy) = frontier();
    let mut plan = Intent {
        rival: Some(1),
        ..Default::default()
    };
    let partner = plan.counterweight(&v, policy, true).unwrap();
    assert_eq!((partner, plan.rival, plan.intercept), (1, Some(2), false));
    let target = objectives::target(&v, &[], plan, &Default::default(), None, Some(&[]), &[]);
    assert!(matches!(target, Some((Task::Take { region, .. }, _)) if region == "frontier"));
    let mut ai = Controller::new(Default::default());
    let mut orders = Vec::new();
    ai.secure_flank(&v, partner, &mut orders);
    assert!(matches!(
        orders.as_slice(),
        [SimCommand::ProposeTerms {
            kind: SimCommandProposeTermsKind::Peace,
            target_player_id: 1,
            subject_id: 0,
            ..
        }]
    ));
    let mut resumed: Controller =
        serde_json::from_value(serde_json::to_value(ai).unwrap()).unwrap();
    orders.clear();
    resumed.secure_flank(&v, partner, &mut orders);
    assert!(orders.is_empty());
}

#[test]
fn a_scout_contact_does_not_close_another_front_but_occupation_can() {
    let (mut v, _) = frontier();
    let mut ai = Controller::new(Default::default());
    let offer = SimCommand::ProposeTerms {
        player_id: 0,
        queued: None,
        target_player_id: 2,
        subject_id: 0,
        kind: SimCommandProposeTermsKind::Peace,
    };
    let mut orders = vec![offer.clone()];
    ai.keep_fronts_open(&v, &mut orders);
    assert!(orders.is_empty());
    v.regions.as_mut().unwrap()[1].owner_player_id = Some(0);
    orders.push(offer);
    ai.keep_fronts_open(&v, &mut orders);
    assert_eq!(orders.len(), 1);
}

#[test]
fn a_border_replaces_an_unseen_campaign_but_only_a_real_threat_can_buy_peace() {
    let (mut v, policy) = frontier();
    v.regions.as_mut().unwrap()[1].controller_player_id = Some(1);
    let mut plan = Intent {
        rival: Some(2),
        ..Default::default()
    };
    assert_eq!(plan.counterweight(&v, policy, true), None);
    assert_eq!(plan.rival, Some(1));
    v.other_players[1].power = 100_000;
    v.visible_attackers.push(2);
    assert_eq!(plan.counterweight(&v, policy, true), None);
    assert_eq!(plan.rival, Some(1));
}

#[test]
fn no_intervention_on_an_old_flag_or_in_a_two_team_war() {
    let (v, policy) = frontier();
    for case in 0..8 {
        let mut frozen = v.clone();
        match case {
            0 => {
                let tile = &frozen.regions.as_ref().unwrap()[1].capture_tile;
                let mut fog = frozen.fog.to_vec();
                fog[(tile.y * frozen.map_width + tile.x) as usize] = 1;
                frozen.fog = fog.into();
            }
            1 => frozen.other_players[1].team = 1,
            2 => frozen.other_players[0].overlord_id = Some(2),
            3 => frozen.diplomacy_locked = true,
            4 => frozen.other_players[1].has_truce = true,
            5 => frozen.other_players[1].their_stance = DiplomaticStance::Ally,
            6 => frozen.other_players[1].power = frozen.other_players[0].power,
            _ => frozen.treaty_remaining_ticks = 1,
        }
        let mut plan = Intent::default();
        assert_eq!(plan.counterweight(&frozen, policy, true), None);
        assert_eq!(plan, Intent::default(), "case {case}");
    }
}

#[test]
fn an_actual_third_party_clock_opens_a_paid_truce_not_a_victory_team() {
    use crate::{desktop_ai::coordinator::Coordinator, engine::Engine};
    use empire_contracts::generated::StartingResourcesMode;
    use serde_json::json;

    // Two northern cities at war. The southeastern army stands on the
    // fourth, neutral flag. Let it take the lead before the first council.
    let fixture = district_scene();
    let mut cfg = fixture.world().config.clone();
    cfg.diplomacy_locked = Some(false);
    cfg.starting_resources_mode = Some(StartingResourcesMode::High);
    cfg.players = (0..3)
        .map(|id| {
            let mut p = cfg.players[0].clone();
            p.player_id = id;
            p.team = id;
            p.color_index = id;
            p.is_ai = true;
            p
        })
        .collect();
    cfg.map.placements = serde_json::from_value(json!([
        {"defId":"militia","ownerId":2,"tileX":4,"tileY":18}
    ]))
    .unwrap();
    cfg.map.player_starts = serde_json::from_value(json!([
        {"playerIndex":0,"tileX":4,"tileY":4},
        {"playerIndex":1,"tileX":18,"tileY":4},
        {"playerIndex":2,"tileX":18,"tileY":18}
    ]))
    .unwrap();
    let indices: Vec<_> = (0..cfg.map.width * cfg.map.height)
        .map(|i| i32::from(i % cfg.map.width >= 12) + 2 * i32::from(i / cfg.map.width >= 12))
        .collect();
    let flags: Vec<_> = [(4, 4), (18, 4), (4, 18), (18, 18)]
        .into_iter()
        .enumerate()
        .map(|(i, (x, y))| {
            json!({
                "id": format!("site-{i}"), "name":format!("Site {i}"),
                "captureTile":{"x":x,"y":y},
                "values":[{"kind":"strategic_pass","tile":{"x":x,"y":y}}]
            })
        })
        .collect();
    cfg.map.territory = Some(
        serde_json::from_value(json!({
            "tileRegionIndices": indices, "regions": flags
        }))
        .unwrap(),
    );
    let mut game = Engine::new(fixture.world().registry.clone(), cfg).unwrap();
    game.install_gameplay_systems();
    for _ in 0..128 {
        game.step(&[]);
    }
    assert_eq!(
        game.world().hegemony_countdowns().next().unwrap().player_id,
        2
    );
    let mut delegates = Coordinator::new(game.world()).unwrap();
    let mut funded = false;
    for _ in 0..16 {
        let orders = delegates.decide(game.world(), &[], &[], None, |_| false);
        game.step(&orders);
        funded |= game.world().terms_offers.values().any(|offer| {
            offer.from_player_id == 0
                && offer.to_player_id == 1
                && offer.subject_id == 0
                && offer
                    .regional_terms
                    .as_ref()
                    .is_some_and(|t| t.tribute_by_region.iter().flatten().any(|p| p.gold > 0))
        });
    }
    assert!(funded, "the proposer must pay for the respite");
    for seat in 0..2 {
        let v = game.player_view(seat).unwrap();
        let peer = v
            .other_players
            .iter()
            .find(|s| s.player_id == 1 - seat)
            .unwrap();
        assert!(peer.has_truce);
        assert_eq!(peer.our_stance, DiplomaticStance::Neutral);
        assert_ne!(peer.team, v.team);
        assert_eq!(v.diplomacy[&2], DiplomaticStance::Enemy);
    }
    assert_eq!(
        game.world().hegemony_countdowns().next().unwrap().player_id,
        2
    );
    assert!(game.world().terms_offers.is_empty());
}
