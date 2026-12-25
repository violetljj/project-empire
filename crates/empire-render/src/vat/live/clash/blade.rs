//! Closed finite segments in world space. Sample both cuts at the same
//! subframe: two trails crossing at *different* times are not a bind.
use super::*;
use crate::vat::live::room::posed;

#[derive(Clone, Copy, Debug)]
pub(super) struct Blade {
    pub base: Vec3,
    pub tip: Vec3,
}

impl Blade {
    pub fn new(f: Frame, pose: &Palette) -> Option<Self> {
        let t = f
            .phase
            .filter(|t| f.score.steel && (0.04..0.956).contains(t))?;
        let (base, tip) = if f.mounted {
            let [_, grip, _, tip] = f.score.arm(t)?;
            (grip + 0.047 * (tip - grip).normalize_or_zero(), tip)
        } else {
            (f.score.forte(t)?, f.score.point(t))
        };
        let at = |p: Vec3| f.world(p.lerp(posed(&pose[15], p), pose[15][7]));
        Some(Self {
            base: at(base),
            tip: at(tip),
        })
    }

    pub fn local(self, f: Frame) -> (Vec3, Vec3) {
        (f.local(self.base), f.local(self.tip))
    }

    fn lerp(self, b: Self, t: f32) -> Self {
        Self {
            base: self.base.lerp(b.base, t),
            tip: self.tip.lerp(b.tip, t),
        }
    }

    // Minimise |a(u)-b(v)|². If the stationary solution lies outside
    // either segment, solve again on its clamped boundary.
    pub fn closest(self, b: Self) -> (Vec3, Vec3) {
        let d = self.tip - self.base;
        let e = b.tip - b.base;
        let w = self.base - b.base;
        let de = d.dot(e);
        let dd = d.length_squared().max(1e-9);
        let ee = e.length_squared().max(1e-9);
        let den = dd * ee - de * de;
        let dw = d.dot(w);
        let ew = e.dot(w);
        let u = if den > 1e-8 {
            ((de * ew - ee * dw) / den).clamp(0., 1.)
        } else {
            0.
        };
        let v = ((ew + de * u) / ee).clamp(0., 1.);
        let u = ((de * v - dw) / dd).clamp(0., 1.);
        (self.base + d * u, b.base + e * v)
    }

    pub fn gap(self, b: Self) -> f32 {
        let (p, q) = self.closest(b);
        p.distance(q)
    }
}

#[derive(Clone, Copy)]
pub(super) struct Cross {
    pub gap: f32,
    pub normal: Vec3,
    pub point: Vec3,
}

pub(super) fn cross(a: Blade, b: Blade, previous: Option<(Blade, Blade)>) -> Option<Cross> {
    let (aa, bb) = previous.unwrap_or((a, b));
    let travel = |x: Blade, y: Blade| x.tip.distance(y.tip).max(x.base.distance(y.base));
    let stride = travel(a, aa) + travel(b, bb);
    let count = if stride > 0.64 {
        1
    } else {
        (stride / 0.042).ceil().clamp(1., 8.) as usize
    };
    let mut best = 0.046f32.powi(2);
    let mut hit = None;
    for i in 1..=count {
        let s = i as f32 / count as f32;
        let (p, q) = aa.lerp(a, s).closest(bb.lerp(b, s));
        let d = p.distance_squared(q);
        if d < best {
            best = d;
            hit = Some((p, q));
        }
    }
    let (p, q) = hit?;
    // Resolve to the side of entry, even when the first sampled point
    // lies just beyond the blade. Do not swap sides half way through.
    let (pa, pb) = aa.closest(bb);
    let normal = (pa - pb)
        .try_normalize()
        .or_else(|| (p - q).try_normalize())
        .or_else(|| (a.tip - a.base).cross(b.tip - b.base).try_normalize())
        .unwrap_or(Vec3::Y);
    Some(Cross {
        gap: best.sqrt(),
        normal,
        point: (p + q) * 0.5,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn short_blades_end_and_parallel_shafts_have_finite_width() {
        let a = Blade {
            base: Vec3::ZERO,
            tip: Vec3::X,
        };
        let b = Blade {
            base: Vec3::X * 1.3,
            tip: Vec3::X * 2.,
        };
        assert!((a.gap(b) - 0.3).abs() < 1e-5);
        assert!(cross(a, b, None).is_none());
        assert!(cross(a, b.lerp(a, 0.5), None).is_some());
        assert!(
            a.gap(Blade {
                base: Vec3::ZERO,
                tip: Vec3::ZERO
            })
            .is_finite()
        );
    }
    #[test]
    fn crossing_between_frames_is_not_a_screen_space_overlap() {
        let a = Blade {
            base: -Vec3::X,
            tip: Vec3::X,
        };
        let at = |z: f32| Blade {
            base: -Vec3::Y + Vec3::Z * z,
            tip: Vec3::Y + Vec3::Z * z,
        };
        let b = at(0.13);
        assert!(cross(a, b, None).is_none());
        let c = cross(a, b, Some((a, at(-0.13)))).unwrap();
        assert!(c.normal.z > 0.99 && c.gap < 0.025);
        assert!(cross(b, at(0.28), Some((at(-0.13), at(0.02)))).is_none());
    }
}
