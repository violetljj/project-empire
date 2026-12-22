//! One two-way diplomacy check for the line, missiles and wounded.
//! A foreign colour alone does not mean an opponent.
use super::BarGizmos;
use bevy::prelude::*;
use empire_contracts::generated::DiplomaticStance;
use empire_host::runner::WorldView;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Relation {
    Own,
    Allied,
    Neutral,
    Hostile,
}

/// Keep the three silhouettes legible at the far stop, without drawing
/// a huge tick when inspecting a single soldier up close.
#[derive(Clone, Copy)]
pub(super) struct Cap {
    x: Vec3,
    y: Vec3,
    contrast: bool,
    trim: f32,
}

impl Cap {
    fn span(pixel: f32, contrast: bool) -> f32 {
        let px = pixel.max(0.001);
        if contrast {
            0.145_f32.clamp(4.8 * px, 8. * px)
        } else {
            0.112_f32.clamp(3.6 * px, 6. * px)
        }
    }

    pub(super) fn new(view: (&GlobalTransform, &Camera, &Projection), contrast: bool) -> Self {
        let pixel = super::contact::Rim::new(Some(view)).width / 1.38;
        let span = Self::span(pixel, contrast);
        Self {
            x: view.0.right().as_vec3() * span,
            y: view.0.up().as_vec3() * span,
            contrast,
            trim: (1.35 * pixel / span).min(0.35),
        }
    }
}

impl Relation {
    pub(crate) fn of(view: &WorldView, owner: i32) -> Self {
        let Some(player) = view.player_view.as_deref() else {
            return Self::Neutral;
        };
        if owner == player.player_id {
            return Self::Own;
        }
        if player.other_players.iter().any(|seat| {
            seat.player_id == owner
                && (seat.our_stance == DiplomaticStance::Enemy
                    || seat.their_stance == DiplomaticStance::Enemy)
        }) {
            Self::Hostile
        } else if player.allied_player_ids.contains(&owner) {
            Self::Allied
        } else {
            Self::Neutral
        }
    }

    /// The end cap is part of the existing bar, not another overhead icon.
    /// White upright, paired turquoise bars or an orange point still have
    /// distinct silhouettes if the colours of two players look identical.
    pub(super) fn cap(
        self,
        bars: &mut Gizmos<BarGizmos>,
        at: Vec3,
        Cap {
            x,
            y,
            contrast,
            trim,
        }: Cap,
        opacity: f32,
    ) {
        // In grayscale the orange point can have the same luminance as
        // sunlit grass. Key only the relation mark, not the entire health
        // bar, so a packed front does not acquire rows of black boxes.
        let ink = Color::srgba(0.021, 0.016, 0.011, 0.95 * opacity);
        // The 3D lines write depth (strict Greater): lay the bright stroke
        // down first so the key cannot fill its centre at equal depth.
        let post = |bars: &mut Gizmos<BarGizmos>, end: Vec3, colour: Color| {
            bars.line(end - y, end + y, colour);
            if contrast {
                let height = y * (1. + trim);
                for offset in [-trim, trim] {
                    let axis = end + x * offset;
                    bars.line(axis - height, axis + height, ink);
                }
            }
        };
        match self {
            Self::Neutral => {}
            Self::Own => {
                let colour = if contrast { Color::WHITE } else { super::WARM };
                post(bars, at, colour.with_alpha(opacity));
            }
            Self::Allied => {
                let colour = if contrast {
                    Color::linear_rgba(0.14, 1.9, 1.83, opacity)
                } else {
                    Color::srgba(0.46, 0.93, 0.84, opacity)
                };
                for step in [0., 1.4] {
                    let end = at - x * step;
                    post(bars, end, colour);
                }
            }
            Self::Hostile => {
                let foot = at - x * 1.25;
                let colour = if contrast {
                    Color::linear_rgba(2.2, 0.22, 0.04, opacity)
                } else {
                    Color::srgba(1., 0.41, 0.23, opacity)
                };
                bars.linestrip([foot + y, at, foot - y], colour);
                if contrast {
                    for offset in [-trim, trim] {
                        let leg = foot + x * offset;
                        bars.linestrip([leg + y, at + x * (offset * 1.35), leg - y], ink);
                    }
                }
            }
        }
    }
}

#[test]
fn far_seat_ticks_never_fuse_and_near_ticks_stay_smaller_than_the_actor() {
    for resolution in [720., 1080., 1440.] {
        for zoom in [4.5, 19., 25., 36., 43.] {
            let px = zoom / resolution;
            let half = Cap::span(px, false) / px;
            let bold = Cap::span(px, true) / px;
            assert!(half * 1.4 > 4.9 && half < 6.01);
            assert!(bold > half && bold < 8.01);
        }
    }
}
