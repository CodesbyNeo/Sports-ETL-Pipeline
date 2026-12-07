from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta

import yaml

from dotenv import load_dotenv
from etl.api_client import get_client
from etl.loader import upsert_match_events, upsert_matches, upsert_scorers, upsert_standings, upsert_teams
from etl.transformer import get_transformer
from etl.validator import run_all_validations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("pipeline")


def load_config(path: str = "config/tournament_config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def is_match_day(config: dict) -> bool:
    today = date.today()
    start = date.fromisoformat(config["tournament"]["start_date"])
    end = date.fromisoformat(config["tournament"]["end_date"])
    return start <= today <= end


def get_todays_match_ids(matches_raw: dict, config: dict) -> list[int]:
    live_statuses = set(config["pipeline"]["live_match_statuses"])
    finished_statuses = set(config["pipeline"]["finished_statuses"])
    today_str = date.today().isoformat()
    return [
        m["id"]
        for m in matches_raw.get("matches", [])
        if m.get("utcDate", "").startswith(today_str)
        and m.get("status") in live_statuses | finished_statuses
    ]


def run_bootstrap(client, transformer, config):
    logger.info("Mode: bootstrap")
    teams = transformer.transform_teams(client.get_teams())
    upsert_teams(teams)
    matches = transformer.transform_matches(client.get_matches())
    upsert_matches(matches)
    logger.info("Bootstrap complete - %d teams, %d fixtures", len(teams), len(matches))


def run_daily(client, transformer):
    logger.info("Mode: daily")
    raw_matches = client.get_matches(
        date_from=date.today(),
        date_to=date.today() + timedelta(days=7),
    )
    matches = transformer.transform_matches(raw_matches)
    upsert_matches(matches)

    standings = transformer.transform_standings(client.get_standings())
    upsert_standings(standings)

    scorers = transformer.transform_scorers(client.get_scorers())
    upsert_scorers(scorers)

    logger.info("Daily complete - %d matches, %d standings, %d scorers",
                len(matches), len(standings), len(scorers))


def run_live(client, transformer, config):
    logger.info("Mode: live")
    raw_matches = client.get_matches(date_from=date.today(), date_to=date.today())
    matches = transformer.transform_matches(raw_matches)
    upsert_matches(matches)

    match_ids = get_todays_match_ids(raw_matches, config)
    if not match_ids:
        logger.info("No active matches today")
        return

    all_events = []
    for mid in match_ids:
        events = transformer.transform_match_events(client.get_match_detail(mid), mid)
        all_events.extend(events)

    if all_events:
        upsert_match_events(all_events)
    logger.info("Live complete - %d match(es), %d event(s)", len(match_ids), len(all_events))


def run_full(client, transformer, config):
    logger.info("Mode: full")
    teams = transformer.transform_teams(client.get_teams())
    upsert_teams(teams)

    raw_matches = client.get_matches()
    matches = transformer.transform_matches(raw_matches)
    standings = transformer.transform_standings(client.get_standings())
    scorers = transformer.transform_scorers(client.get_scorers())

    if not run_all_validations(teams, matches, standings, scorers):
        logger.error("Validation failed - aborting")
        sys.exit(1)

    upsert_matches(matches)
    upsert_standings(standings)
    upsert_scorers(scorers)

    for mid in get_todays_match_ids(raw_matches, config):
        events = transformer.transform_match_events(client.get_match_detail(mid), mid)
        if events:
            upsert_match_events(events)

    logger.info("Full run complete")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Sports ETL Pipeline")
    parser.add_argument("--mode", choices=["full", "live", "daily", "bootstrap"], default="full")
    parser.add_argument("--config", default="config/tournament_config.yaml")
    args = parser.parse_args()

    config = load_config(args.config)
    logger.info("Tournament: %s | Mode: %s", config["tournament"]["name"], args.mode)

    if not is_match_day(config) and args.mode not in ("bootstrap", "full"):
        logger.warning("Today is outside the tournament window")

    client = get_client(config)
    transformer = get_transformer(config)

    modes = {
        "bootstrap": lambda: run_bootstrap(client, transformer, config),
        "daily":     lambda: run_daily(client, transformer),
        "live":      lambda: run_live(client, transformer, config),
        "full":      lambda: run_full(client, transformer, config),
    }
    modes[args.mode]()
    logger.info("Pipeline finished at %s", datetime.utcnow().isoformat())


if __name__ == "__main__":
    main()
