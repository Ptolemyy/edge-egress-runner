"""Reconcile wrapper for the renewal workflow.

Reads an inventory document on stdin:

    {"sessions": [{"id": 123, "status": "in_progress", "created_at": 1700000000}]}

and prints the plan as JSON so the workflow can act on it with `gh`.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from edge_runner.reconcile import plan  # noqa: E402 - path is set up above


def main() -> int:
    inventory = json.load(sys.stdin)
    result = plan(inventory, int(inventory.get("now") or time.time())).as_dict()
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
