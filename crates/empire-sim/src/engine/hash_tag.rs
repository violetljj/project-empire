use serde::{Serialize, ser};

/// Reads a unit variant's serde rename directly, without allocating a JSON value.
pub(super) struct WireTag;
type Error = serde::de::value::Error;
type Name = Result<&'static str, Error>;
type Unsupported = ser::Impossible<&'static str, Error>;

fn expected_tag() -> Error {
    ser::Error::custom("expected a unit enum variant")
}

macro_rules! unsupported_values {
    ($($method:ident($($name:ident: $ty:ty),*);)*) => {$(
        fn $method(self, $($name: $ty),*) -> Name {
            Err(expected_tag())
        }
    )*};
}

macro_rules! unsupported_collections {
    ($($method:ident($($name:ident: $ty:ty),*);)*) => {$(
        fn $method(self, $($name: $ty),*) -> Result<Unsupported, Error> {
            Err(expected_tag())
        }
    )*};
}

impl ser::Serializer for WireTag {
    type Ok = &'static str;
    type Error = Error;
    type SerializeSeq = Unsupported;
    type SerializeTuple = Unsupported;
    type SerializeTupleStruct = Unsupported;
    type SerializeTupleVariant = Unsupported;
    type SerializeMap = Unsupported;
    type SerializeStruct = Unsupported;
    type SerializeStructVariant = Unsupported;

    fn serialize_unit_variant(self, _: &'static str, _: u32, variant: &'static str) -> Name {
        Ok(variant)
    }

    fn serialize_none(self) -> Name {
        Ok("")
    }

    fn serialize_some<T: Serialize + ?Sized>(self, value: &T) -> Name {
        value.serialize(self)
    }

    fn serialize_newtype_struct<T: Serialize + ?Sized>(self, _: &'static str, _: &T) -> Name {
        Err(expected_tag())
    }

    fn serialize_newtype_variant<T: Serialize + ?Sized>(
        self,
        _: &'static str,
        _: u32,
        _: &'static str,
        _: &T,
    ) -> Name {
        Err(expected_tag())
    }

    unsupported_values! {
        serialize_bool(_value: bool);
        serialize_i8(_value: i8);
        serialize_i16(_value: i16);
        serialize_i32(_value: i32);
        serialize_i64(_value: i64);
        serialize_u8(_value: u8);
        serialize_u16(_value: u16);
        serialize_u32(_value: u32);
        serialize_u64(_value: u64);
        serialize_f32(_value: f32);
        serialize_f64(_value: f64);
        serialize_char(_value: char);
        serialize_str(_value: &str);
        serialize_bytes(_value: &[u8]);
        serialize_unit();
        serialize_unit_struct(_name: &'static str);
    }

    unsupported_collections! {
        serialize_seq(_len: Option<usize>);
        serialize_tuple(_len: usize);
        serialize_tuple_struct(_name: &'static str, _len: usize);
        serialize_tuple_variant(_name: &'static str, _index: u32, _variant: &'static str, _len: usize);
        serialize_map(_len: Option<usize>);
        serialize_struct(_name: &'static str, _len: usize);
        serialize_struct_variant(_name: &'static str, _index: u32, _variant: &'static str, _len: usize);
    }
}
