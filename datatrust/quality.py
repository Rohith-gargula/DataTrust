"""Contract checks with reproducible evidence, explicit skip and quality gates."""
from collections import Counter
from datetime import date,timedelta
from statistics import median
import math
from .config import START,END
RULES={
 "schema_shape":("ERROR","Restore the expected fields in the producer or update the versioned adapter after review."),
 "required_values":("ERROR","Trace missing fields to the source response and rerun extraction."),
 "field_types":("ERROR","Validate parsing and enforce the declared type before loading."),
 "entity_domain":("ERROR","Check dimension codes against the feed contract."),
 "unique_key":("ERROR","Identify replayed records or duplicate joins; investigate before deduplication."),
 "calendar_coverage":("ERROR","Compare missing entity/date keys with the source publication calendar and backfill."),
 "calendar_membership":("ERROR","Remove out-of-period or unexpected keys only after validating their origin."),
 "row_volume":("WARN","Compare row counts with the expected calendar; investigate completeness or duplication."),
 "period_freshness":("ERROR","Check the latest historical period for each entity and backfill late records."),
 "numeric_bounds":("ERROR","Inspect invalid values and measurement units; correct at the source if possible."),
 "cross_field":("ERROR","Investigate inconsistent daily minimum/maximum values."),
 "median_shift":("WARN","Compare distribution shifts with source changes and the baseline; approve or investigate.")
}
def finite(v): return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def valid_date(v):
    if not isinstance(v,str):return False
    try:return date.fromisoformat(v).isoformat()==v
    except ValueError:return False
def key_of(row,c):
    e=row.get(c["entity_key"]);d=row.get(c["date_key"])
    return (e,d) if isinstance(e,str) and valid_date(d) else None
def expected_keys(c):
    start=date.fromisoformat(START);end=date.fromisoformat(END)
    days=[start+timedelta(days=n) for n in range((end-start).days+1)]
    if c["calendar"]=="TARGET weekdays":
        days=[d for d in days if d.weekday()<5 and d.isoformat() not in set(c["closed_dates"])]
    elif c["calendar"]!="daily UTC":raise ValueError("Unsupported calendar")
    return {(e,d.isoformat()) for e in c["entities"] for d in days}
def key_label(k):return " / ".join(k) if k else "invalid key"
def result(rule,inspected,violations,detail,samples=(),skip=False):
    severity,action=RULES[rule]
    return {"rule_id":rule,"severity":severity,"status":"FAIL" if violations else "SKIP" if skip else "PASS",
        "inspected":int(inspected),"violations":int(violations),"detail":detail,
        "examples":list(samples)[:5],"remediation":action}
def matches(v,t):
    return finite(v) if t=="number" else valid_date(v) if t=="date" else isinstance(v,str) if t=="str" else False
def numbers(rows,entity,field,c):
    return [r[field] for r in rows if r.get(c["entity_key"])==entity and finite(r.get(field))]
def evaluate(rows,c,reference):
    R=[];expected=expected_keys(c);N=len(rows);fields=c["fields"]
    if any(not isinstance(r,dict) for r in rows):raise ValueError("Rows must be normalized dictionaries")
    def label(r):return key_label(key_of(r,c))
    wrong=[label(r)+": missing "+",".join(sorted(set(fields)-set(r)))+"; extra "+",".join(sorted(set(r)-set(fields))) for r in rows if set(r)!=set(fields)]
    R.append(result("schema_shape",N,len(wrong),"Record keys must match the declared contract exactly.",wrong))
    missing=[label(r)+": "+", ".join(k for k in fields if r.get(k) is None or r.get(k)=="") for r in rows if any(r.get(k) is None or r.get(k)=="" for k in fields)]
    R.append(result("required_values",N,len(missing),"All declared fields are required.",missing))
    types=[label(r)+": "+", ".join(k for k,t in fields.items() if r.get(k) is not None and r.get(k)!="" and not matches(r[k],t)) for r in rows if any(r.get(k) is not None and r.get(k)!="" and not matches(r[k],t) for k,t in fields.items())]
    R.append(result("field_types",N,len(types),"Date strings must be ISO dates; metrics must be finite numeric values.",types))
    invalid=[label(r) for r in rows if r.get(c["entity_key"]) not in c["entities"]]
    R.append(result("entity_domain",N,len(invalid),"Entity identifier must be in the configured domain.",invalid))
    keys=[key_of(r,c) for r in rows]; counts=Counter(k for k in keys if k)
    duplicates=sum(n-1 for n in counts.values() if n>1)
    dup_labels=[f"{key_label(k)}: {n} records" for k,n in sorted(counts.items()) if n>1]
    R.append(result("unique_key",len(keys),duplicates,"One record per entity/date; excess duplicate rows counted.",dup_labels))
    absent=sorted(expected-set(counts)); unexpected=sorted(set(counts)-expected)
    R.append(result("calendar_coverage",len(expected),len(absent),f"{len(expected)-len(absent)}/{len(expected)} expected entity/date keys present.",map(key_label,absent)))
    R.append(result("calendar_membership",len(counts),len(unexpected),"Distinct keys must belong to the configured period and publication calendar.",map(key_label,unexpected)))
    change=abs(N-len(expected))/len(expected)
    R.append(result("row_volume",len(expected),abs(N-len(expected)) if change>c["volume_threshold_fraction"] else 0,f"Observed {N}; expected {len(expected)}; absolute deviation {change:.1%} (limit {c['volume_threshold_fraction']:.1%})."))
    late=[]
    for entity in c["entities"]:
        exp=max(d for e,d in expected if e==entity)
        act=max((d for e,d in counts if e==entity and (e,d) in expected),default=None)
        lag=(date.fromisoformat(exp)-date.fromisoformat(act)).days if act else None
        if lag is None or lag>c["freshness_lag_days"]:late.append(f"{entity}: latest {act or 'missing'}, expected {exp}, lag {lag if lag is not None else 'unavailable'} days")
    R.append(result("period_freshness",len(c["entities"]),len(late),f"Historical period-end lag tolerance: {c['freshness_lag_days']} calendar day(s); not live source freshness.",late))
    bad=[];eligible=0
    for r in rows:
        failures=[]
        for f,bounds in c["bounds"].items():
            if not finite(r.get(f)):continue
            v=r[f];eligible+=1
            if ("min" in bounds and v<bounds["min"]) or ("max" in bounds and v>bounds["max"]) or ("exclusive_min" in bounds and v<=bounds["exclusive_min"]):failures.append(f"{f}={v}")
        if failures:bad.append(label(r)+": "+", ".join(failures))
    R.append(result("numeric_bounds",N,len(bad),"Project-configured value bounds; field types checked separately.",bad,skip=eligible==0))
    if "relationship" in c:
        lo,hi=c["relationship"]["lower"],c["relationship"]["upper"]
        eligible=[r for r in rows if finite(r.get(lo)) and finite(r.get(hi))]
        bad=[f"{label(r)}: {lo}>{hi}" for r in eligible if r[lo]>r[hi]]
        R.append(result("cross_field",len(eligible),len(bad),"Daily minimum must not exceed daily maximum.",bad,skip=not eligible))
    drift=c["drift"];shifted=[];skipped=[];assessed=0
    for entity in c["entities"]:
        a=numbers(reference,entity,drift["field"],c);b=numbers(rows,entity,drift["field"],c)
        if min(len(a),len(b))<drift["min_samples"]:
            skipped.append(entity);continue
        assessed+=1
        ref=median(a);obs=median(b);delta=abs(obs-ref)
        measure=delta/max(abs(ref),drift.get("denominator_floor",1e-6)) if drift["method"]=="relative_median" else delta
        if measure>drift["threshold"]:shifted.append(f"{entity}: baseline median={ref:.5g}, observed={obs:.5g}, shift={measure:.3g}")
    R.append(result("median_shift",assessed,len(shifted),f"{drift['method']} for {drift['field']}; threshold {drift['threshold']}; {assessed}/{len(c['entities'])} entity groups assessed"+(f"; insufficient samples: {', '.join(skipped)}" if skipped else ""),shifted,skip=bool(skipped)))
    return R
def outcome(results):
    if any(r["severity"]=="ERROR" and r["status"]!="PASS" for r in results):return "BLOCKED"
    if any(r["status"]!="PASS" for r in results):return "REVIEW"
    return "PASS"
