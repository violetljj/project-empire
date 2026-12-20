//! A street borrows its section from the buildings it connects. No extra
//! texture, mesh pass or navigation rule: these are just parameters for the
//! same four ink channels. A kit is not permission to spawn Aegis shop props.
use super::{Plot, Street};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Paving {
    #[default]
    Common,
    Caravan,
    Lane,
    Sand,
    Shore,
    Terrace,
    Forum,
    Haulage,
    Exchange,
}

impl Plot {
    pub(crate) fn fit_street(&mut self, style: Option<&str>, exchange: bool) {
        self.paving = match style {
            Some("west_europe") if exchange => Paving::Exchange,
            Some("steppe_nomad") => Paving::Caravan,
            Some("east_asia") => Paving::Lane,
            Some("desert_oasis") => Paving::Sand,
            Some("nordic_viking") => Paving::Shore,
            Some("meso_sun") => Paving::Terrace,
            Some("byzantine_med") => Paving::Forum,
            Some("ironforge_guild") => Paving::Haulage,
            _ => Paving::Common,
        };
        // The west's inset worktop, folding booth and tiny dooryard all
        // occupy a recess that the new bell exchange itself fills.
        if exchange {
            self.ward = false;
        }
    }

    pub(crate) fn street(&self) -> bool {
        self.ward || self.paving != Paving::Common
    }
}

impl Paving {
    /// Width, exposed stone and wheel wear, before each end's falloff.
    pub(super) fn section(self, street: Street, base: (f32, f32, f32)) -> (f32, f32, f32) {
        let (w, s, r) = base;
        let link = matches!(street, Street::Boulevard | Street::Paved);
        let cart = !matches!(street, Street::Mews | Street::Foot);
        match self {
            // Out on the steppe a cart track splits the grass. There is
            // very little paving outside the well-trodden felt door mats.
            Self::Caravan => (w * if cart { 1.05 } else { 0.91 }, s * 0.14, r),
            // Flagstone lanes that taper to a brick nose at each doorstep.
            Self::Lane => (w * 0.9, 0.86 * s + 0.14, r * 0.54),
            Self::Sand => (w * 0.95, s * if link { 0.75 } else { 0.29 }, r * 0.53),
            Self::Shore => (w * 0.89, s * 0.39, r * 0.56),
            // Broad limestone processional paths; no wagon grooves.
            Self::Terrace => (w * if link { 1.12 } else { 0.98 }, 0.73 * s + 0.27, 0.),
            Self::Forum => (w * if link { 1.08 } else { 1. }, 0.59 * s + 0.41, r * 0.38),
            Self::Haulage => (w * if cart { 1.13 } else { 1. }, s * 0.58, r),
            Self::Exchange | Self::Common => base,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_working_street_does_not_require_a_western_worktop() {
        let mut lot = Plot::new("market", 2, 16, 1.5);
        assert!(!lot.street());
        lot.fit_street(Some("steppe_nomad"), false);
        assert!(lot.street() && !lot.ward);
        let base = (1., 1., 1.);
        let (_, earth, ruts) = lot.paving.section(Street::Paved, base);
        lot.fit_street(Some("meso_sun"), false);
        let (_, lime, wear) = lot.paving.section(Street::Paved, base);
        assert!(earth < lime && ruts > wear);
        lot.ward = true;
        lot.fit_street(Some("west_europe"), true);
        assert!(lot.street() && !lot.ward);
        lot.fit_street(None, false);
        assert!(!lot.street());
    }
}