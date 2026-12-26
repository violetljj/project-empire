//! A trial can change future rules without changing the world at save time.
//! Bind its image to the same program and parsed pack as the originating run.
use crate::checkpoint::input_digest;
use serde_json::Value;
use std::{fs::File, io::Write};

// 0xc1 is not a MessagePack value. An older reader must not silently treat
// a trial as a normal image. Non-trial images keep their original bytes.
const PREFIX: &[u8] = b"\xc1empire-trial-v1:";

#[derive(Default)]
pub(super) struct TrialStamp(Vec<u8>);

impl TrialStamp {
    pub(super) fn new(pack: Option<&Value>) -> Result<Self, String> {
        let Some(pack) = pack else {
            return Ok(Self::default());
        };
        let exe = std::env::current_exe()
            .and_then(File::open)
            .map_err(|e| e.to_string())?;
        let data = serde_json::to_vec(pack).map_err(|e| e.to_string())?;
        let mut header = PREFIX.to_vec();
        header.extend_from_slice(input_digest(exe)?.as_bytes());
        header.extend_from_slice(input_digest(data.as_slice())?.as_bytes());
        Ok(Self(header))
    }

    pub(super) fn write(&self, writer: &mut impl Write) -> Result<(), String> {
        writer.write_all(&self.0).map_err(|e| e.to_string())
    }

    pub(super) fn payload<'a>(&self, source: &'a [u8]) -> Result<&'a [u8], String> {
        if self.0.is_empty() && source.starts_with(PREFIX) {
            return Err("A trial snapshot needs the original --trial-pack".into());
        }
        source.strip_prefix(self.0.as_slice()).ok_or_else(|| {
            "Snapshot does not match this trial; use the original engine and --trial-pack".into()
        })
    }
}

#[test]
fn reload_needs_the_same_trial_even_before_the_changed_rule_triggers() {
    let plain = TrialStamp::default();
    let trial = TrialStamp::new(Some(&serde_json::json!({"late": 1}))).unwrap();
    let other = TrialStamp::new(Some(&serde_json::json!({"late": 2}))).unwrap();
    let original = [0x80];
    assert_eq!(plain.payload(&original).unwrap(), original);
    assert!(trial.payload(&original).is_err());
    let mut bytes = Vec::new();
    trial.write(&mut bytes).unwrap();
    bytes.extend(original);
    assert!(plain.payload(&bytes).is_err());
    assert!(other.payload(&bytes).is_err());
    assert_eq!(trial.payload(&bytes).unwrap(), original);
}
