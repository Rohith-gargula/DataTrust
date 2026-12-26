import copy,csv,hashlib,json,re,sqlite3,tempfile,unittest
from pathlib import Path
from datatrust.config import ROOT,DATASETS,REFERENCE,EXPORTS
from datatrust.acquire import load_reference,hash_rows,parse_fx,parse_weather
from datatrust.quality import evaluate,outcome,expected_keys,finite
from datatrust.scenarios import SCENARIOS,inject
from datatrust.pipeline import replay,execute_run
from datatrust.warehouse import connect,query

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.ds,cls.manifest=load_reference()
    def test_calendar_expected_counts(self):
        self.assertEqual(len(expected_keys(DATASETS["ecb_fx"])),378)
        self.assertEqual(len(expected_keys(DATASETS["weather_daily"])),546)
    def test_target_closures_and_weekends(self):
        keys=expected_keys(DATASETS["ecb_fx"])
        for d in ["2024-01-01","2024-03-29","2024-04-01","2024-05-01","2024-06-30"]:
            self.assertNotIn(("USD",d),keys)
        self.assertIn(("USD","2024-06-28"),keys)
    def test_reference_checksums(self):
        self.assertEqual(set(self.ds),set(self.manifest["datasets"]))
        for d,rows in self.ds.items():
            self.assertEqual(hash_rows(rows),self.manifest["datasets"][d]["sha256"])
    def test_reference_passes(self):
        for d,rows in self.ds.items():
            with self.subTest(d=d):self.assertEqual(outcome(evaluate(rows,DATASETS[d],rows)),"PASS")
    def test_finite_numeric(self):
        for v in [True,None,float("inf"),float("nan"),"1.0"]:
            self.assertFalse(finite(v))
        self.assertTrue(finite(1.0))
    def test_empty_input_fails_closed(self):
        q=evaluate([],DATASETS["ecb_fx"],self.ds["ecb_fx"])
        self.assertEqual(outcome(q),"BLOCKED")
        self.assertEqual(next(r for r in q if r["rule_id"]=="calendar_coverage")["violations"],378)
    def test_source_data_not_mutated(self):
        for name,d,_,_ in SCENARIOS:
            before=hash_rows(self.ds[d])
            inject(self.ds[d],name)
            self.assertEqual(hash_rows(self.ds[d]),before)
    def test_all_expected_faults(self):
        for name,d,target,_ in SCENARIOS:
            with self.subTest(scenario=name):
                q=evaluate(inject(self.ds[d],name),DATASETS[d],self.ds[d])
                self.assertEqual(next(r for r in q if r["rule_id"]==target)["status"],"FAIL")
                self.assertIn(outcome(q),("REVIEW","BLOCKED"))
    def test_duplicate_count(self):
        rows=inject(self.ds["ecb_fx"],"duplicate_key")
        q=evaluate(rows,DATASETS["ecb_fx"],self.ds["ecb_fx"])
        self.assertEqual(next(r for r in q if r["rule_id"]=="unique_key")["violations"],1)
    def test_missing_period_count(self):
        d="weather_daily";rows=inject(self.ds[d],"missing_period")
        q=evaluate(rows,DATASETS[d],self.ds[d])
        self.assertEqual(next(r for r in q if r["rule_id"]=="calendar_coverage")["violations"],12)
    def test_drift_warn_review(self):
        d="ecb_fx";q=evaluate(inject(self.ds[d],"distribution_shift"),DATASETS[d],self.ds[d])
        self.assertEqual(outcome(q),"REVIEW")
        self.assertEqual(next(r for r in q if r["rule_id"]=="median_shift")["violations"],1)
    def test_stale_group_violation_count(self):
        d="ecb_fx";q=evaluate(inject(self.ds[d],"stale_period"),DATASETS[d],self.ds[d])
        self.assertEqual(next(r for r in q if r["rule_id"]=="period_freshness")["violations"],3)
    def test_raw_ecb_schema_rejected(self):
        with self.assertRaises(ValueError):parse_fx(b"bad,fields\n1,2")
    def test_raw_weather_unit_rejected(self):
        with self.assertRaises(ValueError):parse_weather(json.dumps({"daily":{},"daily_units":{},"utc_offset_seconds":3600}).encode(),"Berlin")
    def test_sim_even_clean_not_published(self):
        d="ecb_fx";r,q,p=execute_run("test",d,self.ds[d],self.ds[d],"simclean","unique_key","Clean simulated control",True)
        self.assertEqual(r["status"],"PASS");self.assertEqual(p,[]);self.assertEqual(r["publish_count"],0)
class WarehouseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"audit.sqlite"
        self.ds,self.manifest=load_reference();self.payload=replay(self.ds,self.manifest,self.path)
        self.con=connect(self.path)
    def tearDown(self):
        self.con.close();self.tmp.cleanup()
    def test_replay_metrics(self):
        s=self.payload["summary"]
        self.assertEqual(s["reference_rows"],924);self.assertEqual(s["detected_faults"],10)
        self.assertEqual(s["blocked_runs"],9);self.assertEqual(s["review_runs"],1)
        self.assertEqual(s["published_rows"],924);self.assertEqual(s["simulated_published_rows"],0)
    def test_gate_enforced_by_database(self):
        batch=self.payload["summary"]["batch_id"]
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO published_observation VALUES (?,?,?,?,?)",(batch,"ecb_fx:duplicate_key","GBP","2024-01-02","{}"))
        self.con.rollback()
    def test_actual_publication_count(self):
        found=query(self.con,"SELECT COUNT(*) AS n FROM published_observation")[0]["n"]
        self.assertEqual(found,924)
        found=query(self.con,"SELECT COUNT(*) AS n FROM published_observation p JOIN audit_run r ON p.batch_id=r.batch_id AND p.run_key=r.run_key WHERE r.is_simulated=1 OR r.status<>'PASS'")[0]["n"]
        self.assertEqual(found,0)
    def test_append_audit_history(self):
        second=replay(self.ds,self.manifest,self.path)
        self.assertNotEqual(second["summary"]["batch_id"],self.payload["summary"]["batch_id"])
        self.assertEqual(query(self.con,"SELECT COUNT(*) AS n FROM audit_batch")[0]["n"],2)
        self.assertEqual(query(self.con,"SELECT COUNT(*) AS n FROM published_observation")[0]["n"],1848)
    def test_baseline_only(self):
        x=replay(self.ds,self.manifest,self.path,True)["summary"]
        self.assertEqual(x["runs"],2);self.assertEqual(x["injected_faults"],0);self.assertEqual(x["published_rows"],924)
    def test_queries_execute(self):
        for sql in (ROOT/"sql"/"analyst_queries.sql").read_text().split(";"):
            if sql.strip():query(self.con,sql)
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((EXPORTS/"replay_snapshot.json").read_text(encoding="utf-8"))
    def test_summary_snapshot_consistent(self):
        summary=json.loads((EXPORTS/"build_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary,self.data["summary"])
        self.assertEqual(len(self.data["runs"]),summary["runs"])
        self.assertEqual(len(self.data["checks"]),summary["check_executions"])
        self.assertEqual(sum(r["status"]=="FAIL" for r in self.data["checks"]),summary["failed_checks"])
    def test_dashboard_embedded_snapshot_matches(self):
        html=(ROOT/"dashboard.html").read_text(encoding="utf-8")
        found=json.loads(re.search(r'<script type="application/json" id="dataset-json">(.*?)</script>',html,re.S).group(1))
        self.assertEqual(found,self.data)
        self.assertEqual(html,(ROOT/"docs"/"index.html").read_text(encoding="utf-8"))
    def test_exports_match_counts(self):
        for k in ["runs","checks","incidents","faults","sources"]:
            with (EXPORTS/(k+".csv")).open(encoding="utf-8",newline="") as f:self.assertEqual(len(list(csv.DictReader(f))),len(self.data[k]))
if __name__=="__main__":unittest.main()
