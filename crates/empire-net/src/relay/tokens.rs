//! Reversible V1 row compression. No gameplay interpretation: even unknown
//! command fields stay intact, and the original typed decoder runs afterwards.
use std::sync::LazyLock;

use empire_contracts::generated::NetSeatState;

use super::NetError;

static TOKENS: LazyLock<[Option<String>; 32]> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../../tools/mp-server/src/turn-tokens-v2.json"
    ))
    .expect("checked-in V2 turn dictionary")
});

pub(super) fn pack(text: &str) -> String {
    let mut result = String::with_capacity(text.len());
    let mut start = 0;
    for (i, byte) in text.bytes().enumerate() {
        if i < start || !matches!(byte, b',' | b'{' | b'}' | b'"') {
            continue;
        }
        for (value, token) in TOKENS.iter().enumerate() {
            if let Some(token) = token
                && text[i..].starts_with(token)
            {
                result.push_str(&text[start..i]);
                result.push(char::from(value as u8));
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
    ) -> Result<&'a str, NetError> {
        scratch.clear();
        let mut start = 0;
        let mut bytes = text.bytes().enumerate();
        while let Some((i, code)) = bytes.next() {
            if code >= 32 {
                continue;
            }
            let (literal, used) = if code == 1 {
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
    fn matches_the_typescript_uplink_and_reverses_unusual_strings() {
        let input = r#"T[2,[{"type":"move","playerId":1,"entityIds":[41,42],"target":{"x":32002,"y":28000}}]]"#;
        assert_eq!(
            pack(input),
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
            let encoded = pack(row);
            assert_eq!(
                tokens
                    .expand(&encoded, &mut scratch, &mut remaining)
                    .unwrap(),
                row
            );
        }
        assert!(tokens.expand("\x0b", &mut scratch, &mut 0).is_err());
        assert!(
            tokens
                .expand("\x01!", &mut scratch, &mut remaining)
                .is_err()
        );
    }
}
