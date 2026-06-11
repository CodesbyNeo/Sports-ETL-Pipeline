from __future__ import annotations

import json
import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime, date
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


def _build_session(retry_attempts: int, backoff: float) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=retry_attempts,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class BaseAPIClient(ABC):
    @abstractmethod
    def get_competition(self) -> dict: ...
    @abstractmethod
    def get_standings(self) -> dict: ...
    @abstractmethod
    def get_matches(self, date_from: date | None = None, date_to: date | None = None) -> dict: ...
    @abstractmethod
    def get_teams(self) -> dict: ...
    @abstractmethod
    def get_scorers(self) -> dict: ...
    @abstractmethod
    def get_match_detail(self, match_id: int) -> dict: ...


class FootballDataClient(BaseAPIClient):
    def __init__(self, config: dict):
        self.base_url = config["api"]["base_url"]
        self.league_id = config["tournament"]["league_id"]
        self.api_key = os.environ["FOOTBALL_DATA_API_KEY"]
        self.rate_limit = config["api"]["rate_limit_per_minute"]
        self.raw_dir = Path(config["pipeline"]["raw_data_dir"])
        self.raw_dir.mkdir(exist_ok=True)
        self._last_request_times: list[float] = []
        self.session = _build_session(
            config["api"]["retry_attempts"],
            config["api"]["retry_backoff_seconds"],
        )

    def _throttle(self):
        now = time.monotonic()
        window = 60.0
        self._last_request_times = [t for t in self._last_request_times if now - t < window]
        if len(self._last_request_times) >= self.rate_limit:
            sleep_for = window - (now - self._last_request_times[0]) + 0.1
            logger.info("Rate limit reached, sleeping %.1fs", sleep_for)
            time.sleep(sleep_for)
        self._last_request_times.append(time.monotonic())

    def _get(self, path: str, params: dict | None = None, cache_key: str | None = None) -> dict:
        if cache_key:
            cache_file = self.raw_dir / f"{cache_key}.json"
            if cache_file.exists():
                logger.debug("Cache hit: %s", cache_file)
                return json.loads(cache_file.read_text())

        self._throttle()
        url = f"{self.base_url}{path}"
        headers = {"X-Auth-Token": self.api_key}
        logger.info("GET %s %s", url, params or "")

        response = self.session.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        if cache_key:
            cache_file.write_text(json.dumps(data, indent=2))

        return data

    def get_competition(self) -> dict:
        return self._get(
            f"/competitions/{self.league_id}",
            cache_key=f"competition_{self.league_id}",
        )

    def get_standings(self) -> dict:
        return self._get(
            f"/competitions/{self.league_id}/standings",
            cache_key=f"standings_{self.league_id}_{datetime.utcnow().strftime('%Y%m%d')}",
        )

    def get_matches(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        params = {}
        if date_from:
            params["dateFrom"] = date_from.isoformat()
        if date_to:
            params["dateTo"] = date_to.isoformat()
        return self._get(f"/competitions/{self.league_id}/matches", params=params)

    def get_teams(self) -> dict:
        return self._get(
            f"/competitions/{self.league_id}/teams",
            cache_key=f"teams_{self.league_id}_{datetime.utcnow().strftime('%Y%m%d')}",
        )

    def get_scorers(self) -> dict:
        return self._get(f"/competitions/{self.league_id}/scorers")

    def get_match_detail(self, match_id: int) -> dict:
        return self._get(f"/matches/{match_id}")


def get_client(config: dict) -> BaseAPIClient:
    provider = config["api"]["provider"]
    clients = {
        "football-data": FootballDataClient,
    }
    if provider not in clients:
        raise ValueError(f"Unknown provider '{provider}'. Add it to api_client.py.")
    return clients[provider](config)
