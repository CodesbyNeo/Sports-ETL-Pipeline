from __future__ import annotations

import logging
from dataclasses import dataclass, field

from etl.models import Match, StandingRow, Team, TopScorer

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    passed: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def fail(self, msg: str):
        self.passed = False
        self.errors.append(msg)

    def warn(self, msg: str):
        self.warnings.append(msg)

    def summary(self) -> str:
        status = "PASSED" if self.passed else "FAILED"
        parts = [f"Validation {status}"]
        if self.errors:
            parts.append(f"{len(self.errors)} error(s): {'; '.join(self.errors[:3])}")
        if self.warnings:
            parts.append(f"{len(self.warnings)} warning(s)")
        return " | ".join(parts)


def validate_teams(teams: list[Team]) -> ValidationResult:
    result = ValidationResult()
    if not teams:
        result.fail("No teams returned")
        return result
    seen_ids = set()
    for t in teams:
        if t.id in seen_ids:
            result.fail(f"Duplicate team id: {t.id}")
        seen_ids.add(t.id)
        if not t.name:
            result.fail(f"Team {t.id} has no name")
        if not t.tla:
            result.warn(f"Team {t.name} missing TLA")
    return result


def validate_matches(matches: list[Match]) -> ValidationResult:
    result = ValidationResult()
    if not matches:
        result.warn("No matches returned")
        return result
    seen_ids = set()
    for m in matches:
        if m.id in seen_ids:
            result.fail(f"Duplicate match id: {m.id}")
        seen_ids.add(m.id)
        if not m.utc_date:
            result.warn(f"Match {m.id} has no date")
        if m.home_team_id == m.away_team_id:
            result.fail(f"Match {m.id}: home and away team are the same")
        if m.status == "FINISHED" and (m.home_score is None or m.away_score is None):
            result.warn(f"Match {m.id} is FINISHED but scores are null")
    return result


def validate_standings(rows: list[StandingRow]) -> ValidationResult:
    result = ValidationResult()
    if not rows:
        result.warn("No standings rows")
        return result
    for r in rows:
        if r.played < 0:
            result.fail(f"Team {r.team_name} has negative games played")
        if r.points < 0:
            result.fail(f"Team {r.team_name} has negative points")
        if r.won + r.draw + r.lost != r.played:
            result.warn(f"Team {r.team_name}: W+D+L does not equal played")
    return result


def validate_scorers(scorers: list[TopScorer]) -> ValidationResult:
    result = ValidationResult()
    for s in scorers:
        if s.goals < 0:
            result.fail(f"Scorer {s.player_name} has negative goals")
        if not s.player_name:
            result.fail("Scorer with no name found")
    return result


def run_all_validations(
    teams: list[Team],
    matches: list[Match],
    standings: list[StandingRow],
    scorers: list[TopScorer],
) -> bool:
    results = {
        "teams":     validate_teams(teams),
        "matches":   validate_matches(matches),
        "standings": validate_standings(standings),
        "scorers":   validate_scorers(scorers),
    }
    all_passed = True
    for name, result in results.items():
        if result.passed:
            logger.info("[PASS] %s: %s", name, result.summary())
        else:
            logger.error("[FAIL] %s: %s", name, result.summary())
            all_passed = False
        for w in result.warnings:
            logger.warning("[WARN] %s: %s", name, w)
    return all_passed
