from __future__ import annotations

import hashlib
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from etl.models import Match, MatchEvent, Player, StandingRow, Team, TopScorer

logger = logging.getLogger(__name__)


def _safe_int(value: Any, default: int | None = None) -> int | None:
    try:
        return int(value) if value is not None else default
    except (ValueError, TypeError):
        return default


def _parse_utc(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    try:
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except ValueError:
        logger.warning("Could not parse date: %s", date_str)
        return None
    

def _goals(full: Any, pens: Any) -> int | None:
    """Goals scored in play. football-data.org's fullTime includes shoot-out penalties."""
    full = _safe_int(full)
    if full is None:
        return None
    return full - (_safe_int(pens, 0) or 0)


class BaseTransformer(ABC):
    def __init__(self, config: dict):
        self.config = config
        self.sport = config["tournament"]["sport"]
        self.tournament_id = config["tournament"]["league_id"]

    @abstractmethod
    def transform_teams(self, raw: dict) -> list[Team]: ...
    @abstractmethod
    def transform_matches(self, raw: dict) -> list[Match]: ...
    @abstractmethod
    def transform_standings(self, raw: dict) -> list[StandingRow]: ...
    @abstractmethod
    def transform_scorers(self, raw: dict) -> list[TopScorer]: ...
    @abstractmethod
    def transform_match_events(self, raw: dict, match_id: int) -> list[MatchEvent]: ...


class FootballDataTransformer(BaseTransformer):

    def transform_teams(self, raw: dict) -> list[Team]:
        teams = []
        for t in raw.get("teams", []):
            teams.append(Team(
                id=t["id"],
                name=t["name"],
                short_name=t.get("shortName"),
                tla=t.get("tla"),
                country=t.get("area", {}).get("name"),
                crest_url=t.get("crest"),
                sport=self.sport,
                tournament_id=self.tournament_id,
                raw_provider_id=str(t["id"]),
            ))
        logger.info("Transformed %d teams", len(teams))
        return teams

    def transform_matches(self, raw: dict) -> list[Match]:
        matches = []
        for m in raw.get("matches", []):
            score = m.get("score", {})
            ft = score.get("fullTime", {})
            pens = score.get("penalties") or {}
            ht = score.get("halfTime", {})
            matches.append(Match(
                id=m["id"],
                tournament_id=self.tournament_id,
                home_team_id=m["homeTeam"]["id"],
                away_team_id=m["awayTeam"]["id"],
                home_team_name=m["homeTeam"].get("name", ""),
                away_team_name=m["awayTeam"].get("name", ""),
                utc_date=_parse_utc(m.get("utcDate")),
                status=m.get("status", "UNKNOWN"),
                matchday=_safe_int(m.get("matchday")),
                stage=m.get("stage"),
                group=m.get("group"),
                venue=m.get("venue"),
                home_score=_goals(ft.get("home"), pens.get("home")),
                away_score=_goals(ft.get("away"), pens.get("away")),
                home_score_ht=_safe_int(ht.get("home")),
                away_score_ht=_safe_int(ht.get("away")),
                winner=score.get("winner"),
                sport=self.sport,
                raw_provider_id=str(m["id"]),
            ))
        logger.info("Transformed %d matches", len(matches))
        return matches

    def transform_standings(self, raw: dict) -> list[StandingRow]:
        rows = []
        for table in raw.get("standings", []):
            stage = table.get("stage", "")
            group = table.get("group")
            for entry in table.get("table", []):
                team = entry.get("team", {})
                rows.append(StandingRow(
                    tournament_id=self.tournament_id,
                    stage=stage,
                    group=group,
                    position=entry["position"],
                    team_id=team["id"],
                    team_name=team.get("name", ""),
                    played=entry.get("playedGames", 0),
                    won=entry.get("won", 0),
                    draw=entry.get("draw", 0),
                    lost=entry.get("lost", 0),
                    goals_for=entry.get("goalsFor", 0),
                    goals_against=entry.get("goalsAgainst", 0),
                    goal_difference=entry.get("goalDifference", 0),
                    points=entry.get("points", 0),
                    sport=self.sport,
                ))
        logger.info("Transformed %d standing rows", len(rows))
        return rows

    def transform_scorers(self, raw: dict) -> list[TopScorer]:
        scorers = []
        for s in raw.get("scorers", []):
            player = s.get("player", {})
            team = s.get("team", {})
            scorers.append(TopScorer(
                tournament_id=self.tournament_id,
                player_id=_safe_int(player.get("id")),
                player_name=player.get("name", "Unknown"),
                team_id=_safe_int(team.get("id")),
                team_name=team.get("name"),
                goals=s.get("goals", 0),
                assists=_safe_int(s.get("assists")),
                played_matches=_safe_int(s.get("playedMatches")),
                sport=self.sport,
            ))
        logger.info("Transformed %d scorers", len(scorers))
        return scorers

    def transform_match_events(self, raw: dict, match_id: int) -> list[MatchEvent]:
        events = []
        match = raw.get("match", raw)
        for g in match.get("goals", []):
            scorer = g.get("scorer", {}) or {}
            assist = g.get("assist", {}) or {}
            team = g.get("team", {}) or {}
            uid = hashlib.md5(
                f"{match_id}-{g.get('minute')}-GOAL-{scorer.get('id')}".encode()
            ).hexdigest()[:12]
            events.append(MatchEvent(
                id=uid,
                match_id=match_id,
                minute=_safe_int(g.get("minute")),
                extra_time_minute=_safe_int(g.get("injuryTime")),
                event_type="GOAL",
                team_id=_safe_int(team.get("id")),
                player_id=_safe_int(scorer.get("id")),
                player_name=scorer.get("name"),
                assist_player_id=_safe_int(assist.get("id")),
                assist_player_name=assist.get("name"),
                detail=g.get("type"),
                sport=self.sport,
            ))

        for b in match.get("bookings", []):
            player = b.get("player", {}) or {}
            team = b.get("team", {}) or {}
            uid = hashlib.md5(
                f"{match_id}-{b.get('minute')}-{b.get('card')}-{player.get('id')}".encode()
            ).hexdigest()[:12]
            events.append(MatchEvent(
                id=uid,
                match_id=match_id,
                minute=_safe_int(b.get("minute")),
                extra_time_minute=None,
                event_type=b.get("card", "CARD"),
                team_id=_safe_int(team.get("id")),
                player_id=_safe_int(player.get("id")),
                player_name=player.get("name"),
                assist_player_id=None,
                assist_player_name=None,
                detail=b.get("card"),
                sport=self.sport,
            ))

        logger.info("Transformed %d events for match %s", len(events), match_id)
        return events


def get_transformer(config: dict) -> BaseTransformer:
    provider = config["api"]["provider"]
    transformers = {
        "football-data": FootballDataTransformer,
    }
    if provider not in transformers:
        raise ValueError(f"No transformer for provider '{provider}'.")
    return transformers[provider](config)
