#!/usr/bin/env python3
"""Compatibility shim; the implementation lives in `edge_runner.cli`."""

from edge_runner.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
