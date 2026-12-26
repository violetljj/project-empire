use super::*;

// Check both levels of the solver: minimum shared slack first, then
// closest integer velocity with the original horizontal tie breakers.
fn exhaustive(planes: &[HalfPlane], goal: &Vec2i, speed: i32) -> Vec2i {
    let speed = i64::from(speed);
    let mut best = None;
    for x in -speed..=speed {
        let max_y = (speed * speed - x * x).isqrt();
        for y in -max_y..=max_y {
            let gap = planes
                .iter()
                .fold(0, |bound, p| bound.max(p.offset - p.nx * x - p.ny * y));
            let (dx, dy) = (x - i64::from(goal.x), y - i64::from(goal.y));
            let score = ((gap + Q - 1) / Q, squared(dx, dy), dx.abs(), x, y);
            if best.is_none_or(|old| score < old) {
                best = Some(score);
            }
        }
    }
    let (_, _, _, x, y) = best.unwrap();
    Vec2i {
        x: x as i32,
        y: y as i32,
    }
}

#[test]
fn support_and_goal_bounds_match_exhaustive_minimum_slack_and_ties() {
    let mut solver = OrcaSolver::default();
    let mut seed = 415u32;
    let mut next = |range: i64| {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        i64::from(seed >> 8) % range
    };
    for i in 0..512 {
        let speed = 1 + next(13) as i32;
        let goal = speed_limit(
            &Vec2i {
                x: next(29) as i32 - 14,
                y: next(29) as i32 - 14,
            },
            speed,
        );
        let mut all = Vec::new();
        let mut low = 0;
        let mut high = 0;
        solver.planes.clear();
        for j in 0..=i % 9 {
            let (nx, ny) = if j % 3 == 0 {
                COMPASS[next(8) as usize]
            } else {
                (next(2049) - Q, next(2049) - Q)
            };
            let limit = 2 * i64::from(speed) * Q;
            let offset = next(2 * limit + 1) - limit;
            let plane = HalfPlane { nx, ny, offset };
            all.push(plane);
            let reach = support(nx, ny, speed);
            if offset > -reach {
                solver.planes.push(plane);
                high = high.max(offset);
                low = low.max(offset - reach);
            }
        }
        assert_eq!(
            solver.constrained_velocity(&goal, speed, low, high),
            exhaustive(&all, &goal, speed),
            "speed={speed} goal={goal:?} planes={all:?}"
        );
    }
}
