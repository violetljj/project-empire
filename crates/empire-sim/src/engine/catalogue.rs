//! Read-mostly definitions, frozen between research / age changes. Walks
//! are still lexical (including with modded, non-ASCII IDs). The directory
//! is only a lookup accelerator; matching a bucket is never proof of identity.
use empire_contracts::generated::EntityDef;
use std::{collections::BTreeMap, iter::Zip, ops::Index, slice::Iter};

const EMPTY: usize = usize::MAX;
const PROBES: usize = 3;

#[derive(Clone, Debug, Default)]
pub struct Catalogue {
    keys: Vec<String>,
    values: Vec<EntityDef>,
    directory: Vec<usize>,
}

// Many IDs share a civilization prefix or unit suffix. Use both ends;
// uninformative IDs simply fall back to a bounded binary search.
#[inline]
fn bucket(id: &str, mask: usize) -> usize {
    let b = id.as_bytes();
    let ends = if let (Some(first), Some(last)) = (b.first_chunk::<4>(), b.last_chunk::<4>()) {
        u32::from_le_bytes(*first).rotate_left(13) ^ u32::from_le_bytes(*last)
    } else {
        b.iter().fold(0, |v, &byte| v << 8 | u32::from(byte))
    };
    let x = (ends ^ (b.len() as u32)).wrapping_mul(0x9e37_79b9);
    ((x ^ (x >> 16)) as usize) & mask
}

impl From<BTreeMap<String, EntityDef>> for Catalogue {
    fn from(map: BTreeMap<String, EntityDef>) -> Self {
        let (keys, values): (Vec<_>, Vec<_>) = map.into_iter().unzip();
        let size = (4 * keys.len()).next_power_of_two();
        let mask = size - 1;
        let mut directory = vec![EMPTY; size];
        for (index, id) in keys.iter().enumerate() {
            let start = bucket(id, mask);
            for i in 0..PROBES {
                let row = &mut directory[(start + i) & mask];
                if *row == EMPTY {
                    *row = index;
                    break;
                }
            }
        }
        Self {
            keys,
            values,
            directory,
        }
    }
}

impl FromIterator<(String, EntityDef)> for Catalogue {
    fn from_iter<I: IntoIterator<Item = (String, EntityDef)>>(items: I) -> Self {
        Self::from(items.into_iter().collect::<BTreeMap<_, _>>())
    }
}

impl Catalogue {
    #[inline]
    fn row(&self, id: &str) -> Option<usize> {
        let mask = self.directory.len().checked_sub(1)?;
        let start = bucket(id, mask);
        for i in 0..PROBES {
            let row = self.directory[(start + i) & mask];
            if row == EMPTY {
                return None;
            }
            if self.keys[row] == id {
                return Some(row);
            }
        }
        self.keys.binary_search_by(|k| k.as_str().cmp(id)).ok()
    }

    pub fn get(&self, id: &str) -> Option<&EntityDef> {
        self.values.get(self.row(id)?)
    }
    pub fn get_mut(&mut self, id: &str) -> Option<&mut EntityDef> {
        let i = self.row(id)?;
        self.values.get_mut(i)
    }
    pub fn get_key_value(&self, id: &str) -> Option<(&String, &EntityDef)> {
        let i = self.row(id)?;
        Some((&self.keys[i], &self.values[i]))
    }
    pub fn contains_key(&self, id: &str) -> bool {
        self.row(id).is_some()
    }
    pub fn keys(&self) -> Iter<'_, String> {
        self.keys.iter()
    }
    pub fn values(&self) -> Iter<'_, EntityDef> {
        self.values.iter()
    }
    pub fn iter(&self) -> Zip<Iter<'_, String>, Iter<'_, EntityDef>> {
        self.keys().zip(self.values())
    }
}

impl Index<&str> for Catalogue {
    type Output = EntityDef;
    fn index(&self, id: &str) -> &EntityDef {
        self.get(id).expect("unknown entity definition")
    }
}

#[test]
fn collisions_missing_ids_and_clones_are_exact_and_keep_lexical_order() {
    let game = super::audit::desktop(&["aegis_kingdom"]);
    let original = &game.world().base_defs;
    let mut rows = original.clone();
    let example = &original["spearman"];
    for id in [
        "",
        "a",
        "中文",
        "é",
        "abc",
        "head111tail",
        "head222tail",
        "head333tail",
        "head444tail",
        "head555tail",
    ] {
        let mut def = example.clone();
        def.id = id.to_owned();
        rows.insert(id.to_owned(), def);
    }
    let mut index = Catalogue::from(rows.clone());
    assert!(index.keys().eq(rows.keys()));
    for (id, def) in &rows {
        assert_eq!(index.get(id).map(|d| &d.id), Some(&def.id));
    }
    assert!(!index.contains_key("head000tail"));
    assert!(Catalogue::default().get("a").is_none());
    let saved = index.clone();
    index.get_mut("head444tail").unwrap().id = "changed".to_owned();
    assert_eq!(saved["head444tail"].id, "head444tail");
    assert_eq!(index["head444tail"].id, "changed");
}
