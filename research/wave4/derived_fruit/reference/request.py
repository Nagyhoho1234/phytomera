"""Canonical request input and atomic result publication."""

import json
import math
import os
import stat
import tempfile
from collections.abc import Mapping, Set
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

CONTRACT = "derived-fruit/1"
MAX_BYTES = 4_194_304
MAX_SAMPLES = 16_384
STATE_FIELDS = ("sucrose_umol", "hexose_umol", "repeat_umol", "water_g")
PARAMETER_FIELDS = (
    "hydrolysis_per_min", "maintenance_umol_per_min", "construction_umol_per_min",
    "growth_oxidation_per_repeat",
)
FORCING_FIELDS = (
    "accepted_sucrose_umol_per_min", "phloem_solvent_g_per_min",
    "xylem_solvent_g_per_min", "evaporation_g_per_min", "temperature_c",
)


class RequestError(ValueError):
    """The input does not match the admitted request."""


@dataclass(frozen=True)
class Segment:
    end_min: Fraction
    forcing: tuple[Fraction, ...]


@dataclass(frozen=True)
class Request:
    opening: tuple[Fraction, ...]
    parameters: tuple[Fraction, ...]
    forcing: tuple[Segment, ...]
    sample_minutes: tuple[Fraction, ...]


def _checked_depth(source: str) -> None:
    depth = 0
    quoted = escaped = False
    for char in source:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > 3:
                raise RequestError("JSON request exceeds three nested containers")
        elif char in "]}":
            depth -= 1


def _pairs(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            raise RequestError(f"duplicate JSON key {key!r}")
        record[key] = value
    return record


def _number(token: str) -> float:
    value = float(token)
    significand = token.lower().partition("e")[0]
    if not math.isfinite(value) or (value == 0 and any(char in "123456789" for char in significand)):
        raise RequestError("numeric token overflows or rounds a nonzero value to zero")
    return 0.0 if value == 0 else value


def _constant(token: str):
    raise RequestError(f"nonfinite JSON value {token}")


def _record(record, fields, label):
    if not isinstance(record, dict) or set(record) != set(fields):
        raise RequestError(f"{label} must contain exactly {', '.join(fields)}")
    return record


def _bounded(value, minimum, maximum, label):
    if type(value) is not float or not minimum <= value <= maximum:
        raise RequestError(f"{label} must be a binary64 number in [{minimum}, {maximum}]")
    return Fraction(value)


def _fields(record, fields, bounds, label):
    _record(record, fields, label)
    return tuple(
        _bounded(record[field], lo, hi, f"{label}.{field}")
        for field, (lo, hi) in zip(fields, bounds, strict=True)
    )


def validate_sample_minutes(values, horizon: Fraction) -> tuple[Fraction, ...]:
    """Validate an ordered grid while consuming at most MAX_SAMPLES + 1 values."""
    if isinstance(values, (str, bytes, bytearray, memoryview, Mapping, Set)):
        raise RequestError("sample_minutes must be an ordered iterable of binary64 numbers")
    try:
        iterator = iter(values)
    except TypeError as error:
        raise RequestError("sample_minutes must be an ordered iterable of binary64 numbers") from error
    result = []
    for index, value in enumerate(iterator):
        if index == MAX_SAMPLES:
            raise RequestError("sample_minutes must contain at most 16384 times")
        if type(value) not in (int, float):
            raise RequestError("sample_minutes values must be built-in int or float")
        try:
            numeric = float(value)
        except OverflowError as error:
            raise RequestError("sample_minutes integer overflows binary64") from error
        stamp = _bounded(numeric, 0, float(horizon), "sample_minutes value")
        if result and stamp <= result[-1]:
            raise RequestError("sample_minutes must be strictly increasing")
        result.append(stamp)
    return tuple(result)


def parse_request(source: bytes) -> Request:
    if len(source) > MAX_BYTES:
        raise RequestError("JSON request exceeds 4194304 bytes")
    try:
        decoded = source.decode("utf-8")
        _checked_depth(decoded)
        obj = json.loads(
            decoded, object_pairs_hook=_pairs, parse_int=_number, parse_float=_number,
            parse_constant=_constant,
        )
    except (UnicodeError, json.JSONDecodeError, ArithmeticError, OverflowError) as error:
        raise RequestError(f"invalid UTF-8 JSON request: {error}") from error
    _record(obj, ("contract", "opening", "parameters", "forcing", "sample_minutes"), "request")
    if obj["contract"] != CONTRACT:
        raise RequestError(f"contract must be {CONTRACT}")
    opening = _fields(obj["opening"], STATE_FIELDS, ((0, 1_000_000),) * 3 + ((0, 1000),), "opening")
    parameters = _fields(
        obj["parameters"], PARAMETER_FIELDS, ((0, 1), (0, 10_000), (0, 10_000), (0, 10)),
        "parameters",
    )
    if not isinstance(obj["forcing"], list) or not 1 <= len(obj["forcing"]) <= 1024:
        raise RequestError("forcing must contain 1 to 1024 segments")
    forcing = []
    start = Fraction(0)
    for index, row in enumerate(obj["forcing"]):
        end, *values = _fields(
            row, ("end_min", *FORCING_FIELDS),
            ((0, 10_000), (0, 10_000), (0, 16), (-16, 16), (0, 16), (0, 40)),
            f"forcing[{index}]",
        )
        if end - start < Fraction(1, 1_000_000):
            raise RequestError(f"forcing[{index}] duration must be at least 0.000001 min")
        forcing.append(Segment(end, tuple(values)))
        start = end
    if not isinstance(obj["sample_minutes"], list):
        raise RequestError("sample_minutes must be a JSON array")
    samples = validate_sample_minutes(obj["sample_minutes"], start)
    return Request(opening, parameters, tuple(forcing), samples)


def load_request(path: str | os.PathLike) -> Request:
    with open(path, "rb") as stream:
        return parse_request(stream.read(MAX_BYTES + 1))


def canonical_bytes(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def _regular_output(path: Path) -> None:
    # Inspect the destination without following links and each ancestor without resolving it.
    for ancestor in (*reversed(path.parents), path):
        destination = ancestor == path
        try:
            status = ancestor.lstat()
        except FileNotFoundError:
            if destination:
                continue
            raise
        reparse = getattr(status, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if destination:
            raise FileExistsError(f"output path already exists: {ancestor}")
        if reparse or not stat.S_ISDIR(status.st_mode):
            raise OSError(f"output path contains a link, reparse point or non-filesystem target: {ancestor}")


def publish_result(path: str | os.PathLike, data: dict) -> None:
    # Absolute lexical path keeps the lstat checks meaningful on Windows junctions.
    destination = Path(path).absolute()
    payload = canonical_bytes(data)
    _regular_output(destination)
    staged = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix=".derived-fruit-", dir=destination.parent, delete=False) as stream:
            staged = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        _regular_output(destination)
        os.link(staged, destination)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
