# Licence note for the WOFOST data in this directory

`wofost72/*.yaml` are the WOFOST 7.2 reference-case files of PCSE (https://github.com/ajwdewit/pcse, commit
`cb2286e63cc1c62a652baad10b61f555a4a579a4`, folder `tests/test_data/wofost72/`), and `crop_parameters/*.yaml` are
from https://github.com/ajwdewit/WOFOST_crop_parameters (commit `fc6eda46ea0081eb0ad31fa92ea49fea60e11075`).
Both are (c) Wageningen Environmental Research, A. de Wit, and are licensed under the EUPL 1.1 (or later).

They are used as data only: as verification targets and as the source of crop parameter values (provenance label
[M-sw]). The CropSim C++ engine in `core/models/yield/wofost/` was written fresh from the published algorithm and
contains no PCSE source code. `pcse` (pip) is used only as a verification oracle in the project venv.
Files are fetched by `research/yield/wofost/fetch_pcse_cases.py`; SHA-256 values are in `MANIFEST.json`.
`.gitattributes` keeps the files byte-exact.
