"""Run live/reference quality checks and isolated, deterministic fault replay."""
import argparse,csv,json,time,uuid
from .config import ROOT,EXPORTS,DATASETS,CONTRACTS,START,END
from .acquire import acquire,load_reference,utc,hash_rows,canonical,sha_bytes
from .quality import evaluate,outcome
from .scenarios import SCENARIOS,inject
from .warehouse import connect,persist,query
def execute_run(batch_id,dataset,rows,baseline,scenario="baseline",expected=None,description="Real historical snapshot; no injected faults",simulated=False):
    c=DATASETS[dataset];t=time.perf_counter()
    checks=evaluate(rows,c,baseline)
    status=outcome(checks)
    detected=None if not simulated else int(any(q["rule_id"]==expected and q["status"]=="FAIL" for q in checks))
    published=[(r[c["entity_key"]],r[c["date_key"]],r) for r in rows] if status=="PASS" and not simulated else []
    run={"batch_id":batch_id,"run_key":dataset+":"+scenario,"dataset":dataset,"scenario":scenario,"is_simulated":int(simulated),"description":description,
         "expected_rule":expected,"expected_detected":detected,"row_count":len(rows),"status":status,
         "input_sha256":hash_rows(rows),"reference_sha256":hash_rows(baseline),"elapsed_ms":round((time.perf_counter()-t)*1000,3),"publish_count":len(published)}
    return run,checks,published
def replay(datasets,manifest,db_path=None,baseline_only=False):
    batch={"batch_id":str(uuid.uuid4()),"created_at_utc":utc(),"contract_version":CONTRACTS["contract_version"],
           "reference_hash":sha_bytes(canonical(manifest["datasets"])),"window_start":START,"window_end":END}
    runs=[execute_run(batch["batch_id"],d,rows,rows) for d,rows in datasets.items()]
    if not baseline_only:
        for name,dataset,target,description in SCENARIOS:
            rows=datasets[dataset];runs.append(execute_run(batch["batch_id"],dataset,inject(rows,name),rows,name,target,description,True))
    conn=connect(db_path)
    try:
        persist(conn,batch,runs)
        key=(batch["batch_id"],)
        r=query(conn,"SELECT * FROM v_run_summary WHERE batch_id=? ORDER BY is_simulated,dataset,scenario",key)
        checks=query(conn,"SELECT * FROM check_result WHERE batch_id=? ORDER BY run_key,rule_id",key)
        incidents=query(conn,"SELECT * FROM v_incidents WHERE batch_id=? ORDER BY severity,run_key,rule_id",key)
        faults=query(conn,"SELECT * FROM v_fault_detection WHERE batch_id=? ORDER BY dataset,scenario",key)
        health=query(conn,"SELECT * FROM v_batch_health WHERE batch_id=?",key)[0]
        count=query(conn,"SELECT COUNT(*) AS n FROM published_observation WHERE batch_id=?",key)[0]["n"]
    finally:conn.close()
    if health["published_rows"]!=count or health["simulated_published_rows"]!=0:raise AssertionError("Publication invariant violated")
    summary={**batch,**health,"source_snapshots":len(manifest["sources"]),"reference_rows_by_dataset":{k:len(v) for k,v in datasets.items()},"check_executions":len(checks),
             "incident_rows":len(incidents),"passed_checks":sum(c["status"]=="PASS" for c in checks),"failed_checks":sum(c["status"]=="FAIL" for c in checks),"skipped_checks":sum(c["status"]=="SKIP" for c in checks)}
    return {"summary":summary,"runs":r,"checks":checks,"incidents":incidents,"faults":faults,"sources":manifest["sources"]}
def csv_export(name,rows,fields=None):
    if fields is None:
        if not rows:return
        fields=list(rows[0])
    path=EXPORTS/name
    with path.open("w",encoding="utf-8",newline="") as out:
        w=csv.DictWriter(out,fieldnames=fields);w.writeheader();w.writerows(rows)
def build(fetch=False,refresh=False,baseline_only=False):
    if fetch or refresh:acquire(refresh)
    ds,manifest=load_reference()
    payload=replay(ds,manifest,baseline_only=baseline_only)
    EXPORTS.mkdir(parents=True,exist_ok=True)
    fields={
      "incidents":["batch_id","run_key","dataset","scenario","is_simulated","run_status","rule_id","severity","check_status","violations","detail","examples_json","remediation"],
      "faults":["batch_id","run_key","dataset","scenario","expected_rule","expected_detected","status","publish_count"]
    }
    for k in ("runs","checks","incidents","faults","sources"):
        csv_export(k+".csv",payload[k],fields.get(k))
    (EXPORTS/"build_summary.json").write_text(json.dumps(payload["summary"],indent=2,allow_nan=False),encoding="utf-8")
    (EXPORTS/"replay_snapshot.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    template=(ROOT/"docs"/"dashboard_template.html").read_text(encoding="utf-8")
    data=json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    html=template.replace("__DATATRUST_DATA__",data)
    (ROOT/"dashboard.html").write_text(html,encoding="utf-8")
    (ROOT/"docs"/"index.html").write_text(html,encoding="utf-8")
    print(json.dumps(payload["summary"],indent=2))
    print("Dashboard:",ROOT/"dashboard.html")
    return payload
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--fetch",action="store_true",help="Reacquire source snapshots using the verified cache where possible");p.add_argument("--refresh",action="store_true",help="Refresh cache and rebuild baseline");p.add_argument("--baseline-only",action="store_true",help="Validate and publish reference datasets without fault replay")
    a=p.parse_args();build(a.fetch,a.refresh,a.baseline_only)
