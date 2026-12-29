//! Small edits of the existing dry effects bank. Print once, before the
//! worker starts. No per-shot PCM allocation, DSP delay lines or additional
//! mixer sources; the dry event still owns its cooldown and bus.
use super::{Arc, Clip, RATE};
use crate::voices::Manifest;
use std::collections::BTreeMap;
use std::ops::Range;

const MS: usize = (RATE / 1000) as usize;
const RIDE_IN: usize = 1580;
pub(in crate::voices) const GALLOP_RESTART: u64 = (RIDE_IN * MS) as u64;

struct Take(Vec<[f32; 2]>);

impl Take {
    fn new(ms: usize) -> Self {
        Self(vec![[0.; 2]; ms * MS])
    }

    /// Source cut and placement in ms. Give each split a tiny linear splice
    /// and a longer release so a creak never begins or ends at a DC step.
    fn lay(&mut self, src: &Clip, cut: Range<usize>, at: usize, rate: f32, level: f32, side: f32) {
        let start = cut.start * MS;
        let end = (cut.end * MS).min(src.samples.len() / src.channels);
        let first = at * MS;
        let count = ((end.saturating_sub(start) as f32 / rate) as usize)
            .min(self.0.len().saturating_sub(first));
        if count < 2 {
            return;
        }
        let read = |i: usize| {
            let base = i * src.channels;
            (f32::from(src.samples[base]) + f32::from(src.samples[base + src.channels - 1]))
                / 65536.
        };
        for (i, output) in self.0[first..first + count].iter_mut().enumerate() {
            let x = i as f32 * rate;
            let left = (start + x as usize).min(end - 1);
            let a = read(left);
            let value = a + (read((left + 1).min(end - 1)) - a) * x.fract();
            let splice = (i as f32 / (2 * MS) as f32).min(1.)
                * ((count - 1 - i) as f32 / (21 * MS) as f32).min(1.);
            let mono = value * level * splice;
            output[0] += mono * (1. - side);
            output[1] += mono * (1. + side);
        }
    }

    fn finish(self, rms: f32, cap: f32) -> Arc<Clip> {
        let n = self.0.len() * 2;
        let mut peak = 0_f32;
        let mut power = 0_f32;
        for sample in self.0.iter().flatten() {
            peak = peak.max(sample.abs());
            power += sample * sample;
        }
        let scale = (cap / peak.max(0.001)).min(rms / (power / n as f32).sqrt().max(0.001));
        Arc::new(Clip {
            samples: self
                .0
                .into_iter()
                .flatten()
                .map(|s| (s * scale * 32767.) as i16)
                .collect(),
            channels: 2,
            tail: None,
        })
    }
}

fn row(dry: &[Arc<Clip>], first: usize, count: usize, id: &str) -> Arc<Clip> {
    // Strings travel down the line quickly; the shields answer in a
    // looser cadence. No imitation bow is added to a real melee blow.
    let (length, delays, target) = match id {
        "weapon.bow" => (475, [0, 23, 51, 82], 0.060),
        "impact.blade" => (568, [0, 54, 85, 135], 0.062),
        "impact.arrow" => (426, [0, 37, 67, 110], 0.068),
        _ => (410, [0, 43, 82, 124], 0.073),
    };
    let mut out = Take::new(length);
    for i in 0..count {
        let source = &dry[(first + i) % dry.len()];
        let side = if (first + i).is_multiple_of(2) {
            -0.72
        } else {
            0.72
        };
        out.lay(
            source,
            0..length,
            delays[i],
            [1., 0.922, 1.081, 0.972][i],
            [1., 0.84, 0.71, 0.67][i],
            side,
        );
    }
    out.finish(target, 0.61)
}

type Pair = [Arc<Clip>; 2];

#[derive(Default)]
pub(in crate::voices) struct Rows(BTreeMap<&'static str, Vec<Pair>>);

impl Rows {
    pub(in crate::voices) fn prepare(bank: &mut Manifest) -> Self {
        let mut result = Self::default();
        for name in ["weapon.bow", "impact.blade", "impact.arrow", "unit.hit"] {
            if let Some(event) = bank.events.get(name) {
                let dry = &event.samples;
                let prints = (0..dry.len())
                    .map(|i| [row(dry, i, 2, name), row(dry, i, 4, name)])
                    .collect();
                result.0.insert(name, prints);
            }
        }
        install(bank);
        result
    }

    pub(in crate::voices) fn select(
        &self,
        name: &str,
        variant: usize,
        count: usize,
    ) -> Option<&Arc<Clip>> {
        (count > 1).then_some(())?;
        self.0.get(name)?.get(variant)?.get(usize::from(count >= 4))
    }
}

fn cut(bank: &Manifest, id: &str, variant: usize) -> Option<Arc<Clip>> {
    let dry = |name: &str| {
        let list = &bank.events.get(name)?.samples;
        list.get(variant % list.len().max(1)).map(AsRef::as_ref)
    };
    let sign = if variant.is_multiple_of(2) { 1. } else { -1. };
    match id {
        "formation.charge" => {
            // Only the lead-in carries a whinny. Bridge a long approach
            // with the clean hoof strokes from all three performances.
            let mut out = Take::new(3240);
            let runs = &bank.events.get(id)?.samples;
            out.lay(dry(id)?, 0..RIDE_IN, 0, 1., 1., 0.);
            out.lay(runs.get(1)?, 196..1005, RIDE_IN, 1.077, 0.91, -0.23 * sign);
            out.lay(runs.get(2)?, 487..1430, 2200, 1.013, 0.79, 0.17 * sign);
            out.lay(runs.first()?, 49..380, 2940, 1.092, 0.78, -0.16 * sign);
            Some(out.finish(0.082, 0.5))
        }
        "formation.charge_blocked" => {
            // Hoof impact first; the mass rolls back *under* the alert.
            let mut out = Take::new(860);
            out.lay(dry(id)?, 0..830, 0, 1., 1., 0.);
            out.lay(dry("impact.stone")?, 15..342, 52, 0.58, 0.53, -0.18 * sign);
            out.lay(dry("unit.death")?, 175..605, 216, 0.77, 0.42, 0.27 * sign);
            Some(out.finish(0.098, 0.58))
        }
        "formation.brace" => {
            let mut out = Take::new(530);
            let wood = dry("building.strike")?;
            out.lay(wood, 9..178, 0, 0.81, 0.83, -0.38 * sign);
            out.lay(wood, 24..167, 62, 0.69, 0.93, 0.38 * sign);
            out.lay(dry("unit.death")?, 362..635, 80, 0.93, 0.76, 0.);
            Some(out.finish(0.055, 0.48))
        }
        "formation.break" => {
            let mut out = Take::new(935);
            let kit = dry("unit.death")?;
            out.lay(kit, 330..750, 0, 1.22, 1., 0.35 * sign);
            out.lay(kit, 230..626, 142, 1.13, 0.46, -0.29 * sign);
            out.lay(dry("building.frame")?, 14..397, 396, 0.9, 0.67, 0.22 * sign);
            out.lay(kit, 381..728, 553, 1.21, 0.52, -0.44 * sign);
            Some(out.finish(0.066, 0.47))
        }
        "impact.ram" => {
            // Blunt wood, timber resonance and the ground return. Fracture
            // and the eventual fall remain separate health/loss events.
            let mut out = Take::new(870);
            out.lay(dry("building.strike")?, 22..208, 0, 0.53, 0.84, 0.);
            out.lay(dry("building.beam")?, 258..550, 20, 0.62, 1., -0.14 * sign);
            out.lay(dry("impact.stone")?, 39..548, 76, 0.69, 0.75, 0.14 * sign);
            Some(out.finish(0.099, 0.61))
        }
        "impact.beam" => {
            // A timber hull can suffer damage without a witnessed shot.
            // Give it a short wooden strain, not a gunshot or a sword clash.
            let mut out = Take::new(435);
            out.lay(dry("impact.gunwale")?, 81..403, 0, 0.87, 0.68, -0.08 * sign);
            out.lay(dry("building.beam")?, 124..410, 34, 1.12, 0.37, 0.14 * sign);
            Some(out.finish(0.052, 0.38))
        }
        "impact.scorch" => {
            // A short crackle of tarred oak at the receiving rail. Leave the
            // pressure transient at the pump, never play the blast twice.
            let mut out = Take::new(385);
            out.lay(dry("weapon.siphon")?, 95..375, 0, 1.23, 0.55, -0.12 * sign);
            out.lay(
                dry("impact.gunwale")?,
                197..539,
                52,
                0.97,
                0.25,
                0.09 * sign,
            );
            Some(out.finish(0.041, 0.31))
        }
        "street.axle" | "street.freight" => {
            let mut out = Take::new(421);
            let speed = if id == "street.freight" { 0.79 } else { 1.19 };
            out.lay(dry("building.frame")?, 8..217, 0, speed, 0.76, 0.);
            out.lay(dry("building.beam")?, 273..410, 18, 0.94 * speed, 0.34, 0.);
            out.lay(
                dry("building.strike")?,
                29..134,
                170,
                1.25 * speed,
                0.42,
                0.,
            );
            Some(out.finish(0.061, 0.43))
        }
        _ => None,
    }
}

fn install(bank: &mut Manifest) {
    let print = |bank: &Manifest, id: &str, n: usize| {
        (0..n)
            .map(|variant| cut(bank, id, variant))
            .collect::<Option<Vec<_>>>()
    };
    // Make these before replacing any of the original charge samples.
    for id in ["formation.charge_blocked", "formation.charge"] {
        if let Some(event) = bank.events.get(id)
            && let Some(takes) = print(bank, id, event.samples.len())
        {
            let event = bank.events.get_mut(id).expect("selected source");
            event.samples = takes;
        }
    }
    for (id, base, volume, cooldown) in [
        ("formation.brace", "formation.charge", 0.45, 1450),
        ("formation.break", "formation.charge", 0.48, 1250),
        ("impact.ram", "impact.stone", 0.63, 450),
        ("impact.scorch", "weapon.siphon", 0.32, 415),
        ("impact.beam", "impact.gunwale", 0.41, 313),
        ("street.axle", "street.passage", 0.28, 490),
        ("street.freight", "street.passage", 0.35, 490),
    ] {
        if let Some(mut event) = bank.events.get(base).cloned()
            && let Some(takes) = print(bank, id, 2)
        {
            event.variants.clear();
            event.samples = takes;
            event.volume = volume;
            event.max_instances = 1;
            event.cooldown_ms = cooldown;
            event.pitch_jitter = 0.045;
            bank.events.entry(id.into()).or_insert(event);
        }
    }
}

#[test]
fn a_rank_keeps_separate_onsets_and_a_real_mono_image_inside_its_peak_budget() {
    use super::{Level, Playback};
    let tap = Arc::new(Clip {
        samples: vec![i16::MAX; 8 * MS].into_boxed_slice(),
        channels: 1,
        tail: None,
    });
    let take = row(&[tap], 0, 4, "weapon.bow");
    let peak = take.samples.iter().map(|v| v.unsigned_abs()).max().unwrap();
    assert!((15000..=20000).contains(&peak));
    assert_eq!(take.samples.first(), Some(&0));
    assert_eq!(take.samples.last(), Some(&0));
    let listen = |width| {
        let level = Arc::new(Level::default());
        level.set(1., 0.);
        let mut voice = Playback::new(take.clone(), level, 1., false, None, None);
        voice.stage(1., width);
        voice.collect::<Vec<_>>()
    };
    let stereo = listen(1.);
    let mono = listen(0.);
    for (i, ms) in [0, 23, 51, 82].into_iter().enumerate() {
        let at = (ms + 2) * MS * 2;
        let (left, right) = (stereo[at], stereo[at + 1]);
        assert_eq!(left > right, i.is_multiple_of(2));
        assert!(mono[at] > 0. && mono[at] == mono[at + 1]);
        assert_eq!(mono[at], 0.5 * (left + right));
    }
}
