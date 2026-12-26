use super::super::tests::{arena, put};
use super::*;

#[test]
fn relay_accounts_for_a_previous_escorts_diagonal_free_step() {
    let mut engine = arena();
    let w = engine.world_mut();
    let a = put(w, "spearman", 9252, 10611, Some((12000, 10611))) as i32;
    let b = put(w, "spearman", 9713, 10293, Some((12000, 10293))) as i32;
    let c = put(w, "spearman", 10210, 10790, None) as i32;
    let fixed = put(w, "spearman", 10113, 9897, None);
    w.entities.get_mut(fixed).unwrap().attack_cooldown_ticks = 100;
    let mut m = MovementSystem::default();
    m.collect(w, &mut |_| {});
    for body in &mut m.movers {
        body.a.radius = 280;
        body.a.speed = 102;
    }
    m.frame.rebuild_ordered(m.movers.iter().map(|body| body.a));
    m.stalled.insert(b);
    let mut attempt = |vx| {
        m.velocities.insert(c, Vec2i { x: vx, y: vx });
        let mut plan = vec![(a, Vec2i { x: 12, y: 0 })];
        let mut assigned = Stalled::default();
        assigned.insert(c);
        let mut relay = Relay {
            movement: &m,
            world: w,
            owner: 0,
            cart: false,
            assigned: &assigned,
            plan: &mut plan,
            queries: &mut std::array::from_fn(|_| Vec::new()),
            tries: LIMIT,
        };
        relay.request(
            b,
            461,
            -318,
            Some(Pressure {
                x: 12,
                y: 0,
                need: 5510,
            }),
        );
        plan.get(1).map(|(_, v)| (v.x, v.y))
    };
    // The post blocks the first three choices. The fourth clears it,
    // but the two advancing discs would end only sqrt(310472) apart.
    assert_eq!(attempt(0), Some((39, 39)));
    assert_ne!(attempt(-64), Some((39, 39)));
}
