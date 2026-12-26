use super::super::Disc;
use empire_contracts::generated::Vec2i;

/// One pass over residents for the entire fan, in lattice::STEPS order.
/// Travel is **child -> parent**. With A = centre - parent and a step in
/// direction u, dot(A,u) >= step * |u|² means the closest point is at or
/// behind the child. That is an allowed departure from an initial overlap.
#[inline]
pub(super) fn blocked(discs: &[Disc], bucket: &[usize], parent: &Vec2i, step: i32) -> u8 {
    let s = i64::from(step);
    let mut mask = 0;
    for &i in bucket {
        let d = &discs[i];
        let x = i64::from(d.x - parent.x);
        let y = i64::from(d.y - parent.y);
        let r2 = d.radius_sq;
        let distance = x * x + y * y;
        if distance >= r2 + 2 * s * s {
            // Any interior projection would have to be more than a
            // whole diagonal from the parent to penetrate this disc.
            continue;
        }
        let (sum, diff) = (x + y, x - y);
        if distance < r2 {
            // Parent inside: *only* the escape exception can pass.
            mask |= u8::from(x < s)
                | (u8::from(x > -s) << 1)
                | (u8::from(y < s) << 2)
                | (u8::from(y > -s) << 3)
                | (u8::from(sum < 2 * s) << 4)
                | (u8::from(diff < 2 * s) << 5)
                | (u8::from(diff > -2 * s) << 6)
                | (u8::from(sum > -2 * s) << 7);
        } else {
            // Parent outside: only an interior projection can hit.
            // Opposite directions share the squared cross product.
            if y * y < r2 && x.abs() < s {
                mask |= if x > 0 { 1 } else { 2 };
            }
            if x * x < r2 && y.abs() < s {
                mask |= if y > 0 { 4 } else { 8 };
            }
            let diameter = (2 * r2) as u64;
            if diff.unsigned_abs().pow(2) < diameter && sum.abs() < 2 * s {
                mask |= if sum > 0 { 16 } else { 128 };
            }
            if sum.unsigned_abs().pow(2) < diameter && diff.abs() < 2 * s {
                mask |= if diff > 0 { 32 } else { 64 };
            }
        }
        if mask == u8::MAX {
            break;
        }
    }
    mask
}
#[test]
fn the_scaled_projection_matches_the_directed_sweep_even_for_overlapping_starts() {
    let parent = Vec2i { x: 31250, y: 24390 };
    for step in [40, 160, 500] {
        for dx in -1..=1 {
            for dy in -1..=1 {
                if dx == 0 && dy == 0 {
                    continue;
                }
                let next = Vec2i {
                    x: parent.x + dx * step,
                    y: parent.y + dy * step,
                };
                let offsets = [
                    -799,
                    -step,
                    -320,
                    -39,
                    -1,
                    0,
                    1,
                    39,
                    step - 1,
                    step,
                    step + 1,
                    320,
                    799,
                ];
                for x in offsets {
                    for y in offsets {
                        for radius in [1_i32, 40, 320, 640] {
                            let d = Disc {
                                id: 7,
                                x: parent.x + x,
                                y: parent.y + y,
                                radius,
                                radius_sq: i64::from(radius).pow(2),
                                reachable_sq: 0,
                            };
                            let bit = super::super::lattice::STEPS
                                .iter()
                                .position(|&delta| delta == (dx, dy))
                                .unwrap();
                            let mask = blocked(&[d], &[0], &parent, step);
                            assert_eq!(mask & (1 << bit) == 0, d.clears(&next, &parent));
                        }
                    }
                }
            }
        }
    }
}
