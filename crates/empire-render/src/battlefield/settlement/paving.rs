//! A street borrows its section from the buildings it connects. No extra
//! texture, mesh pass or navigation rule: these are just parameters for the
//! same four ink channels.
use super::Plot;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Paving {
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
    }

    pub(crate) fn street(&self) -> bool {
        self.paving != Paving::Common
    }
}

impl Paving {
    /// Width, exposed stone and wheel wear on a civic approach or an ordinary cart track.
    pub(super) fn section(self, civic: bool) -> (f32, f32, f32) {
        let (w, s) = if civic { (0.91, 1.) } else { (0.57, 0.) };
        match self {
            // Out on the steppe a cart track splits the grass.
            Self::Caravan => (w * 1.05, s * 0.14, 1.),
            Self::Lane => (w * 0.9, 0.86 * s + 0.14, 0.54),
            Self::Sand => (w * 0.95, s * 0.75, 0.53),
            Self::Shore => (w * 0.89, s * 0.39, 0.56),
            // Broad limestone processional paths; no wagon grooves.
            Self::Terrace => (w * if civic { 1.12 } else { 0.98 }, 0.73 * s + 0.27, 0.),
            Self::Forum => (w * if civic { 1.08 } else { 1. }, 0.59 * s + 0.41, 0.38),
            Self::Haulage => (w * 1.13, s * 0.58, 1.),
            Self::Exchange | Self::Common => (w, s, 1.),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn paving_distinguishes_main_streets_and_keeps_the_neutral_fallback() {
        let mut lot = Plot::new("market", 2, 16, 1.5);
        let mut sections = Vec::new();
        for style in [
            "west_europe",
            "steppe_nomad",
            "east_asia",
            "desert_oasis",
            "nordic_viking",
            "meso_sun",
            "byzantine_med",
            "ironforge_guild",
        ] {
            lot.fit_street(Some(style), style == "west_europe");
            assert!(lot.street());
            let main = lot.paving.section(true);
            assert!(!sections.contains(&main), "{style} duplicates another main street");
            sections.push(main);
        }
        lot.fit_street(Some("steppe_nomad"), false);
        let (_, earth, ruts) = lot.paving.section(false);
        lot.fit_street(Some("meso_sun"), false);
        let (_, lime, wear) = lot.paving.section(false);
        assert!(earth < lime && ruts > wear);
        lot.fit_street(None, false);
        assert!(!lot.street());
    }
}
