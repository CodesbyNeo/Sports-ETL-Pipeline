-- ============================================================
-- SPORT-AGNOSTIC ETL PIPELINE — DATABASE SCHEMA
-- Run this once in your Supabase SQL editor.
-- All tables include a "sport" column so multiple tournaments
-- can coexist in the same database.
-- ============================================================

-- ----------------------
-- TEAMS
-- ----------------------
CREATE TABLE IF NOT EXISTS teams (
    id                  INTEGER PRIMARY KEY,
    name                TEXT NOT NULL,
    short_name          TEXT,
    tla                 CHAR(3),
    country             TEXT,
    crest_url           TEXT,
    sport               TEXT NOT NULL DEFAULT 'football',
    tournament_id       INTEGER NOT NULL,
    raw_provider_id     TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_teams_tournament ON teams(tournament_id);
CREATE INDEX IF NOT EXISTS idx_teams_sport ON teams(sport);

-- ----------------------
-- PLAYERS
-- ----------------------
CREATE TABLE IF NOT EXISTS players (
    id                  INTEGER PRIMARY KEY,
    name                TEXT NOT NULL,
    position            TEXT,
    nationality         TEXT,
    date_of_birth       DATE,
    team_id             INTEGER REFERENCES teams(id) ON DELETE SET NULL,
    shirt_number        SMALLINT,
    sport               TEXT NOT NULL DEFAULT 'football',
    raw_provider_id     TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_players_team ON players(team_id);

-- ----------------------
-- MATCHES
-- ----------------------
CREATE TABLE IF NOT EXISTS matches (
    id                  INTEGER PRIMARY KEY,
    tournament_id       INTEGER NOT NULL,
    home_team_id        INTEGER REFERENCES teams(id) ON DELETE SET NULL,
    away_team_id        INTEGER REFERENCES teams(id) ON DELETE SET NULL,
    home_team_name      TEXT NOT NULL,
    away_team_name      TEXT NOT NULL,
    utc_date            TIMESTAMPTZ,
    status              TEXT NOT NULL DEFAULT 'SCHEDULED',
    matchday            SMALLINT,
    stage               TEXT,
    group_name          TEXT,
    venue               TEXT,
    home_score          SMALLINT,
    away_score          SMALLINT,
    home_score_ht       SMALLINT,
    away_score_ht       SMALLINT,
    winner              TEXT,      -- HOME_TEAM | AWAY_TEAM | DRAW
    sport               TEXT NOT NULL DEFAULT 'football',
    raw_provider_id     TEXT,
    last_updated        TIMESTAMPTZ DEFAULT NOW(),
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_matches_utc_date     ON matches(utc_date);
CREATE INDEX IF NOT EXISTS idx_matches_tournament   ON matches(tournament_id);
CREATE INDEX IF NOT EXISTS idx_matches_status       ON matches(status);
CREATE INDEX IF NOT EXISTS idx_matches_stage        ON matches(stage);

-- ----------------------
-- STANDINGS
-- ----------------------
CREATE TABLE IF NOT EXISTS standings (
    id                  SERIAL PRIMARY KEY,
    tournament_id       INTEGER NOT NULL,
    stage               TEXT NOT NULL,
    group_name          TEXT,
    position            SMALLINT NOT NULL,
    team_id             INTEGER REFERENCES teams(id) ON DELETE CASCADE,
    team_name           TEXT NOT NULL,
    played              SMALLINT DEFAULT 0,
    won                 SMALLINT DEFAULT 0,
    draw                SMALLINT DEFAULT 0,
    lost                SMALLINT DEFAULT 0,
    goals_for           SMALLINT DEFAULT 0,
    goals_against       SMALLINT DEFAULT 0,
    goal_difference     SMALLINT DEFAULT 0,
    points              SMALLINT DEFAULT 0,
    sport               TEXT NOT NULL DEFAULT 'football',
    last_updated        TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (tournament_id, stage, group_name, team_id)
);

CREATE INDEX IF NOT EXISTS idx_standings_tournament ON standings(tournament_id);
CREATE INDEX IF NOT EXISTS idx_standings_group      ON standings(group_name);

-- ----------------------
-- MATCH EVENTS (goals, cards, subs)
-- ----------------------
CREATE TABLE IF NOT EXISTS match_events (
    id                  TEXT PRIMARY KEY,   -- composite hash
    match_id            INTEGER REFERENCES matches(id) ON DELETE CASCADE,
    minute              SMALLINT,
    extra_time_minute   SMALLINT,
    event_type          TEXT NOT NULL,      -- GOAL | YELLOW_CARD | RED_CARD | SUBSTITUTION
    team_id             INTEGER REFERENCES teams(id) ON DELETE SET NULL,
    player_id           INTEGER REFERENCES players(id) ON DELETE SET NULL,
    player_name         TEXT,
    assist_player_id    INTEGER REFERENCES players(id) ON DELETE SET NULL,
    assist_player_name  TEXT,
    detail              TEXT,               -- e.g. "Normal Goal", "Own Goal", "Penalty"
    sport               TEXT NOT NULL DEFAULT 'football',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_match     ON match_events(match_id);
CREATE INDEX IF NOT EXISTS idx_events_type      ON match_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_player    ON match_events(player_id);

-- ----------------------
-- TOP SCORERS
-- ----------------------
CREATE TABLE IF NOT EXISTS top_scorers (
    id                  SERIAL PRIMARY KEY,
    tournament_id       INTEGER NOT NULL,
    player_id           INTEGER,
    player_name         TEXT NOT NULL,
    team_id             INTEGER REFERENCES teams(id) ON DELETE SET NULL,
    team_name           TEXT,
    goals               SMALLINT DEFAULT 0,
    assists             SMALLINT,
    played_matches      SMALLINT,
    sport               TEXT NOT NULL DEFAULT 'football',
    last_updated        TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (tournament_id, player_id)
);

CREATE INDEX IF NOT EXISTS idx_scorers_tournament ON top_scorers(tournament_id);
CREATE INDEX IF NOT EXISTS idx_scorers_goals      ON top_scorers(goals DESC);

-- ============================================================
-- USEFUL VIEWS FOR POWER BI
-- ============================================================

-- Today's fixtures with team names
CREATE OR REPLACE VIEW todays_matches AS
SELECT
    m.id,
    m.utc_date AT TIME ZONE 'UTC' AS kick_off_utc,
    m.home_team_name,
    m.away_team_name,
    m.home_score,
    m.away_score,
    m.status,
    m.stage,
    m.group_name,
    m.venue
FROM matches m
WHERE m.utc_date::date = CURRENT_DATE
ORDER BY m.utc_date;

-- Group standings with goal difference
CREATE OR REPLACE VIEW group_standings AS
SELECT
    s.group_name,
    s.position,
    s.team_name,
    s.played,
    s.won,
    s.draw,
    s.lost,
    s.goals_for,
    s.goals_against,
    s.goal_difference,
    s.points,
    s.last_updated
FROM standings s
WHERE s.stage = 'GROUP_STAGE'
ORDER BY s.group_name, s.position;

-- All goals with scorer and match context
CREATE OR REPLACE VIEW all_goals AS
SELECT
    e.minute,
    e.extra_time_minute,
    e.player_name AS scorer,
    e.assist_player_name AS assist,
    e.detail AS goal_type,
    t.name AS team,
    m.home_team_name,
    m.away_team_name,
    m.utc_date,
    m.stage,
    m.group_name
FROM match_events e
JOIN matches m ON e.match_id = m.id
LEFT JOIN teams t ON e.team_id = t.id
WHERE e.event_type = 'GOAL'
ORDER BY m.utc_date, e.minute;
