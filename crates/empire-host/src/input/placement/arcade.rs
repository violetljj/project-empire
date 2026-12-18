use super::Site;
use empire_contracts::generated::EntityDefFootprint;
use empire_sim::engine::plots;
use glam::IVec2;

/// A single reserved building lot. Only the two shop wings block walking.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Arcade {
    pub stalls: [Site; 2],
    pub passage: Site,
}

impl Site {
    /// Use the local player's resolved plan, not just the rectangle: a
    /// barracks can be exactly as large as a street market.
    pub fn arcade(self, footprint: &EntityDefFootprint) -> Option<Arcade> {
        let size = (self.size.x, self.size.y);
        if !plots::open(footprint, size) {
            return None;
        }
        let stalls = plots::wings((self.tile.x, self.tile.y), size)
            .map(|(x, y, w, h)| Self::new(IVec2::new(x, y), IVec2::new(w, h)));
        let inset = if self.size.x > self.size.y {
            IVec2::X
        } else {
            IVec2::Y
        };
        let passage = Self::new(self.tile + inset, self.size - 2 * inset);
        Some(Arcade { stalls, passage })
    }
}

/// R selects a plan before laying it down. A fixed rectangular court only
/// turns; a square court may instead opt in to a pair of through-streets.
#[derive(Clone, Copy, Default)]
pub(super) enum Plan {
    #[default]
    Original,
    QuarterTurn,
    AcrossX,
    AcrossY,
}

impl Plan {
    pub(super) fn rotate(&mut self, f: &EntityDefFootprint) -> bool {
        *self = if f.quarter_turn == Some(true) {
            match self {
                Self::QuarterTurn => Self::Original,
                _ => Self::QuarterTurn,
            }
        } else if f.arcade_width.is_some() {
            match self {
                Self::AcrossX => Self::AcrossY,
                Self::AcrossY => Self::Original,
                _ => Self::AcrossX,
            }
        } else {
            return false;
        };
        true
    }

    pub(super) fn size(self, f: &EntityDefFootprint) -> IVec2 {
        let x = f.tiles_x.unwrap_or(2);
        let y = f.tiles_y.unwrap_or(2);
        match (self, f.arcade_width) {
            (Self::QuarterTurn, _) if f.quarter_turn == Some(true) => IVec2::new(y, x),
            (Self::AcrossX, Some(width)) => IVec2::new(width, y),
            (Self::AcrossY, Some(width)) => IVec2::new(y, width),
            _ => IVec2::new(x, y),
        }
    }
}
