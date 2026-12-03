"""Local CLI. Only complete reference artifacts are published."""

import argparse
import json
import sys

from . import NumericalFailure, RequestError, load_request, publish_result, simulate


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the authored derived-fruit/1 reference")
    parser.add_argument("--input", required=True, help="canonical request JSON")
    parser.add_argument("--output", required=True, help="new result path within an existing directory")
    args = parser.parse_args(argv)
    try:
        request = load_request(args.input)
    except (OSError, RequestError) as error:
        print(json.dumps({"status": "invalid_request", "message": str(error)}), file=sys.stderr)
        return 2
    try:
        result = simulate(request).to_dict()
    except NumericalFailure as error:
        print(json.dumps(error.to_dict(), allow_nan=False), file=sys.stderr)
        return 3
    try:
        publish_result(args.output, result)
    except OSError as error:
        print(json.dumps({"status": "publication_failure", "message": str(error)}), file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
