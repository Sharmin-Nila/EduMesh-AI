"""Local append-only human review log bound to verified result fingerprints."""

from datetime import datetime, timezone
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from edumesh.data import ROOT
from edumesh.optimizer import solve_portfolio, verify_solution


DEFAULT_DB = ROOT / "data" / "local_private" / "review_log.sqlite3"


def _connect(path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(target)
    connection.execute("""CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp_utc TEXT NOT NULL,
        reviewer TEXT NOT NULL,
        reason TEXT NOT NULL,
        snapshot_id TEXT NOT NULL,
        input_hash TEXT NOT NULL,
        selected_json TEXT NOT NULL,
        points INTEGER NOT NULL,
        spent_bdt INTEGER NOT NULL,
        previous_hash TEXT NOT NULL,
        entry_hash TEXT NOT NULL UNIQUE
    )""")
    return connection


def record_review(*, problem, result, snapshot_id, reviewer, reason,
                  force=(), exclude=(), db_path=DEFAULT_DB):
    if not result.get("verified") or result.get("status") != "OPTIMAL":
        raise ValueError("Only an optimal independently verified result can be reviewed")
    if verify_solution(problem, result, force=force, exclude=exclude):
        raise ValueError("The portfolio no longer passes independent verification")
    reproduced = solve_portfolio(problem, force=force, exclude=exclude)
    if (not reproduced.get("verified") or reproduced["status"] != "OPTIMAL"
            or reproduced["input_hash"] != result["input_hash"]
            or reproduced["points"] != result["points"]
            or reproduced["spent"] != result["spent"]
            or set(reproduced["selected"]) != set(result["selected"])):
        raise ValueError("The review input does not reproduce this optimal portfolio")
    if not snapshot_id or not reviewer.strip() or not reason.strip():
        raise ValueError("Snapshot ID, reviewer and reason are required")
    with closing(_connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT entry_hash FROM reviews ORDER BY id DESC LIMIT 1").fetchone()
        payload = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "reviewer": reviewer.strip(), "reason": reason.strip(),
            "snapshot_id": snapshot_id, "input_hash": result["input_hash"],
            "selected": sorted(result["selected"]), "points": result["points"],
            "spent_bdt": result["spent"], "previous_hash": previous[0] if previous else "GENESIS",
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        db.execute("""INSERT INTO reviews (timestamp_utc,reviewer,reason,snapshot_id,
            input_hash,selected_json,points,spent_bdt,previous_hash,entry_hash)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (payload["timestamp_utc"], payload["reviewer"], payload["reason"],
             snapshot_id, result["input_hash"], json.dumps(payload["selected"]),
             result["points"], result["spent"], payload["previous_hash"], digest))
        return {"status": "HUMAN_REVIEW_RECORDED", "entry_hash": digest,
                "input_hash": result["input_hash"], "snapshot_id": snapshot_id}


def review_history(db_path=DEFAULT_DB):
    if not Path(db_path).exists():
        return []
    with closing(_connect(db_path)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM reviews ORDER BY id")]


def verify_review_chain(db_path=DEFAULT_DB):
    previous = "GENESIS"
    for row in review_history(db_path):
        payload = {"timestamp_utc": row["timestamp_utc"], "reviewer": row["reviewer"],
                   "reason": row["reason"], "snapshot_id": row["snapshot_id"],
                   "input_hash": row["input_hash"], "selected": json.loads(row["selected_json"]),
                   "points": row["points"], "spent_bdt": row["spent_bdt"],
                   "previous_hash": row["previous_hash"]}
        expected = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        if row["previous_hash"] != previous or row["entry_hash"] != expected:
            return False
        previous = expected
    return True
