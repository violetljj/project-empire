use super::Entity;
use crate::math::{FixedHashInts, StateHasher};

static NO_DEPLOYMENT: FixedHashInts = FixedHashInts::new(&[-1, -1, 0]);
static NO_MARCH: [FixedHashInts; 2] = [no_march(false), no_march(true)];

const fn no_march(waypoints_empty: bool) -> FixedHashInts {
    // Absent JS checkpoint compares equal to waypoints[0] on an empty route.
    FixedHashInts::new(&[
        -1,
        -1,
        0,
        -1,
        -1,
        0,
        0,
        0,
        0,
        -1,
        -1,
        0,
        -1,
        0,
        waypoints_empty as i32,
        -1,
        0,
        0,
        -1,
        -1,
        -1,
        -1,
        0,
        0,
        0,
        0,
        0,
        -1,
        -1,
    ])
}
#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub enum HashWord {
    Int(i32),
    Text(String),
}
// The usual order and recovery are 32 integers plus an optional facing.
// Even a line order can hold its angle for thousands of ticks. Materialize
// the "lineFacing" label only on serialization or hashing. Keep them in one
// allocation reused by the actor, rather than two Vecs of String-sized
// variants. The wire format remains the two tagged sequences, including
// uncommon line-facing, passage and even unrecognized saved sequences.
#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
#[serde(rename = "MotionHash")]
struct SavedWords {
    deployment: Vec<HashWord>,
    march_and_recovery: Vec<HashWord>,
}

#[derive(Clone, Debug)]
enum Words {
    Regular {
        deployment: [i32; 3],
        order: [i32; 10],
        facing: Option<i32>,
        recovery: [i32; 19],
        failures: i32,
    },
    Tagged(SavedWords),
}

#[derive(Clone, Debug, serde::Deserialize)]
#[serde(from = "SavedWords")]
pub struct MotionHash(Box<Words>);

impl From<SavedWords> for MotionHash {
    fn from(words: SavedWords) -> Self {
        // A load may be hashed/saved before the first movement phase.
        // Retain every original tag until the writer replaces the state.
        Self(Box::new(Words::Tagged(words)))
    }
}

impl serde::Serialize for MotionHash {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        match self.0.as_ref() {
            Words::Tagged(words) => words.serialize(serializer),
            Words::Regular {
                deployment,
                order,
                facing,
                recovery,
                failures,
            } => {
                let mut words = Vec::with_capacity(32);
                words.extend(order[..7].iter().copied().map(HashWord::Int));
                if let Some(angle) = facing {
                    words.extend([HashWord::Text("lineFacing".into()), HashWord::Int(*angle)]);
                }
                words.extend(
                    order[7..]
                        .iter()
                        .chain(recovery)
                        .copied()
                        .map(HashWord::Int),
                );
                if *failures != 0 {
                    words.push(HashWord::Int(*failures));
                }
                SavedWords {
                    deployment: deployment.iter().copied().map(HashWord::Int).collect(),
                    march_and_recovery: words,
                }
                .serialize(serializer)
            }
        }
    }
}

impl MotionHash {
    #[inline]
    pub(crate) fn set_regular(
        dest: &mut Option<Self>,
        deployment: [i32; 3],
        order: [i32; 10],
        facing: Option<i32>,
        recovery: [i32; 19],
        failures: i32,
    ) {
        let next = Words::Regular {
            deployment,
            order,
            facing,
            recovery,
            failures,
        };
        if let Some(current) = dest {
            *current.0 = next;
        } else {
            *dest = Some(Self(Box::new(next)));
        }
    }

    pub(crate) fn begin_tagged(
        dest: &mut Option<Self>,
        deployment: [i32; 3],
    ) -> &mut Vec<HashWord> {
        let empty = || {
            Words::Tagged(SavedWords {
                deployment: Vec::with_capacity(3),
                march_and_recovery: Vec::with_capacity(32),
            })
        };
        let current = dest
            .get_or_insert_with(|| Self(Box::new(empty())))
            .0
            .as_mut();
        if !matches!(current, Words::Tagged(_)) {
            *current = empty();
        }
        let Words::Tagged(words) = current else {
            unreachable!("initialized a tagged order")
        };
        words.deployment.clear();
        words.deployment.extend(deployment.map(HashWord::Int));
        words.march_and_recovery.clear();
        &mut words.march_and_recovery
    }

    fn write_deployment(&self, h: &mut StateHasher) {
        match self.0.as_ref() {
            Words::Regular { deployment, .. } => {
                for &value in deployment {
                    h.write_int(value);
                }
            }
            Words::Tagged(saved) => words(h, &saved.deployment),
        }
    }

    fn write_recovery(&self, h: &mut StateHasher) {
        match self.0.as_ref() {
            Words::Regular {
                order,
                facing,
                recovery,
                failures,
                ..
            } => {
                for &value in &order[..7] {
                    h.write_int(value);
                }
                if let Some(angle) = facing {
                    h.write_string("lineFacing");
                    h.write_int(*angle);
                }
                for &value in order[7..].iter().chain(recovery) {
                    h.write_int(value);
                }
                if *failures != 0 {
                    h.write_int(*failures);
                }
            }
            Words::Tagged(saved) => words(h, &saved.march_and_recovery),
        }
    }
}

fn words(h: &mut StateHasher, v: &[HashWord]) {
    for w in v {
        match w {
            HashWord::Int(i) => h.write_int(*i),
            HashWord::Text(s) => h.write_string(s),
        }
    }
}
pub fn write(h: &mut StateHasher, e: &Entity) {
    if let Some(m) = &e.motion_hash {
        m.write_deployment(h)
    } else {
        NO_DEPLOYMENT.write(h);
    }
    h.write_int(e.facing_milli_deg);
    super::hash::tag(h, e.formation);
    h.write_int(e.waypoints.len() as i32);
    for p in &e.waypoints {
        h.write_int(p.x);
        h.write_int(p.y);
    }
    if let Some(m) = &e.motion_hash {
        m.write_recovery(h)
    } else {
        NO_MARCH[usize::from(e.waypoints.is_empty())].write(h);
    }
}

#[test]
fn compact_and_tagged_sequences_match_the_original_save_and_hash() {
    use HashWord::{Int, Text};

    fn check(m: &MotionHash, legacy: &SavedWords) {
        let bytes = serde_json::to_vec(legacy).unwrap();
        assert_eq!(serde_json::to_vec(m).unwrap(), bytes);
        let loaded: MotionHash = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(serde_json::to_vec(&loaded).unwrap(), bytes);
        let mut expected = StateHasher::default();
        words(&mut expected, &legacy.deployment);
        expected.write_int(86400);
        words(&mut expected, &legacy.march_and_recovery);
        for hash in [m, &loaded] {
            let mut actual = StateHasher::default();
            hash.write_deployment(&mut actual);
            actual.write_int(86400);
            hash.write_recovery(&mut actual);
            assert_eq!(actual.digest(), expected.digest());
        }
    }
    let deployment = [-1, 2600, 0];
    let order = std::array::from_fn(|i| 102 - i as i32);
    let recovery = std::array::from_fn(|i| i as i32 - 7);
    let mut current = None;
    let mut storage = None;
    for extra in [0, 4, -1] {
        MotionHash::set_regular(&mut current, deployment, order, None, recovery, extra);
        let address = std::ptr::from_ref(current.as_ref().unwrap().0.as_ref());
        assert_eq!(address, *storage.get_or_insert(address));
        let mut legacy = SavedWords {
            deployment: deployment.map(Int).into(),
            march_and_recovery: order.into_iter().chain(recovery).map(Int).collect(),
        };
        if extra != 0 {
            legacy.march_and_recovery.push(Int(extra));
        }
        check(current.as_ref().unwrap(), &legacy);
        MotionHash::set_regular(
            &mut current,
            deployment,
            order,
            Some(extra),
            recovery,
            extra,
        );
        legacy
            .march_and_recovery
            .splice(7..7, [Text("lineFacing".into()), Int(extra)]);
        check(current.as_ref().unwrap(), &legacy);
        for label in ["lineFacing", "afterPassage"] {
            legacy.march_and_recovery = vec![Text(label.into()), Int(extra), Text("桥门".into())];
            MotionHash::begin_tagged(&mut current, deployment)
                .extend(legacy.march_and_recovery.iter().cloned());
            assert_eq!(
                std::ptr::from_ref(current.as_ref().unwrap().0.as_ref()),
                address
            );
            check(current.as_ref().unwrap(), &legacy);
        }
    }
}
