"""Entry point so the workflow can use ``python -m edge_runner``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
