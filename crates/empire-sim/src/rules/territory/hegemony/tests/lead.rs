use super::{Fixture, Hegemony, HegemonyThresholds, Region};
use crate::engine::Engine;

struct Contest {
    engine: Engine,
    regions: Vec<Region>,
    race: Hegemony,
    rule: HegemonyThresholds,
}

impl Contest {
    fn new(owners: &[Option<i32>]) -> Self {
        let Fixture {
            mut engine,
            regions,
            ..
        } = Fixture::working_route();
        let w = engine.world_mut();
        for id in 0..4 {
            let mut p = w.players[&0].clone();
            p.player_id = id;
            p.team = id;
            w.players.insert(id, p);
        }
        Self {
            engine,
            regions: owners
                .iter()
                .map(|owner| Region {
                    owner: *owner,
                    controller: *owner,
                    participants: vec![],
                    ..regions[0].clone()
                })
                .collect(),
            race: Hegemony::default(),
            rule: HegemonyThresholds {
                battle: None,
                economy: None,
                min_region_permille: Some(428),
                diplomatic_hold_ticks: Some(6),
                diplomatic_lead_decay: Some(2),
                diplomatic_council_tick: None,
            },
        }
    }

    fn step(&mut self) -> Option<i32> {
        self.race
            .step(self.engine.world(), &self.regions, Some(&self.rule), 500)
            .map(|s| s.0)
    }

    fn held(&self, seat: i32) -> i32 {
        self.race.seats[&seat].diplomatic_ticks
    }
    fn left(&self, seat: i32) -> Option<i32> {
        self.race.seats[&seat].diplomatic_countdown(Some(&self.rule), self.engine.world().tick)
    }
}

#[test]
fn council_forecast_rounds_up_and_never_rewards_a_tie() {
    let mut c = Contest::new(&[Some(0), Some(0), Some(1), None]);
    c.rule.diplomatic_council_tick = Some(3);
    c.rule.diplomatic_hold_ticks = Some(8);
    for (at, held, eta) in [(0, 1, 5), (1, 2, 4), (2, 3, 3), (3, 5, 2)] {
        assert_eq!(c.engine.world().tick, at);
        assert_eq!(c.step(), None);
        c.engine.world_mut().tick += 1;
        assert_eq!((c.held(0), c.left(0)), (held, Some(eta)));
        assert_eq!(c.race.seats[&0].reading.lead, "ahead");
    }
    c.regions[3].controller = Some(1);
    c.regions[3].owner = Some(1);
    assert_eq!(c.step(), None);
    assert_eq!((c.held(0), c.left(0)), (4, None));
    assert_eq!(c.race.seats[&0].reading.lead, "tied");
    c.regions[3].controller = None;
    assert_eq!(c.step(), None);
    assert_eq!(c.left(0), Some(1));
    assert_eq!(c.step(), Some(0));
}

#[test]
fn equal_three_flags_do_not_start_a_race_and_a_recapture_can_save_match_point() {
    let mut c = Contest::new(&[Some(0), Some(0), Some(0), Some(1), Some(1), Some(1), None]);
    for _ in 0..7 {
        assert_eq!(c.step(), None);
    }
    assert_eq!((c.left(0), c.left(1)), (None, None));
    c.regions[6].controller = Some(0); // 3.5:3
    for _ in 0..5 {
        assert_eq!(c.step(), None);
    }
    assert_eq!((c.left(0), c.left(1)), (Some(1), None));
    c.regions[6].controller = None;
    assert_eq!(c.step(), None);
    assert_eq!((c.left(0), c.held(0)), (None, 4)); // not a public clock
    let save = serde_json::to_vec(&c.race).unwrap();
    c.race = serde_json::from_slice(&save).unwrap();
    assert_eq!((c.left(0), c.held(0)), (None, 4));
    c.regions[6].controller = Some(1);
    assert_eq!(c.step(), None);
    assert_eq!((c.left(0), c.held(0), c.left(1)), (None, 2, Some(5)));
    assert_eq!(c.race.seats[&0].reading.lead, "behind");
    c.regions[6].controller = Some(0);
    for _ in 0..3 {
        assert_eq!(c.step(), None);
    }
    assert_eq!(c.step(), Some(0));
}

#[test]
fn no_foreign_claims_no_zombie_claims_and_allies_do_not_pool_territory() {
    let mut c = Contest::new(&[Some(0), Some(1), Some(2), Some(2), None]);
    c.engine.world_mut().players.get_mut(&0).unwrap().team = 1;
    c.regions[4].controller = Some(1); // 1+1.5 vs 2, allies not a sovereign
    c.step();
    assert_eq!((c.left(0), c.left(1), c.left(2)), (None, None, None));
    c.engine
        .world_mut()
        .players
        .get_mut(&1)
        .unwrap()
        .overlord_id = Some(3);
    c.engine
        .world_mut()
        .players
        .get_mut(&3)
        .unwrap()
        .overlord_id = Some(0);
    for _ in 0..4 {
        c.step();
    }
    assert_eq!(c.left(0), Some(2));
    c.regions[4].controller = None; // 2:2 is below 2.140
    c.step();
    assert_eq!((c.held(0), c.left(0)), (2, None));
    c.engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .overlord_id = Some(2);
    c.step();
    assert_eq!((c.held(0), c.left(2)), (0, Some(5)));
    c.engine.world_mut().players.get_mut(&2).unwrap().defeated = true;
    c.step();
    assert!(!c.race.seats.contains_key(&2));
}

#[test]
fn authored_consecutive_challenges_keep_their_own_reset_rule() {
    let mut c = Contest::new(&[Some(0), Some(0), Some(0), Some(1), Some(1)]);
    c.rule.min_region_permille = Some(600);
    c.rule.diplomatic_lead_decay = None;
    for _ in 0..5 {
        c.step();
    }
    c.regions[0].controller = None;
    assert_eq!(c.step(), None);
    assert_eq!(c.held(0), 0);
}
