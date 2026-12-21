"""Read-only REST interface over CivicReplay's local city databases."""
from contextlib import contextmanager, closing
import json
import logging
from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from changes import compare_runs
from replay import summarize as replay_summary, request_page as replay_request_page
from typing import Literal
from civicreplay import assert_source, canonicalize
from source_report import build_report
from sources import SOURCES

LOG = logging.getLogger(__name__)
PREFIX = "/api/v1"
COVERAGE = "Observed records only, not all city requests."


class RequestRecord(BaseModel):
    service_request_number: str
    department: str | None = None
    service_request_type: str | None = None
    status: str | None = None
    created_date: str | None = None
    update_date: str | None = None
    closed_date: str | None = None
    overall_service_request_due: str | None = None


class Observation(BaseModel):
    version_id: int
    run_id: int
    observed_at: str
    change_type: str
    record: RequestRecord


class RequestPage(BaseModel):
    source: str
    as_of_run: int | None
    coverage: str
    items: list[Observation]
    next_cursor: str | None


class HistoryPage(BaseModel):
    source: str
    request_id: str
    as_of_run: int
    items: list[Observation]
    next_cursor: int | None


def get_source(city):
    if city not in SOURCES:
        raise HTTPException(404, "Unknown city. See /api/v1/cities.")
    return SOURCES[city]


@contextmanager
def read_city(source, data_dir):
    path = source.path(data_dir)
    if not path.is_file():
        raise HTTPException(404, "No local observations yet. Run incremental.py for this city.")
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True,
                                     timeout=5)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            assert_source(db, source.url)
            yield db
    except (sqlite3.Error, OSError) as exc:
        LOG.warning("Database unavailable for %s: %s", source.key, exc)
        raise HTTPException(503, "City database unavailable.") from exc
    except ValueError as exc:
        LOG.warning("Invalid stored data for %s: %s", source.key, exc)
        raise HTTPException(503, "City database failed validation.") from exc


def resolve_run(db, requested):
    if requested is None:
        return db.execute("SELECT MAX(run_id) FROM runs").fetchone()[0]
    if not db.execute("SELECT 1 FROM runs WHERE run_id=?", (requested,)).fetchone():
        raise HTTPException(404, "Capture run not found in this city.")
    return requested


def observation(row):
    version, run, time, kind, payload = row
    return {
        "version_id": version, "run_id": run, "observed_at": time,
        "change_type": kind, "record": canonicalize(json.loads(payload)),
    }


def create_app(data_dir=None):
    directory = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parent / "data"
    app = FastAPI(
        title="CivicReplay API",
        version="0.9.0",
        description=(
            "An independent, read-only API for observed Dallas and Chicago 311 data. "
            "The local collector writes historical observations; this API does not contact "
            "city services or modify records. Native statuses and source timestamps are "
            "not necessarily comparable between cities."
        ),
    )

    @app.get("/", include_in_schema=False)
    def root():
        return {"service": "CivicReplay", "documentation": "/docs", "api": PREFIX}

    @app.get(PREFIX + "/health", tags=["Service"])
    def health():
        """Check API liveness (not upstream availability or data freshness)."""
        return {"status": "ok", "service": "civicreplay", "mode": "read_only"}

    @app.get(PREFIX + "/cities", tags=["Cities"])
    def cities():
        """List sources, capture counts, native statuses and checkpoints."""
        result = build_report(directory)
        for city in result["cities"]:
            if city["state"] == "error":
                city["error"] = "City database unavailable."
        return result

    @app.get(PREFIX + "/cities/{city}/runs", tags=["Observations"])
    def runs(city: str, limit: int = Query(20, ge=1, le=100),
             before: int | None = Query(None, ge=1)):
        """Page through recorded capture runs, newest first."""
        source = get_source(city)
        with read_city(source, directory) as db:
            rows = db.execute("""
                SELECT run_id, captured_at, fetched, accepted, rejected
                FROM runs WHERE (? IS NULL OR run_id < ?)
                ORDER BY run_id DESC LIMIT ?
            """, (before, before, limit + 1)).fetchall()
        more = len(rows) > limit
        items = [
            dict(zip(("run_id", "observed_at", "fetched", "accepted", "rejected"), row))
            for row in rows[:limit]
        ]
        return {"source": city, "items": items,
                "next_cursor": items[-1]["run_id"] if more else None}

    @app.get(PREFIX + "/cities/{city}/requests", response_model=RequestPage,
             tags=["Requests"])
    def requests(city: str, limit: int = Query(25, ge=1, le=100),
                 after: str | None = Query(None, min_length=1, max_length=256),
                 as_of_run: int | None = Query(None, ge=1),
                 status: str | None = Query(None, min_length=1, max_length=128),
                 q: str | None = Query(None, min_length=1, max_length=128)):
        """List most recent observed states at a capture run; filters are literal.

        Use the returned as_of_run and next_cursor (as after) on subsequent
        pages so later collections do not shift the selected snapshot.
        """
        source = get_source(city)
        with read_city(source, directory) as db:
            boundary = resolve_run(db, as_of_run)
            rows = db.execute("""
                WITH latest AS (
                    SELECT request_id, MAX(version_id) AS id
                    FROM versions
                    WHERE run_id <= ? AND (? IS NULL OR request_id > ?)
                    GROUP BY request_id
                )
                SELECT v.version_id, v.run_id, r.captured_at, v.change_type, v.payload
                FROM latest l
                JOIN versions v ON v.version_id=l.id
                JOIN runs r ON r.run_id=v.run_id
                WHERE (? IS NULL OR json_extract(v.payload, '$.status') = ?)
                  AND (? IS NULL
                    OR instr(lower(v.request_id), lower(?)) > 0
                    OR instr(lower(coalesce(json_extract(v.payload, '$.service_request_type'), '')), lower(?)) > 0
                    OR instr(lower(coalesce(json_extract(v.payload, '$.department'), '')), lower(?)) > 0)
                ORDER BY v.request_id LIMIT ?
            """, (boundary, after, after, status, status, q, q, q, q, limit + 1)).fetchall()
            items = [observation(row) for row in rows[:limit]]
        return {
            "source": city, "as_of_run": boundary, "coverage": COVERAGE, "items": items,
            "next_cursor": items[-1]["record"]["service_request_number"]
            if len(rows) > limit else None
        }

    @app.get(PREFIX + "/cities/{city}/requests/{request_id}/history",
             response_model=HistoryPage, tags=["Requests"])
    def request_history(city: str, request_id: str,
                        limit: int = Query(50, ge=1, le=100),
                        after_version: int = Query(0, ge=0),
                        as_of_run: int | None = Query(None, ge=1)):
        """Retrieve observed versions (oldest first), without inferring deletions."""
        source = get_source(city)
        with read_city(source, directory) as db:
            boundary = resolve_run(db, as_of_run)
            if not db.execute(
                "SELECT 1 FROM versions WHERE request_id=? AND run_id<=? LIMIT 1",
                (request_id, boundary)
            ).fetchone():
                raise HTTPException(404, "Request has not been observed at this capture run.")
            rows = db.execute("""
                SELECT v.version_id, v.run_id, r.captured_at, v.change_type, v.payload
                FROM versions v JOIN runs r ON r.run_id=v.run_id
                WHERE v.request_id=? AND v.run_id<=? AND v.version_id>?
                ORDER BY v.version_id LIMIT ?
            """, (request_id, boundary, after_version, limit + 1)).fetchall()
            items = [observation(row) for row in rows[:limit]]
        return {"source": city, "request_id": request_id, "as_of_run": boundary,
                "items": items,
                "next_cursor": items[-1]["version_id"] if len(rows) > limit else None}

    @app.get(PREFIX + "/cities/{city}/changes", tags=["Observations"])
    def changes(city: str, from_run: int | None = Query(None, ge=1),
                to_run: int | None = Query(None, ge=1),
                examples: int = Query(5, ge=0, le=20)):
        """Compare two observed states. Defaults to the two latest capture runs."""
        source = get_source(city)
        if (from_run is None) != (to_run is None):
            raise HTTPException(422, "Supply both from_run and to_run, or neither.")
        with read_city(source, directory) as db:
            if from_run is None:
                latest = db.execute("SELECT run_id FROM runs ORDER BY run_id DESC LIMIT 2").fetchall()
                if len(latest) < 2:
                    raise HTTPException(409, "At least two capture runs are required.")
                from_run, to_run = latest[1][0], latest[0][0]
            if from_run >= to_run:
                raise HTTPException(422, "from_run must precede to_run.")
            resolve_run(db, from_run)
            resolve_run(db, to_run)
            result = compare_runs(db, from_run, to_run, example_limit=examples)
        return {"source": city, "coverage": COVERAGE, **result}

    @app.get(PREFIX + "/cities/{city}/replay", tags=["Replay Studio"])
    def replay(city: str, from_run: int = Query(..., ge=1),
               to_run: int = Query(..., ge=1)):
        """Return exact endpoint status paths and change categories for a capture pair."""
        source = get_source(city)
        if from_run > to_run:
            raise HTTPException(422, "from_run must not follow to_run.")
        with read_city(source, directory) as db:
            resolve_run(db, from_run)
            resolve_run(db, to_run)
            result = replay_summary(db, from_run, to_run)
        return {"source": city, "coverage": COVERAGE, **result}

    @app.get(PREFIX + "/cities/{city}/replay/requests", tags=["Replay Studio"])
    def replay_requests(
        city: str, from_run: int = Query(..., ge=1),
        to_run: int = Query(..., ge=1),
        kind: Literal["all", "first_observed", "status_changed", "other_changed", "unchanged"] = "all",
        flow: str | None = Query(None, min_length=24, max_length=24, pattern="^[0-9a-f]+$"),
        after: str | None = Query(None, min_length=1, max_length=256),
        limit: int = Query(12, ge=1, le=24),
    ):
        """Page request evidence for a selected status path or change category."""
        source = get_source(city)
        if from_run > to_run:
            raise HTTPException(422, "from_run must not follow to_run.")
        with read_city(source, directory) as db:
            resolve_run(db, from_run)
            resolve_run(db, to_run)
            page = replay_request_page(db, from_run, to_run, kind=kind, flow=flow,
                                       after_id=after, limit=limit)
        return {"source": city, "from_run": from_run, "to_run": to_run, **page}

    return app


app = create_app()
