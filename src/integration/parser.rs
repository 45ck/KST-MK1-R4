use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::fs;
use std::path::{Component, Path, PathBuf};

const MANIFEST: &str = "bundle.json";
const USAGE: &str = "integration-check <bundle-directory>";
const REQUIRED_MOTIONS: [&str; 5] = [
    "shoulder_abduction",
    "shoulder_flexion",
    "reach_forward",
    "recovery",
    "power_loss",
];

#[derive(Clone, Debug, PartialEq)]
enum Json {
    Null,
    Bool(bool),
    Number(f64),
    String(String),
    Array(Vec<Json>),
    Object(BTreeMap<String, Json>),
}

impl Json {
    fn object(&self, where_: &str) -> Result<&BTreeMap<String, Json>, String> {
        match self {
            Self::Object(value) => Ok(value),
            _ => Err(format!("{where_} must be an object")),
        }
    }

    fn array(&self, where_: &str) -> Result<&[Json], String> {
        match self {
            Self::Array(value) => Ok(value),
            _ => Err(format!("{where_} must be an array")),
        }
    }

    fn string(&self, where_: &str) -> Result<&str, String> {
        match self {
            Self::String(value) => Ok(value),
            _ => Err(format!("{where_} must be a string")),
        }
    }

    fn bool(&self, where_: &str) -> Result<bool, String> {
        match self {
            Self::Bool(value) => Ok(*value),
            _ => Err(format!("{where_} must be a Boolean")),
        }
    }

    fn number(&self, where_: &str) -> Result<f64, String> {
        match self {
            Self::Number(value) if value.is_finite() => Ok(*value),
            _ => Err(format!("{where_} must be a finite number")),
        }
    }
}

struct Parser<'a> {
    input: &'a [u8],
    at: usize,
}

impl<'a> Parser<'a> {
    fn new(input: &'a str) -> Self {
        Self {
            input: input.as_bytes(),
            at: 0,
        }
    }

    fn parse(mut self) -> Result<Json, String> {
        self.space();
        let value = self.value()?;
        self.space();
        if self.at != self.input.len() {
            return Err(format!("unexpected trailing JSON at byte {}", self.at));
        }
        Ok(value)
    }

    fn value(&mut self) -> Result<Json, String> {
        self.space();
        match self.peek() {
            Some(b'{') => self.object(),
            Some(b'[') => self.array(),
            Some(b'\"') => self.string().map(Json::String),
            Some(b't') => self.keyword(b"true", Json::Bool(true)),
            Some(b'f') => self.keyword(b"false", Json::Bool(false)),
            Some(b'n') => self.keyword(b"null", Json::Null),
            Some(b'-' | b'0'..=b'9') => self.number(),
            Some(byte) => Err(format!(
                "unexpected JSON byte {:?} at {}",
                byte as char, self.at
            )),
            None => Err("unexpected end of JSON".into()),
        }
    }

    fn object(&mut self) -> Result<Json, String> {
        self.take(b'{')?;
        self.space();
        let mut out = BTreeMap::new();
        if self.consume(b'}') {
            return Ok(Json::Object(out));
        }
        loop {
            self.space();
            if self.peek() != Some(b'\"') {
                return Err(format!("object key expected at byte {}", self.at));
            }
            let key = self.string()?;
            self.space();
            self.take(b':')?;
            let value = self.value()?;
            if out.insert(key.clone(), value).is_some() {
                return Err(format!("duplicate object key {key:?}"));
            }
            self.space();
            if self.consume(b'}') {
                break;
            }
            self.take(b',')?;
        }
        Ok(Json::Object(out))
    }

    fn array(&mut self) -> Result<Json, String> {
        self.take(b'[')?;
        self.space();
        let mut out = Vec::new();
        if self.consume(b']') {
            return Ok(Json::Array(out));
        }
        loop {
            out.push(self.value()?);
            self.space();
            if self.consume(b']') {
                break;
            }
            self.take(b',')?;
        }
        Ok(Json::Array(out))
    }

    fn string(&mut self) -> Result<String, String> {
        self.take(b'\"')?;
        let mut out = String::new();
        loop {
            let byte = self
                .next()
                .ok_or_else(|| "unterminated JSON string".to_owned())?;
            match byte {
                b'\"' => return Ok(out),
                b'\\' => {
                    let escaped = self
                        .next()
                        .ok_or_else(|| "unterminated JSON escape".to_owned())?;
                    match escaped {
                        b'\"' => out.push('\"'),
                        b'\\' => out.push('\\'),
                        b'/' => out.push('/'),
                        b'b' => out.push('\u{0008}'),
                        b'f' => out.push('\u{000c}'),
                        b'n' => out.push('\n'),
                        b'r' => out.push('\r'),
                        b't' => out.push('\t'),
                        b'u' => {
                            let first = self.hex4()?;
                            if (0xd800..=0xdbff).contains(&first) {
                                self.take(b'\\')?;
                                self.take(b'u')?;
                                let second = self.hex4()?;
                                if !(0xdc00..=0xdfff).contains(&second) {
                                    return Err("invalid low surrogate in JSON string".into());
                                }
                                let scalar = 0x10000
                                    + (((first - 0xd800) as u32) << 10)
                                    + (second - 0xdc00) as u32;
                                out.push(char::from_u32(scalar).ok_or("invalid Unicode scalar")?);
                            } else if (0xdc00..=0xdfff).contains(&first) {
                                return Err("unpaired low surrogate in JSON string".into());
                            } else {
                                out.push(
                                    char::from_u32(first as u32)
                                        .ok_or("invalid Unicode scalar")?,
                                );
                            }
                        }
                        _ => return Err(format!("invalid JSON escape at byte {}", self.at - 1)),
                    }
                }
                0x00..=0x1f => return Err("control byte in JSON string".into()),
                0x20..=0x7f => out.push(byte as char),
                _ => {
                    let start = self.at - 1;
                    let width = match byte {
                        0xc2..=0xdf => 2,
                        0xe0..=0xef => 3,
                        0xf0..=0xf4 => 4,
                        _ => return Err(format!("invalid UTF-8 at byte {start}")),
                    };
                    let end = start + width;
                    if end > self.input.len() {
                        return Err("truncated UTF-8 in JSON string".into());
                    }
                    let text = std::str::from_utf8(&self.input[start..end])
                        .map_err(|_| format!("invalid UTF-8 at byte {start}"))?;
                    out.push_str(text);
                    self.at = end;
                }
            }
        }
    }

    fn hex4(&mut self) -> Result<u16, String> {
        let mut value = 0u16;
        for _ in 0..4 {
            let byte = self.next().ok_or("truncated Unicode escape")?;
            value = value
                .checked_mul(16)
                .and_then(|v| {
                    let digit = match byte {
                        b'0'..=b'9' => byte - b'0',
                        b'a'..=b'f' => byte - b'a' + 10,
                        b'A'..=b'F' => byte - b'A' + 10,
                        _ => return None,
                    };
                    v.checked_add(digit as u16)
                })
                .ok_or("invalid Unicode escape")?;
        }
        Ok(value)
    }

    fn number(&mut self) -> Result<Json, String> {
        let start = self.at;
        self.consume(b'-');
        match self.peek() {
            Some(b'0') => {
                self.at += 1;
                if matches!(self.peek(), Some(b'0'..=b'9')) {
                    return Err(format!("leading zero in JSON number at byte {start}"));
                }
            }
            Some(b'1'..=b'9') => {
                self.at += 1;
                while matches!(self.peek(), Some(b'0'..=b'9')) {
                    self.at += 1;
                }
            }
            _ => return Err(format!("invalid JSON number at byte {start}")),
        }
        if self.consume(b'.') {
            let digits = self.at;
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.at += 1;
            }
            if self.at == digits {
                return Err(format!("missing fractional digits at byte {start}"));
            }
        }
        if matches!(self.peek(), Some(b'e' | b'E')) {
            self.at += 1;
            if matches!(self.peek(), Some(b'+' | b'-')) {
                self.at += 1;
            }
            let digits = self.at;
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.at += 1;
            }
            if self.at == digits {
                return Err(format!("missing exponent digits at byte {start}"));
            }
        }
        let text = std::str::from_utf8(&self.input[start..self.at]).unwrap();
        let number = text
            .parse::<f64>()
            .ok()
            .filter(|value| value.is_finite())
            .ok_or_else(|| format!("nonfinite or invalid JSON number {text:?}"))?;
        Ok(Json::Number(number))
    }

    fn keyword(&mut self, text: &[u8], value: Json) -> Result<Json, String> {
        if self.input.get(self.at..self.at + text.len()) == Some(text) {
            self.at += text.len();
            Ok(value)
        } else {
            Err(format!("invalid JSON keyword at byte {}", self.at))
        }
    }

    fn space(&mut self) {
        while matches!(self.peek(), Some(b' ' | b'\n' | b'\r' | b'\t')) {
            self.at += 1;
        }
    }

    fn peek(&self) -> Option<u8> {
        self.input.get(self.at).copied()
    }

    fn next(&mut self) -> Option<u8> {
        let out = self.peek()?;
        self.at += 1;
        Some(out)
    }

    fn consume(&mut self, expected: u8) -> bool {
        if self.peek() == Some(expected) {
            self.at += 1;
            true
        } else {
            false
        }
    }

    fn take(&mut self, expected: u8) -> Result<(), String> {
        if self.consume(expected) {
            Ok(())
        } else {
            Err(format!(
                "expected {:?} at byte {}",
                expected as char, self.at
            ))
        }
    }
}

fn parse_json(text: &str) -> Result<Json, String> {
    Parser::new(text).parse()
}

fn required<'a>(object: &'a BTreeMap<String, Json>, key: &str, where_: &str) -> Result<&'a Json, String> {
    object
        .get(key)
        .ok_or_else(|| format!("{where_}.{key} is required"))
}

fn exact_keys(object: &BTreeMap<String, Json>, allowed: &[&str], where_: &str) -> Result<(), String> {
    let allowed: BTreeSet<_> = allowed.iter().copied().collect();
    for key in object.keys() {
        if !allowed.contains(key.as_str()) {
            return Err(format!("{where_}.{key} is not permitted"));
        }
    }
    Ok(())
}

fn nonempty(value: &Json, where_: &str) -> Result<String, String> {
    let text = value.string(where_)?;
    if text.trim().is_empty() {
        Err(format!("{where_} must not be empty"))
    } else {
        Ok(text.to_owned())
    }
}

fn in_range(value: &Json, where_: &str, low: f64, high: f64) -> Result<f64, String> {
    let number = value.number(where_)?;
    if (low..=high).contains(&number) {
        Ok(number)
    } else {
        Err(format!("{where_} must be in {low}..={high}, got {number}"))
    }
}

