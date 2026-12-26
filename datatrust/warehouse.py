"""Append-only quality audit mart and database-enforced publication gate."""
import json,sqlite3
from .config import ROOT
def connect(path=None):
    con=sqlite3.connect(path if path is not None else ROOT/"data"/"datatrust.sqlite")
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    for f in ("schema.sql","analytics.sql"):con.executescript((ROOT/"sql"/f).read_text(encoding="utf-8"))
    return con
def persist(con,batch,runs):
    with con:
        con.execute("INSERT INTO audit_batch VALUES (?,?,?,?,?,?)", [batch[k] for k in ("batch_id","created_at_utc","contract_version","reference_hash","window_start","window_end")])
        for r,checks,published in runs:
            fields=("batch_id","run_key","dataset","scenario","is_simulated","description","expected_rule","expected_detected","row_count","status","input_sha256","reference_sha256","elapsed_ms","publish_count")
            con.execute("INSERT INTO audit_run VALUES ("+",".join("?" for _ in fields)+")",[r[k] for k in fields])
            for c in checks:
                con.execute("INSERT INTO check_result VALUES (?,?,?,?,?,?,?,?,?,?)",(r["batch_id"],r["run_key"],c["rule_id"],c["severity"],c["status"],c["inspected"],c["violations"],c["detail"],json.dumps(c["examples"],ensure_ascii=False),c["remediation"]))
            for entity,day,raw in published:
                con.execute("INSERT INTO published_observation VALUES (?,?,?,?,?)",(r["batch_id"],r["run_key"],entity,day,json.dumps(raw,ensure_ascii=False,allow_nan=False)))
def query(con,sql,params=()):
    return [dict(row) for row in con.execute(sql,params).fetchall()]
