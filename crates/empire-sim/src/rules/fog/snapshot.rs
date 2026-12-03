use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::{ops::Deref, sync::Arc};

/// The fog grid at a view boundary. A later update copies it only when a snapshot is held.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FogSnapshot(Arc<Vec<u8>>);

impl FogSnapshot {
    pub(super) fn cells_mut(&mut self) -> &mut [u8] {
        Arc::make_mut(&mut self.0).as_mut_slice()
    }
}

impl From<Vec<u8>> for FogSnapshot {
    fn from(cells: Vec<u8>) -> Self {
        Self(Arc::new(cells))
    }
}

impl Deref for FogSnapshot {
    type Target = Vec<u8>;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl PartialEq<Vec<u8>> for FogSnapshot {
    fn eq(&self, other: &Vec<u8>) -> bool {
        self.0.as_ref() == other
    }
}

impl<'a> IntoIterator for &'a FogSnapshot {
    type Item = &'a u8;
    type IntoIter = std::slice::Iter<'a, u8>;

    fn into_iter(self) -> Self::IntoIter {
        self.iter()
    }
}

impl Serialize for FogSnapshot {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.0.as_ref().serialize(serializer)
    }
}

impl<'de> Deserialize<'de> for FogSnapshot {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        Vec::deserialize(deserializer).map(Self::from)
    }
}

#[cfg(test)]
mod tests {
    use super::FogSnapshot;

    #[test]
    fn a_view_keeps_its_fog_and_saves_keep_the_array_format() {
        let mut live: FogSnapshot = vec![0, 2].into();
        let previous = live.clone();
        live.cells_mut()[0] = 1;
        assert_eq!(previous.as_slice(), &[0, 2]);
        assert_eq!(live.as_slice(), &[1, 2]);
        assert_eq!(serde_json::to_string(&live).unwrap(), "[1,2]");
        let restored: FogSnapshot = serde_json::from_str("[0,2]").unwrap();
        assert_eq!(restored, previous);
    }
}
