//! Draw the price/denial *beside* a wall, not across its blocked cells.
use bevy::prelude::Vec2;

/// The label transform uses the bottom centre of the text strip. A centred
/// strip clears the last tile, but not necessarily any preceding tiles.
pub(super) fn anchor(
    tip: Vec2,
    view: Vec2,
    half: f32,
    radius: Vec2,
    centres: impl Iterator<Item = Vec2>,
) -> Vec2 {
    let x = tip.x.clamp(half, view.x - half);
    let (mut lo, mut hi) = (tip, tip);
    for p in centres {
        if (p.x - x).abs() <= half + radius.x {
            lo = lo.min(p);
            hi = hi.max(p);
        }
    }
    // Prefer the nearer side of the wall. At the top/bottom of the
    // viewport, use the side that keeps the strip out of the resource bar.
    let above = lo.y - radius.y;
    let below = hi.y + radius.y + 32.;
    if above >= 95. && (tip.y - lo.y <= hi.y - tip.y || below > view.y - 5.) {
        Vec2::new(x, above)
    } else if below <= view.y - 5. {
        Vec2::new(x, below)
    } else {
        // A column that spans the field can be labelled to one side.
        let side = if hi.x + radius.x + 2. * half <= view.x {
            hi.x + radius.x + half
        } else {
            (lo.x - radius.x - half).max(half)
        };
        Vec2::new(side, (tip.y - radius.y).max(95.))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strip_clears_the_entire_run_in_both_directions() {
        let sites = (0..11).map(|i| Vec2::new(510. + i as f32 * 25., 315. + i as f32 * 15.));
        let view = Vec2::new(1280., 720.);
        for tip in [
            sites.clone().next().unwrap(),
            sites.clone().next_back().unwrap(),
        ] {
            let label = anchor(tip, view, 104., Vec2::new(29., 30.), sites.clone());
            for c in sites.clone() {
                assert!(
                    (label.x - c.x).abs() > 130.
                        || label.y <= c.y - 15.
                        || label.y - 30. >= c.y + 15.
                );
            }
        }
        let near_edge = Vec2::new(410., 100.);
        assert!(anchor(near_edge, view, 104., Vec2::splat(30.), std::iter::empty()).y >= 160.);
    }
}
