"""CTest entry point for the independent registered derived-fruit CLI audit."""

from pathlib import Path
import sys


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("usage: derived_fruit_cli.py CROPSIM REPOSITORY [EVIDENCE OPTIONS]")
    repository = Path(sys.argv[2]).resolve(strict=True)
    sys.path.insert(0, str(repository))
    from research.wave4.derived_fruit.native_verification.run import main

    main()
