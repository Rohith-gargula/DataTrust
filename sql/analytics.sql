CREATE VIEW IF NOT EXISTS v_run_summary AS
SELECT r.*, COUNT(c.rule_id) AS check_count,
 SUM(CASE WHEN c.status='PASS' THEN 1 ELSE 0 END) AS passed_checks,
 SUM(CASE WHEN c.status='FAIL' THEN 1 ELSE 0 END) AS failed_checks,
 SUM(CASE WHEN c.status='SKIP' THEN 1 ELSE 0 END) AS skipped_checks
FROM audit_run r LEFT JOIN check_result c
ON r.batch_id=c.batch_id AND r.run_key=c.run_key
GROUP BY r.batch_id,r.run_key;
CREATE VIEW IF NOT EXISTS v_incidents AS
SELECT r.batch_id,r.run_key,r.dataset,r.scenario,r.is_simulated,r.status AS run_status,
 c.rule_id,c.severity,c.status AS check_status,c.violations,c.detail,c.examples_json,c.remediation
FROM audit_run r JOIN check_result c ON r.batch_id=c.batch_id AND r.run_key=c.run_key
WHERE c.status <> 'PASS';
CREATE VIEW IF NOT EXISTS v_fault_detection AS
SELECT batch_id,run_key,dataset,scenario,expected_rule,expected_detected,status,publish_count
FROM audit_run WHERE is_simulated=1;
CREATE VIEW IF NOT EXISTS v_batch_health AS
SELECT batch_id, COUNT(*) AS runs,
 SUM(CASE WHEN is_simulated=0 THEN row_count ELSE 0 END) AS reference_rows,
 SUM(CASE WHEN is_simulated=0 AND status='PASS' THEN 1 ELSE 0 END) AS passing_baselines,
 SUM(CASE WHEN is_simulated=1 AND expected_detected=1 THEN 1 ELSE 0 END) AS detected_faults,
 SUM(is_simulated) AS injected_faults,
 SUM(CASE WHEN status='BLOCKED' THEN 1 ELSE 0 END) AS blocked_runs,
 SUM(CASE WHEN status='REVIEW' THEN 1 ELSE 0 END) AS review_runs,
 SUM(publish_count) AS published_rows,
 SUM(CASE WHEN is_simulated=1 THEN publish_count ELSE 0 END) AS simulated_published_rows
FROM audit_run GROUP BY batch_id;
