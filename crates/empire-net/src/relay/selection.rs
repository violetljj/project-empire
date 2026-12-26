//! V3 group orders. Replace only the numeric array after V2 token 06,
//! retaining the exact selection order and every command/author field.
//! See tools/mp-server/src/turn-selection.ts for the other endpoint.
use std::{borrow::Cow, fmt::Write};

use super::NetError;

const LIMIT: usize = 1024;

fn encode_group(body: &str) -> Option<String> {
    if body.len() > 11 * LIMIT || !body.contains(',') {
        return None;
    }
    let mut previous = 0_i64;
    let mut encoded = String::new();
    for (i, decimal) in body.split(',').enumerate() {
        if i >= LIMIT || decimal.starts_with(['0', '+']) {
            return None;
        }
        let id = i64::from(decimal.parse::<u32>().ok()?);
        let delta = id - previous;
        previous = id;
        // A signed delta between arbitrary u32s needs up to 33 bits.
        let mut value = ((delta << 1) ^ (delta >> 63)) as u64;
        while value >= 32 {
            encoded.push(char::from(65 + (value & 31) as u8));
            value >>= 5;
        }
        encoded.push(char::from(33 + value as u8));
    }
    (encoded.len() < body.len()).then_some(encoded)
}

pub(super) fn pack(text: String) -> String {
    let mut start = 0;
    let mut packed = String::new();
    for (marker, _) in text.match_indices("\x06[") {
        let Some((body, _)) = text[marker + 2..].split_once(']') else {
            break;
        };
        if let Some(group) = encode_group(body) {
            packed.push_str(&text[start..=marker]);
            packed.push('\t');
            packed.push_str(&group);
            packed.push('~');
            start = marker + 3 + body.len();
        }
    }
    if start == 0 {
        return text;
    }
    packed.push_str(&text[start..]);
    packed
}

fn decode_group(body: &str) -> Option<String> {
    if body.is_empty() || body.len() > 7 * LIMIT {
        return None;
    }
    let mut previous = 0_i64;
    let mut count = 0;
    let mut value = 0_i64;
    let mut shift = 0;
    let mut out = String::from("[");
    for byte in body.bytes() {
        let digit = byte.checked_sub(33)?;
        if digit > 63 || shift > 30 {
            return None;
        }
        value |= i64::from(digit & 31) << shift;
        if digit >= 32 {
            shift += 5;
            continue;
        }
        if digit == 0 && shift != 0 {
            return None;
        }
        previous += (value >> 1) ^ -(value & 1);
        if !(1..=i64::from(u32::MAX)).contains(&previous) || count >= LIMIT {
            return None;
        }
        if count > 0 {
            out.push(',');
        }
        write!(out, "{previous}").ok()?;
        count += 1;
        value = 0;
        shift = 0;
    }
    out.push(']');
    (shift == 0 && out.len() > body.len() + 2).then_some(out)
}

pub(super) fn expand<'a>(text: &'a str, remaining: &mut usize) -> Result<Cow<'a, str>, NetError> {
    let mut start = 0;
    let mut out = String::new();
    while let Some(offset) = text[start..].find("\x06\t") {
        let marker = start + offset;
        let (body, _) = text[marker + 2..]
            .split_once('~')
            .ok_or(NetError::Protocol("incomplete selection"))?;
        let ids = decode_group(body).ok_or(NetError::Protocol("invalid selection"))?;
        *remaining = remaining
            .checked_sub(ids.len() - body.len() - 2)
            .ok_or(NetError::Protocol("expanded turn frame exceeds limit"))?;
        out.push_str(&text[start..=marker]);
        out.push_str(&ids);
        start = marker + body.len() + 3;
    }
    if start == 0 {
        return Ok(Cow::Borrowed(text));
    }
    out.push_str(&text[start..]);
    Ok(Cow::Owned(out))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn selected_groups_round_trip_order_duplicates_and_large_differences() {
        for (array, packed) in [
            ("[41,42]", "S##"),
            ("[1010,1011,1014,1014,1,24]", "E`\"#'!J`\"O\""),
            ("[3228,2999,3777,2]", "YJ'J/UQ\"^L("),
        ] {
            let input = format!("文\x06{array}|\x06{array}🌿");
            let wire = pack(input.clone());
            assert_eq!(wire, format!("文\x06\t{packed}~|\x06\t{packed}~🌿"));
            assert!(expand(&wire, &mut 0).is_err());
            let mut bytes = input.len() - wire.len();
            assert_eq!(expand(&wire, &mut bytes).unwrap(), input);
            assert_eq!(bytes, 0);
        }
        let extreme = "\x06[4294967295,1,4294967295,1,2,3,4,5,6,7,8,9]";
        let packed = pack(extreme.to_owned());
        assert!(packed.len() < extreme.len());
        assert_eq!(expand(&packed, &mut 100).unwrap(), extreme);
    }

    #[test]
    fn malformed_or_oversized_groups_are_not_valid_commands() {
        for input in [
            "\x06\t~",
            "\x06\tQ~",
            "\x06\tQ###",
            "\x06\t!~",
            "\x06\t河~",
            "\x06\tAAAAAAA!~",
            "\x06\tA!~",
        ] {
            assert!(expand(input, &mut 1024).is_err());
        }
        assert!(expand(&format!("\x06\t{}~", "#".repeat(1025)), &mut 10000).is_err());
    }
}
