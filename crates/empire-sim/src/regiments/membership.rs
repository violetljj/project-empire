use std::collections::BTreeMap;
type Membership = crate::engine::ByEntity<u32>;
const DENSE_LIMIT: u32 = 1 << 16;
#[test]
fn dense_and_sparse_members_survive_reinforcement_loss_and_restore() {
    let mut members = Membership::default();
    let mut expected = BTreeMap::new();
    let keys = [u32::MAX, DENSE_LIMIT, 0, 42, DENSE_LIMIT - 1, 3];
    for &leader in &[0, 42, u32::MAX] {
        for id in keys {
            members.insert(id, leader);
            expected.insert(id, leader);
        }
        members.remove(&keys[1]);
        expected.remove(&keys[1]);
        members.remove(&keys[3]);
        expected.remove(&keys[3]);
        for map in [&members, &Membership::from_map(members.save())] {
            assert!(map.into_iter().eq(expected.iter()));
            for id in keys {
                assert_eq!(map.get(&id), expected.get(&id));
                assert_eq!(map.contains_key(&id), expected.contains_key(&id));
            }
        }
    }
}
