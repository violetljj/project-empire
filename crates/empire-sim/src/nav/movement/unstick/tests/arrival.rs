use super::super::super::recovery::reached_slot;
use super::*;
use crate::nav::{MarchGroup, MarchOrder};

#[test]
fn only_the_true_final_slot_can_resolve_against_a_parked_friendly() {
    for (reason, done) in [
        ("ordinary", true),
        ("old rules", false),
        ("enemy", false),
        ("still moving", false),
        ("first delay", false),
        ("unoccupied goal", false),
        ("distant", false),
        ("attack", false),
        ("engaged", false),
        ("midway", false),
        ("single", false),
        ("not touching", false),
        ("overlapping", false),
    ] {
        let mut engine = arena();
        let w = engine.world_mut();
        w.nav.street_traffic = reason != "old rules";
        let id = put(w, "spearman", 8500, 8500, Some((8500, 8195)));
        let gap = match reason {
            "not touching" => 680,
            "overlapping" => 520,
            _ => 582,
        };
        let peer = put(w, "archer", 8500, 8500 - gap, None);
        let mut m = MovementSystem::default();
        m.collect(w, &mut |_| {});
        let p = m
            .movers
            .iter()
            .find(|b| b.a.id == id as i32)
            .unwrap()
            .profile;
        let goal = Vec2i {
            x: 8500,
            y: match reason {
                "unoccupied goal" => 8805,
                "distant" => 7900,
                _ => 8195,
            },
        };
        let group = Arc::new(MarchGroup {
            id: 3,
            size: if reason == "single" { 1 } else { 7 },
            target: goal.clone(),
            facing: Vec2i { x: 0, y: -1000 },
            arrival_facing_milli_deg: None,
            attack_move: reason == "attack",
        });
        m.march.orders.insert(
            id,
            MarchOrder {
                serial: 1,
                group,
                profile: p,
                goal: goal.clone(),
                shared: false,
                revision: w.nav.revision,
                after_passage: None,
            },
        );
        let other = w.entities.get_mut(peer).unwrap();
        if reason == "enemy" {
            other.owner_id = 1;
        }
        if reason == "still moving" {
            other.action = Action::Moving;
        }
        let e = w.entities.get_mut(id).unwrap();
        e.replace_waypoints(vec![goal.clone()]);
        if reason == "midway" {
            e.waypoints.push(Vec2i { x: 8500, y: 5000 });
        }
        w.tick = 42;
        let state = m.memory.get_mut(&id).unwrap();
        state.attempts = if reason == "first delay" { 1 } else { 2 };
        state.engaged = reason == "engaged";
        assert_eq!(
            reached_slot(
                w,
                w.entities.get(id).unwrap(),
                &m.march,
                &m.spatial,
                p,
                state,
                i64::from((goal.y - 8500).abs())
            ),
            done,
            "{reason}"
        );
    }
}
