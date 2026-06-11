from __future__ import annotations

import logging
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras

from etl.models import Match, MatchEvent, StandingRow, Team, TopScorer

logger = logging.getLogger(__name__)


def _get_conn_string() -> str:
    host = os.environ["SUPABASE_DB_HOST"]
    password = os.environ["SUPABASE_DB_PASSWORD"]
    dbname = os.environ.get("SUPABASE_DB_NAME", "postgres")
    port = os.environ.get("SUPABASE_DB_PORT", "5432")
    user = os.environ.get("SUPABASE_DB_USER", "postgres")
    return f"host={host} port={port} dbname={dbname} user={user} password={password} sslmode=require"


@contextmanager
def _get_cursor():
    conn = psycopg2.connect(_get_conn_string())
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _upsert(cur, table: str, rows: list[dict], conflict_cols: list[str]):
    if not rows:
        return
    columns = list(rows[0].keys())
    col_str = ", ".join(columns)
    placeholder = ", ".join([f"%({c})s" for c in columns])
    update_str = ", ".join([f"{c} = EXCLUDED.{c}" for c in columns if c not in conflict_cols])
    conflict_str = ", ".join(conflict_cols)
    sql = (
        f"INSERT INTO {table} ({col_str}) VALUES ({placeholder}) "
        f"ON CONFLICT ({conflict_str}) DO UPDATE SET {update_str}"
    )
    psycopg2.extras.execute_batch(cur, sql, rows, page_size=100)
    logger.info("Upserted %d rows into %s", len(rows), table)


def upsert_teams(teams: list[Team]):
    rows = [{
        "id": t.id,
        "name": t.name,
        "short_name": t.short_name,
        "tla": t.tla,
        "country": t.country,
        "crest_url": t.crest_url,
        "sport": t.sport,
        "tournament_id": t.tournament_id,
        "raw_provider_id": t.raw_provider_id,
    } for t in teams]
    with _get_cursor() as cur:
        _upsert(cur, "teams", rows, ["id"])


def upsert_matches(matches: list[Match]):
    rows = [{
        "id": m.id,
        "tournament_id": m.tournament_id,
        "home_team_id": m.home_team_id,
        "away_team_id": m.away_team_id,
        "home_team_name": m.home_team_name,
        "away_team_name": m.away_team_name,
        "utc_date": m.utc_date,
        "status": m.status,
        "matchday": m.matchday,
        "stage": m.stage,
        "group_name": m.group,
        "venue": m.venue,
        "home_score": m.home_score,
        "away_score": m.away_score,
        "home_score_ht": m.home_score_ht,
        "away_score_ht": m.away_score_ht,
        "winner": m.winner,
        "sport": m.sport,
        "raw_provider_id": m.raw_provider_id,
        "last_updated": m.last_updated,
    } for m in matches]
    with _get_cursor() as cur:
        _upsert(cur, "matches", rows, ["id"])


def upsert_standings(rows_in: list[StandingRow]):
    rows = [{
        "tournament_id": r.tournament_id,
        "stage": r.stage,
        "group_name": r.group,
        "position": r.position,
        "team_id": r.team_id,
        "team_name": r.team_name,
        "played": r.played,
        "won": r.won,
        "draw": r.draw,
        "lost": r.lost,
        "goals_for": r.goals_for,
        "goals_against": r.goals_against,
        "goal_difference": r.goal_difference,
        "points": r.points,
        "sport": r.sport,
        "last_updated": r.last_updated,
    } for r in rows_in]
    with _get_cursor() as cur:
        _upsert(cur, "standings", rows, ["tournament_id", "stage", "group_name", "team_id"])


def upsert_match_events(events: list[MatchEvent]):
    rows = [{
        "id": e.id,
        "match_id": e.match_id,
        "minute": e.minute,
        "extra_time_minute": e.extra_time_minute,
        "event_type": e.event_type,
        "team_id": e.team_id,
        "player_id": e.player_id,
        "player_name": e.player_name,
        "assist_player_id": e.assist_player_id,
        "assist_player_name": e.assist_player_name,
        "detail": e.detail,
        "sport": e.sport,
    } for e in events]
    with _get_cursor() as cur:
        _upsert(cur, "match_events", rows, ["id"])


def upsert_scorers(scorers: list[TopScorer]):
    rows = [{
        "tournament_id": s.tournament_id,
        "player_id": s.player_id,
        "player_name": s.player_name,
        "team_id": s.team_id,
        "team_name": s.team_name,
        "goals": s.goals,
        "assists": s.assists,
        "played_matches": s.played_matches,
        "sport": s.sport,
        "last_updated": s.last_updated,
    } for s in scorers]
    with _get_cursor() as cur:
        _upsert(cur, "top_scorers", rows, ["tournament_id", "player_id"])
