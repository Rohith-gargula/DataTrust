PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS audit_batch (
 batch_id TEXT PRIMARY KEY,
 created_at_utc TEXT NOT NULL,
 contract_version TEXT NOT NULL,
 reference_hash TEXT NOT NULL,
 window_start TEXT NOT NULL,
 window_end TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_run (
 batch_id TEXT NOT NULL REFERENCES audit_batch(batch_id),
 run_key TEXT NOT NULL,
 dataset TEXT NOT NULL,
 scenario TEXT NOT NULL,
 is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1)),
 description TEXT NOT NULL,
 expected_rule TEXT,
 expected_detected INTEGER CHECK(expected_detected IN (0,1)),
 row_count INTEGER NOT NULL CHECK(row_count>=0),
 status TEXT NOT NULL CHECK(status IN ('PASS','REVIEW','BLOCKED')),
 input_sha256 TEXT NOT NULL,
 reference_sha256 TEXT NOT NULL,
 elapsed_ms REAL NOT NULL,
 publish_count INTEGER NOT NULL CHECK(publish_count>=0),
 PRIMARY KEY(batch_id,run_key),
 CHECK(is_simulated=0 OR publish_count=0),
 CHECK(status='PASS' OR publish_count=0)
);
CREATE TABLE IF NOT EXISTS check_result (
 batch_id TEXT NOT NULL,
 run_key TEXT NOT NULL,
 rule_id TEXT NOT NULL,
 severity TEXT NOT NULL CHECK(severity IN ('ERROR','WARN')),
 status TEXT NOT NULL CHECK(status IN ('PASS','FAIL','SKIP')),
 inspected INTEGER NOT NULL,
 violations INTEGER NOT NULL,
 detail TEXT NOT NULL,
 examples_json TEXT NOT NULL,
 remediation TEXT NOT NULL,
 PRIMARY KEY(batch_id,run_key,rule_id),
 FOREIGN KEY(batch_id,run_key) REFERENCES audit_run(batch_id,run_key)
);
CREATE TABLE IF NOT EXISTS published_observation (
 batch_id TEXT NOT NULL,
 run_key TEXT NOT NULL,
 entity TEXT NOT NULL,
 observation_date TEXT NOT NULL,
 row_json TEXT NOT NULL,
 PRIMARY KEY(batch_id,run_key,entity,observation_date),
 FOREIGN KEY(batch_id,run_key) REFERENCES audit_run(batch_id,run_key)
);
CREATE INDEX IF NOT EXISTS ix_check_status ON check_result(batch_id,status,severity);
CREATE INDEX IF NOT EXISTS ix_run_dataset ON audit_run(batch_id,dataset,status);
CREATE TRIGGER IF NOT EXISTS publication_gate
BEFORE INSERT ON published_observation
FOR EACH ROW WHEN NOT EXISTS (
 SELECT 1 FROM audit_run r
 WHERE r.batch_id=NEW.batch_id AND r.run_key=NEW.run_key AND r.is_simulated=0 AND r.status='PASS'
)
BEGIN
 SELECT RAISE(ABORT,'Publication blocked by quality gate');
END;
