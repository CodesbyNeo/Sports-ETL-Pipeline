from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Team:
    id: int
    name: str
    short_name: Optional[str]
    tla: Optional[str]
    country: Optional[str]
    crest_url: Optional[str]
    sport: str
    tournament_id: int
    raw_provider_id: str


@dataclass
class Player:
    id: int
    name: str
    position: Optional[str]
    nationality: Optional[str]
    date_of_birth: Optional[str]
    team_id: int
    shirt_number: Optional[int]
    sport: str
    raw_provider_id: str


@dataclass
class Match:
    id: int
    tournament_id: int
    home_team_id: int
    away_team_id: int
    home_team_name: str
    away_team_name: str
    utc_date: datetime
    status: str
    matchday: Optional[int]
    stage: Optional[str]
    group: Optional[str]
    venue: Optional[str]
    home_score: Optional[int]
    away_score: Optional[int]
    home_score_ht: Optional[int]
    away_score_ht: Optional[int]
    winner: Optional[str]
    sport: str
    raw_provider_id: str
    last_updated: datetime = field(default_factory=datetime.utcnow)


@dataclass
class StandingRow:
    tournament_id: int
    stage: str
    group: Optional[str]
    position: int
    team_id: int
    team_name: str
    played: int
    won: int
    draw: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    sport: str
    last_updated: datetime = field(default_factory=datetime.utcnow)


@dataclass
class MatchEvent:
    id: str
    match_id: int
    minute: Optional[int]
    extra_time_minute: Optional[int]
    event_type: str
    team_id: Optional[int]
    player_id: Optional[int]
    player_name: Optional[str]
    assist_player_id: Optional[int]
    assist_player_name: Optional[str]
    detail: Optional[str]
    sport: str


@dataclass
class TopScorer:
    tournament_id: int
    player_id: Optional[int]
    player_name: str
    team_id: Optional[int]
    team_name: Optional[str]
    goals: int
    assists: Optional[int]
    played_matches: Optional[int]
    sport: str
    last_updated: datetime = field(default_factory=datetime.utcnow)
