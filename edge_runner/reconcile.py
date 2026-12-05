"""Renewal planning.

The workflow supplies a snapshot of live sessions and applies the plan this
module prints. Keeping the table here means the platform calls stay in YAML while
the part that is easy to get wrong stays unit-tested.
"""

from __future__ import annotations

from dataclasses import dataclass, field

ALIVE_STATES = frozenset({"queued", "in_progress", "requested", "waiting", "pending"})
STANDARD_LIFETIME_MINUTES = 330
MAX_ALIVE = 2
STANDBY_LEAD_MINUTES = 50


@dataclass(frozen=True)
class Session:
    id: int
    status: str
    created_at: int

    @property
    def alive(self) -> bool:
        return self.status in ALIVE_STATES


@dataclass
class Plan:
    dispatch: bool = False
    cancel: list[int] = field(default_factory=list)
    reason: str = ""
    duration_minutes: int = STANDARD_LIFETIME_MINUTES

    def as_dict(self) -> dict:
        return {
            "dispatch": self.dispatch,
            "cancel": self.cancel,
            "reason": self.reason,
            "duration_minutes": self.duration_minutes,
        }


def plan(inventory: dict, now: int) -> Plan:
    """Decide what the pool needs.

    Order matters: retiring the surplus happens before refilling, otherwise a
    pool that is one over budget also queues a third session.
    """

    sessions = sorted(
        (Session(int(item["id"]), str(item["status"]), int(item["created_at"])) for item in inventory.get("sessions", [])),
        key=lambda session: session.created_at,
    )
    alive = [session for session in sessions if session.alive]

    if len(alive) > MAX_ALIVE:
        surplus = alive[: len(alive) - MAX_ALIVE]
        return Plan(
            dispatch=len(alive) - len(surplus) < 1,
            cancel=[session.id for session in surplus],
            reason=f"retiring {len(surplus)} surplus session(s) over a budget of {MAX_ALIVE}",
        )

    if not alive:
        return Plan(dispatch=True, reason="no live session")

    age_minutes = (now - alive[0].created_at) // 60
    if age_minutes >= STANDARD_LIFETIME_MINUTES - STANDBY_LEAD_MINUTES:
        return Plan(dispatch=True, reason=f"oldest session is {age_minutes} minutes old; standby due")

    return Plan(reason=f"pool healthy; oldest session is {age_minutes} minutes old")
