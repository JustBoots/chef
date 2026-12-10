import dataclasses
import keyword


class StructBase:
    def as_dict(self):
        return dataclasses.asdict(self)

    def replace(self, **changes):
        return dataclasses.replace(self, **changes)

    def __iter__(self):
        for field in dataclasses.fields(self):
            yield getattr(self, field.name)

    def __repr__(self):
        values = ", ".join(
            f"{field.name}={getattr(self, field.name)!r}"
            for field in dataclasses.fields(self)
        )
        return f"{type(self).__name__}({values})"


def Struct(name, fields, *, frozen=False, slots=False):
    if not isinstance(name, str) or not name.isidentifier() or keyword.iskeyword(name):
        raise TypeError("Struct name must be a valid identifier.")

    normalized = []
    for field in fields:
        if isinstance(field, str):
            field_name = field
            field_type = object
        elif isinstance(field, (tuple, list)) and len(field) in (2, 3):
            field_name, field_type = field[:2]
            if len(field) == 3:
                normalized.append((field_name, field_type, field[2]))
                continue
        else:
            raise TypeError("Struct fields must be names or (name, type) pairs.")

        if not isinstance(field_name, str) or not field_name.isidentifier() or keyword.iskeyword(field_name):
            raise TypeError(f"Invalid Struct field name: {field_name!r}.")
        normalized.append((field_name, field_type))

    names = [field[0] for field in normalized]
    if len(names) != len(set(names)):
        raise TypeError("Struct field names must be unique.")

    return dataclasses.make_dataclass(
        name,
        normalized,
        bases=(StructBase,),
        frozen=frozen,
        slots=slots,
    )
