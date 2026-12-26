//! Reversible V1 row compression. No gameplay interpretation: even unknown
//! command fields stay intact, and the original typed decoder runs afterwards.
use std::sync::LazyLock;

use empire_contracts::generated::{ClientNetMessage, NetSeatState};

use super::{NetError, compact};

static TOKENS: LazyLock<[Option<String>; 32]> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../../tools/mp-server/src/turn-tokens-v2.json"
    ))
    .expect("checked-in V2 turn dictionary")
});

// Only negotiated V3 sockets may use the NUL + printable byte extension.
// Both endpoints match exact JSON fragments, not gameplay command variants.
static EXTENDED: LazyLock<Vec<String>> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../../tools/mp-server/src/turn-tokens-v3.json"
    ))
    .expect("checked-in V3 turn dictionary")
});

// Bucket by the first distinguishing byte. A long selection contains many
// commas but no field names, so most positions need no string comparisons.
fn bucket(bytes: &[u8]) -> Option<usize> {
    let key = match bytes {
        [b',' | b'{', b'"', key, ..] | [b'"' | b',', key, ..] => *key,
        [b'}', ..] => b'}',
        _ => return None,
    };
    key.is_ascii().then_some(usize::from(key))
}

type Candidates = [Vec<(u8, &'static str)>; 128];
static CANDIDATES: LazyLock<Candidates> = LazyLock::new(|| {
    let mut table: Candidates = std::array::from_fn(|_| Vec::new());
    assert!(EXTENDED.len() <= 94);
    // Long extensions such as a whole key-value pair precede the V2 key.
    let extra = EXTENDED.iter().enumerate().map(|(i, s)| (33 + i as u8, s));
    let base = TOKENS
        .iter()
        .enumerate()
        .filter_map(|(i, s)| Some((i as u8, s.as_ref()?)));
    for (code, literal) in extra.chain(base) {
        let key = bucket(literal.as_bytes()).expect("checked-in token prefix");
        table[key].push((code, literal));
    }
    table
});

pub(super) fn encode(message: &ClientNetMessage) -> Result<String, NetError> {
    match message {
        ClientNetMessage::HashReport { tick, state_hash } => {
            Ok(format!("h{tick:x}{state_hash:08x}"))
        }
        ClientNetMessage::TurnCommands { .. } => Ok(pack(&compact::encode(message)?, false)),
        _ => compact::encode(message),
    }
}

pub(super) fn pack(text: &str, stream: bool) -> String {
    let mut result = String::with_capacity(text.len());
    let mut start = 0;
    for i in 0..text.len() {
        if i < start {
            continue;
        }
        let Some(key) = bucket(&text.as_bytes()[i..]) else {
            continue;
        };
        for &(value, token) in &CANDIDATES[key] {
            if (stream || value < 32) && text[i..].starts_with(token) {
                result.push_str(&text[start..i]);
                if value >= 33 {
                    result.push('\0');
                }
                result.push(char::from(value));
                start = i + token.len();
                break;
            }
        }
    }
    result.push_str(&text[start..]);
    result
}

#[derive(Default)]
pub(super) struct TurnTokens {
    authors: Vec<Option<String>>,
}

impl TurnTokens {
    pub(super) fn open(&mut self, seats: &[NetSeatState]) {
        // Index the exact opening order, including repeated IDs in co-rule
        // arrays. Never trust aliases to inject arbitrary JSON fragments.
        self.authors = seats
            .iter()
            .flat_map(|seat| {
                seat.client_id
                    .iter()
                    .filter(|id| !id.is_empty())
                    .chain(seat.co_rulers.iter().flatten())
            })
            .take(94)
            .map(|id| {
                ((1..=64).contains(&id.len())
                    && id
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'-' | b'_')))
                .then(|| format!(r#","clientId":"{id}""#))
            })
            .collect();
    }

    pub(super) fn expand<'a>(
        &self,
        text: &'a str,
        scratch: &'a mut String,
        remaining: &mut usize,
        stream: bool,
    ) -> Result<&'a str, NetError> {
        scratch.clear();
        let mut start = 0;
        let mut bytes = text.bytes().enumerate();
        while let Some((i, code)) = bytes.next() {
            if code >= 32 {
                continue;
            }
            let (literal, used) = if code == 0 && stream {
                let fragment = bytes
                    .next()
                    .and_then(|(_, alias)| alias.checked_sub(33))
                    .and_then(|index| EXTENDED.get(usize::from(index)))
                    .ok_or(NetError::Protocol("invalid extended turn token"))?;
                (fragment.as_str(), 2)
            } else if code == 1 {
                let author = bytes
                    .next()
                    .and_then(|(_, alias)| alias.checked_sub(33))
                    .and_then(|index| self.authors.get(usize::from(index)))
                    .and_then(Option::as_deref)
                    .ok_or(NetError::Protocol("invalid turn author token"))?;
                (author, 2)
            } else {
                (
                    TOKENS[usize::from(code)]
                        .as_deref()
                        .ok_or(NetError::Protocol("invalid turn token"))?,
                    1,
                )
            };
            *remaining = remaining
                .checked_sub(literal.len() - used)
                .ok_or(NetError::Protocol("expanded turn frame exceeds limit"))?;
            scratch.push_str(&text[start..i]);
            scratch.push_str(literal);
            start = i + used;
        }
        if start == 0 {
            return Ok(text);
        }
        scratch.push_str(&text[start..]);
        Ok(scratch)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn literal_extensions_are_v3_only_and_share_the_expansion_budget() {
        let dictionary = TurnTokens::default();
        let mut scratch = String::new();
        for (id, fragment) in EXTENDED.iter().enumerate() {
            let code = format!("\0{}", char::from(33 + id as u8));
            assert_eq!(pack(fragment, true), code);
            assert!(!pack(fragment, false).contains('\0'));
            assert!(
                dictionary
                    .expand(&code, &mut scratch, &mut 1024, false)
                    .is_err()
            );
            let mut budget = fragment.len() - code.len();
            assert_eq!(
                dictionary
                    .expand(&code, &mut scratch, &mut budget, true)
                    .unwrap(),
                fragment
            );
            assert_eq!(budget, 0);
            assert!(
                dictionary
                    .expand(&code, &mut scratch, &mut budget, true)
                    .is_err()
            );
        }
        let row = r#"["attack_target",{"custom":"🌿\u0000\"line\"","formation":"line"}]"#;
        let code = pack(row, true);
        assert!(code.contains("\0%") && code.contains("\0$"));
        assert_eq!(
            dictionary
                .expand(&code, &mut scratch, &mut 1024, true)
                .unwrap(),
            row
        );
        for bad in ["\0", "\0~", "\0河", "\0\0"] {
            assert!(
                dictionary
                    .expand(bad, &mut scratch, &mut 1024, true)
                    .is_err()
            );
        }
    }

    #[test]
    fn matches_the_typescript_uplink_and_reverses_unusual_strings() {
        for (index, literal) in TOKENS.iter().enumerate() {
            if let Some(literal) = literal {
                assert_eq!(pack(literal, false), char::from(index as u8).to_string());
            }
        }
        let input = r#"T[2,[{"type":"move","playerId":1,"entityIds":[41,42],"target":{"x":32002,"y":28000}}]]"#;
        assert_eq!(
            pack(input, false),
            "T[2,[\x03\x0b\x041\x06[41,42]\x0732002\x0828000}\x19"
        );
        let mut scratch = String::new();
        let tokens = TurnTokens::default();
        let mut remaining = 1024;
        for row in [
            input,
            r#"["混合🌿\u0001\n\"type\"","move",3,0,[]]"#,
            "T[9,[]]",
        ] {
            let encoded = pack(row, false);
            assert_eq!(
                tokens
                    .expand(&encoded, &mut scratch, &mut remaining, false)
                    .unwrap(),
                row
            );
        }
        assert!(tokens.expand("\x0b", &mut scratch, &mut 0, false).is_err());
        assert!(
            tokens
                .expand("\x01!", &mut scratch, &mut remaining, false)
                .is_err()
        );
    }
}
