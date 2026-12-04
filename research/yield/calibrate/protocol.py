"""Calibration / held-out protocol with a leakage guard enforced in code.

* `FitData` is the only way an optimiser objective obtains observations.  It refuses held-out ids and any id that is
  not on the calibration list, and records every id it served (the record goes into the calibration JSON).
* `freeze()` fixes the fitted parameter vector (SHA-256 of its canonical JSON).  `evaluate_heldout()` refuses a record
  whose hash does not match and appends every call to an audit log, so the number of looks at the held-out data is
  part of the published result (they were all seen by Righini and W4-70/72: "unblinded but unfitted").
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .common import OUT_DIR, sha256_text


class HeldOutLeakageError(RuntimeError):
    pass


class FitData:
    def __init__(self, family: str, calibration_ids, holdout_ids, loader):
        overlap = set(calibration_ids) & set(holdout_ids)
        if overlap:
            raise HeldOutLeakageError(f"{family}: calibration and held-out ids overlap: {sorted(overlap)}")
        self.family = family
        self.calibration_ids = tuple(calibration_ids)
        self.holdout_ids = tuple(holdout_ids)
        self._loader = loader
        self.served: list[str] = []

    def get(self, data_id: str):
        if data_id in self.holdout_ids:
            raise HeldOutLeakageError(f"{self.family}: '{data_id}' is held out and cannot be used in fitting")
        if data_id not in self.calibration_ids:
            raise HeldOutLeakageError(f"{self.family}: '{data_id}' is not a calibration id {self.calibration_ids}")
        self.served.append(data_id)
        return self._loader(data_id)


def canonical_hash(params: dict) -> str:
    return sha256_text(json.dumps(params, sort_keys=True, separators=(",", ":")))


def freeze(family: str, label: str, fitted: dict, fit_data: FitData, extra: dict | None = None) -> dict:
    rec = {"family": family, "label": label, "fitted": fitted, "fitted_sha256": canonical_hash(fitted),
           "calibration_ids": list(fit_data.calibration_ids), "holdout_ids": list(fit_data.holdout_ids),
           "ids_served_to_fit": sorted(set(fit_data.served)), "n_data_requests": len(fit_data.served)}
    if set(fit_data.served) & set(fit_data.holdout_ids):  # defence in depth; get() already refuses
        raise HeldOutLeakageError("held-out id served to fit")
    rec.update(extra or {})
    return rec


def audit_log_path() -> Path:
    return OUT_DIR / "heldout_audit_log.jsonl"


def log_heldout_look(record: dict, ids) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    entry = {"utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "family": record["family"],
             "label": record["label"], "fitted_sha256": record["fitted_sha256"], "ids": list(ids)}
    with open(audit_log_path(), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def require_frozen(record: dict, fitted_now: dict) -> None:
    if canonical_hash(fitted_now) != record["fitted_sha256"]:
        raise HeldOutLeakageError("fitted parameters changed after freeze; held-out evaluation refused")
