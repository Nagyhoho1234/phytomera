"""Byte custody shared by the public validation adapters."""

import hashlib
import io
import json
import re
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


SHA256 = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")


def evidence_path(root, relative):
    """Resolve a portable, exact relative path without escaping its declared root."""
    if not isinstance(relative, str):
        raise ValueError("evidence path must be a string")
    path = PurePosixPath(relative)
    if (path.is_absolute() or path.as_posix() != relative or path == PurePosixPath(".")
            or ".." in path.parts or re.search(r'[\\:*?"<>|\x00-\x1f]', relative)
            or any(part.rstrip(" .") != part for part in path.parts)):
        raise ValueError(f"invalid relative evidence path: {relative!r}")
    root = Path(root).resolve()
    resolved = root.joinpath(*path.parts).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"evidence path escapes its root: {relative!r}")
    return resolved


def _check_pin(sha256, size_bytes):
    if not isinstance(sha256, str) or not SHA256.fullmatch(sha256):
        raise ValueError("expected lowercase SHA-256")
    if type(size_bytes) is not int or size_bytes < 0:
        raise ValueError("expected nonnegative byte count")


def verify_bytes(data, *, sha256, size_bytes, label):
    _check_pin(sha256, size_bytes)
    if len(data) != size_bytes or hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"byte identity mismatch: {label}")
    return data


def file_identity(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
            size += len(block)
    return {"sha256": digest.hexdigest(), "size_bytes": size}


def verify_file(path, *, sha256, size_bytes):
    _check_pin(sha256, size_bytes)
    if file_identity(path) != {"sha256": sha256, "size_bytes": size_bytes}:
        raise ValueError(f"byte identity mismatch: {path}")


def verified_bytes(path, *, sha256, size_bytes):
    """Verify the exact snapshot handed to the caller, with a pinned read limit."""
    _check_pin(sha256, size_bytes)
    with Path(path).open("rb") as stream:
        data = stream.read(size_bytes + 1)
    return verify_bytes(data, sha256=sha256, size_bytes=size_bytes, label=path)


def _zip_member(archive, member, *, sha256, size_bytes):
    _check_pin(sha256, size_bytes)
    matches = [item for item in archive.infolist() if item.filename == member]
    if len(matches) != 1 or matches[0].is_dir() or matches[0].file_size != size_bytes:
        raise ValueError(f"missing, ambiguous or incorrectly sized ZIP member: {member!r}")
    with archive.open(matches[0]) as stream:
        data = stream.read(size_bytes + 1)
    return verify_bytes(data, sha256=sha256, size_bytes=size_bytes, label=member)


def verified_zip_member(path, member, *, archive_sha256, archive_size_bytes,
                        member_sha256, member_size_bytes):
    data = verified_bytes(path, sha256=archive_sha256, size_bytes=archive_size_bytes)
    with ZipFile(io.BytesIO(data)) as archive:
        return _zip_member(archive, member, sha256=member_sha256, size_bytes=member_size_bytes)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"invalid JSON number: {value}")


def decode_json(data):
    return json.loads(data, object_pairs_hook=_unique_pairs, parse_constant=_invalid_constant)


def read_json(path):
    return decode_json(Path(path).read_bytes())


def write_text(path, value):
    """Publish a complete UTF-8 file by replacing an existing output atomically."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                     prefix=f".{path.name}.", dir=path.parent,
                                     delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(value)
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path, payload):
    payload = json.dumps(payload, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
    write_text(path, payload + "\n")
