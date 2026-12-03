"""Verify the frozen public-data and accepted native installation manifests."""

import io
from pathlib import Path
from zipfile import ZipFile

from .custody import evidence_path, read_json, verified_bytes, verify_file, _zip_member


MANIFESTS = Path(__file__).parent / "manifests"


def _identity(record):
    return {"sha256": record["sha256"], "size_bytes": record["size_bytes"]}


def verify_inputs(literature_work):
    manifest = read_json(MANIFESTS / "inputs.json")
    for record in manifest["files"]:
        path = evidence_path(literature_work, record["path"])
        if "members" not in record:
            verify_file(path, **_identity(record))
            continue
        data = verified_bytes(path, **_identity(record))
        with ZipFile(io.BytesIO(data)) as archive:
            for member in record["members"]:
                _zip_member(archive, member["path"], **_identity(member))
    return manifest


def verify_build(build_root, build_id):
    """Check accepted installation bytes without executing the binary."""
    manifest = read_json(MANIFESTS / "builds.json")
    build = manifest["builds"][build_id]
    for artifact in build["files"]:
        verify_file(evidence_path(build_root, artifact["path"]), **_identity(artifact))
    return build
