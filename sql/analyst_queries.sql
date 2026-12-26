-- 1. Latest completed replay health.
WITH latest AS (
 SELECT batch_id FROM audit_batch ORDER BY created_at_utc DESC,batch_id DESC LIMIT 1
)
SELECT h.* FROM v_batch_health h JOIN latest l ON h.batch_id=l.batch_id;

-- 2. Incident triage queue: blocked runs first with explicit simulated flag.
SELECT dataset,scenario,is_simulated,rule_id,severity,violations,detail,remediation
FROM v_incidents WHERE batch_id=(SELECT batch_id FROM audit_batch ORDER BY created_at_utc DESC,batch_id DESC LIMIT 1)
ORDER BY CASE severity WHEN 'ERROR' THEN 0 ELSE 1 END,dataset,scenario,rule_id;

-- 3. Rule failure frequency across the latest controlled replay.
SELECT c.rule_id,c.severity,COUNT(*) AS check_executions,
 SUM(CASE WHEN c.status='FAIL' THEN 1 ELSE 0 END) AS failed_executions,
 ROUND(100.0*SUM(CASE WHEN c.status='FAIL' THEN 1 ELSE 0 END)/COUNT(*),2) AS fail_pct
FROM check_result c
WHERE c.batch_id=(SELECT batch_id FROM audit_batch ORDER BY created_at_utc DESC,batch_id DESC LIMIT 1)
GROUP BY c.rule_id,c.severity ORDER BY failed_executions DESC,c.rule_id;

-- 4. Replay history, operational baseline pass count and change since previous batch.
WITH history AS (
 SELECT b.created_at_utc,h.* FROM v_batch_health h JOIN audit_batch b ON h.batch_id=b.batch_id
)
SELECT created_at_utc,reference_rows,passing_baselines,published_rows,
 published_rows-LAG(published_rows) OVER (ORDER BY created_at_utc,batch_id) AS published_row_change,
 detected_faults,injected_faults
FROM history ORDER BY created_at_utc DESC,batch_id DESC;

-- 5. Confirm no simulated or blocked record entered published observations.
SELECT p.batch_id,p.run_key,COUNT(*) AS invalid_rows
FROM published_observation p JOIN audit_run r ON p.batch_id=r.batch_id AND p.run_key=r.run_key
WHERE r.is_simulated=1 OR r.status<>'PASS' GROUP BY p.batch_id,p.run_key;
