# Sport-Agnostic ETL Pipeline
[![Pipeline](https://github.com/CodesbyNeo/Sports-ETL-Pipeline/actions/workflows/pipeline.yml/badge.svg)](https://github.com/CodesbyNeo/Sports-ETL-Pipeline/actions/workflows/pipeline.yml)
A production-ready ETL pipeline for live sports tournament data. Built for the **FIFA World Cup 2026** — Change one config file to run it for any competition on football-data.org, or add a provider class to support other sports.

**Stack:** Python · football-data.org (free) · Supabase (free PostgreSQL) · GitHub Actions (free automation) · Power BI Desktop (free)

---

## Project Structure

```
sports-etl-pipeline/
├── config/
│   └── tournament_config.yaml   ← choose the competition here
├── etl/
│   ├── api_client.py            ← EXTRACT: fetch from API with rate limiting
│   ├── transformer.py           ← TRANSFORM: map raw JSON → data models
│   ├── validator.py             ← VALIDATE: data quality checks
│   ├── models.py                ← sport-agnostic dataclasses
│   └── loader.py                ← LOAD: upsert to Supabase
├── sql/
│   └── create_tables.sql        ← run once in Supabase SQL editor
├── .github/
│   └── workflows/
│       └── pipeline.yml         ← GitHub Actions cron automation
├── run.py                       ← pipeline entrypoint
├── requirements.txt
└── .env.example
```

---

## Quick Start (first time setup)

### 1. Get your free API key

Sign up at [football-data.org](https://www.football-data.org/client/register) — free, instant, no card required. Free tier gives 10 requests/minute which is enough for this pipeline.

### 2. Create your Supabase project

1. Go to [supabase.com](https://supabase.com) → New project (free tier)
2. Once created, go to **SQL Editor** and run the full contents of `sql/create_tables.sql`
3. Go to **Project Settings → Database** and copy your connection details
4. Use the **connection pooler** details (port 6543). Direct connections on port 5432 can be blocked on some networks. The pooler username usually looks like `postgres.yourprojectref`.

### 3. Set up local environment

```bash
git clone https://github.com/CodesbyNeo/Sports-ETL-Pipeline
cd Sports-ETL-Pipeline

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Edit .env and fill in your API key + Supabase credentials
```

### 4. Bootstrap — load teams and all fixtures

Run this once before the tournament starts:

```bash
python run.py --mode bootstrap
```

### 5. Run manually

```bash
python run.py --mode full       # full run (all endpoints)
python run.py --mode daily      # standings + scorers + upcoming fixtures
python run.py --mode live       # today's match scores and events
```

---

## GitHub Actions Automation (free)

The pipeline runs automatically via GitHub Actions throughout the tournament.

### Set up secrets in your repo

Go to: **GitHub repo → Settings → Secrets and variables → Actions → New repository secret**

Add these secrets:

| Secret name | Where to find it |
|---|---|
| `FOOTBALL_DATA_API_KEY` | football-data.org dashboard |
| `SUPABASE_DB_HOST` | Supabase → Project Settings → Database → Host |
| `SUPABASE_DB_USER` | Supabase → Project Settings → Database → connection string (pooler user) |
| `SUPABASE_DB_PASSWORD` | Supabase → Project Settings → Database → Password |

### Schedule

| Time | Mode | What it does |
|---|---|---|
| 06:00 UTC daily | `daily` | Standings, scorers, upcoming fixtures |
| Manual run (Actions tab, Run workflow) | `full`, `live`, `daily` or `bootstrap` | Any mode on demand |

The tournament has finished, so the schedule is daily. For a live tournament, add a 30-minute cron for `live` mode.

---

## Power BI Connection

The dashboard reads the Supabase tables through the transaction pooler (port 6543). Power BI's built-in PostgreSQL connector rejects Supabase's SSL certificate, so connect with the ODBC driver instead:

1. Install the PostgreSQL ODBC driver (psqlODBC, 64-bit) from postgresql.org
2. In Power BI Desktop choose Get data > ODBC, set the DSN to (None), and use this connection string:
   `Driver={PostgreSQL Unicode(x64)};Server=<your pooler host>;Port=6543;Database=postgres;SSLMode=require`
3. On the Database tab, sign in with your pooler user (`postgres.<project-ref>`) and database password
4. Use Import mode and load `teams`, `matches`, `standings`, `top_scorers` and the `group_standings` view

Dashboard status: in progress. Screenshots will be added here.

---

## Swapping Sports / Tournaments

Only `config/tournament_config.yaml` needs to change. 

The YAML has commented-out examples for other sports. Key fields to change:

```yaml
tournament:
  name: "Rugby Championship 2026"
  sport: "rugby"
  league_id: 1234           # provider's competition ID
  start_date: "2026-06-20"
  end_date: "2026-09-30"

api:
  provider: "thesportsdb"   # add TheSportsDbClient to api_client.py
  base_url: "https://www.thesportsdb.com/api/v1/json/3"
```

To add a new provider, create a class inheriting `BaseAPIClient` in `api_client.py` and a class inheriting `BaseTransformer` in `transformer.py`, then register both in their factory functions.

---

## Data Model

All tables include a `sport` column so multiple tournaments coexist in one database.

```
teams → matches (home_team_id, away_team_id)
teams → standings (team_id)
teams → match_events (team_id)
matches → match_events (match_id)
players → match_events (player_id, assist_player_id)
```

---

## License

MIT — free to use, fork, and adapt for any sport or tournament.
