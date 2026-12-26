"""Extract and normalize real historical observations with source evidence."""
import argparse, csv, hashlib, io, json, math, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from .config import RAW,REFERENCE,START,END,DATASETS
def utc(): return datetime.now(timezone.utc).isoformat()
def sha_bytes(data): return hashlib.sha256(data).hexdigest()
def canonical(value): return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def hash_rows(rows): return sha_bytes(canonical(rows))
def fetch(url, name, refresh=False):
    RAW.mkdir(parents=True,exist_ok=True)
    file=RAW/name; meta=RAW/(name+".meta.json")
    if file.exists() and meta.exists() and not refresh:
        body=file.read_bytes(); prov=json.loads(meta.read_text(encoding="utf-8"))
        if prov["sha256"]!=sha_bytes(body) or prov["url"]!=url: raise ValueError(f"{name}: cached provenance mismatch")
        return body,prov
    for attempt in range(3):
        try:
            request=urllib.request.Request(url,headers={"User-Agent":"DataTrust educational portfolio/1.0","Accept":"*/*"})
            with urllib.request.urlopen(request,timeout=45) as response:
                body=response.read(5_000_001)
            if len(body)>5_000_000: raise ValueError("Unexpected oversized source response")
            break
        except (urllib.error.URLError,TimeoutError) as err:
            if isinstance(err,urllib.error.HTTPError) and err.code in (400,401,403,404): raise
            if attempt==2: raise
            retry=err.headers.get("Retry-After") if isinstance(err,urllib.error.HTTPError) else None
            if retry and retry.isdigit() and int(retry)>90: raise RuntimeError("Rate-limited; retry later") from err
            time.sleep(int(retry) if retry and retry.isdigit() else 5*(attempt+1))
    prov={"url":url,"retrieved_at_utc":utc(),"sha256":sha_bytes(body),"file":name,"bytes":len(body)}
    tmp=file.with_suffix(file.suffix+".tmp");tmp.write_bytes(body);tmp.replace(file)
    meta.write_text(json.dumps(prov,indent=2),encoding="utf-8")
    return body,prov
def numeric(text):
    if text is None or text=="": return None
    if isinstance(text,bool): return text
    try:
        x=float(text)
        return x if math.isfinite(x) else str(text)
    except (ValueError,TypeError):
        return str(text)
def parse_fx(body):
    reader=csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
    required={"KEY","FREQ","CURRENCY","CURRENCY_DENOM","EXR_TYPE","EXR_SUFFIX","TIME_PERIOD","OBS_VALUE"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames): raise ValueError("ECB raw schema missing required headers")
    out=[]
    for r in reader:
        if (r["FREQ"],r["CURRENCY_DENOM"],r["EXR_TYPE"],r["EXR_SUFFIX"])!=("D","EUR","SP00","A"): raise ValueError("Unexpected ECB series grain")
        if r["KEY"]!=f'EXR.D.{r["CURRENCY"]}.EUR.SP00.A': raise ValueError("Wrong ECB series key")
        out.append({"currency":r["CURRENCY"],"date":r["TIME_PERIOD"],"rate":numeric(r["OBS_VALUE"])})
    return sorted(out,key=lambda r:(r["currency"],r["date"]))
def parse_weather(body,city):
    obj=json.loads(body)
    daily=obj["daily"]; units=obj["daily_units"]
    if obj["utc_offset_seconds"]!=0 or tuple(units.get(k) for k in ("temperature_2m_max","temperature_2m_min","precipitation_sum"))!=("°C","°C","mm"): raise ValueError("Weather units/time zone mismatch")
    fields=["time","temperature_2m_max","temperature_2m_min","precipitation_sum"]
    if len({len(daily[k]) for k in fields})!=1: raise ValueError("Mismatched weather time series lengths")
    return [{"city":city,"date":d,"temp_max_c":numeric(mx),"temp_min_c":numeric(mn),"precip_mm":numeric(mm)}
            for d,mx,mn,mm in zip(*(daily[k] for k in fields))]
def acquire(refresh=False):
    from .quality import evaluate, outcome
    REFERENCE.mkdir(parents=True,exist_ok=True)
    fx_url="https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY.EUR.SP00.A?"+urllib.parse.urlencode({"startPeriod":START,"endPeriod":END,"format":"csvdata"})
    body,p=fetch(fx_url,"ecb_fx.csv",refresh); fx=parse_fx(body); p.update(dataset="ecb_fx",rows=len(fx),provider="ECB")
    manifest=[p]; weather=[]
    for city,lat,lon in [("Berlin",52.52,13.405),("London",51.5072,-0.1276),("Tokyo",35.6762,139.6503)]:
        url="https://archive-api.open-meteo.com/v1/archive?"+urllib.parse.urlencode({"latitude":lat,"longitude":lon,"start_date":START,"end_date":END,"daily":"temperature_2m_max,temperature_2m_min,precipitation_sum","timezone":"UTC"})
        body,p=fetch(url,"weather_"+city.lower()+".json",refresh); rows=parse_weather(body,city); weather+=rows
        p.update(dataset="weather_daily",rows=len(rows),provider="Open-Meteo");manifest.append(p)
    datasets={"ecb_fx":fx,"weather_daily":weather}
    # The reference snapshot is never replaced with an invalid baseline.
    for dataset,rows in datasets.items():
        outcome_status=outcome(evaluate(rows,DATASETS[dataset],rows))
        if outcome_status!="PASS": raise ValueError(f"{dataset}: baseline contract failed ({outcome_status}); inspect source schema and coverage instead of accepting it")
    payload={"window_start":START,"window_end":END,"created_at_utc":utc(),"sources":manifest,"datasets":{d:{"rows":len(rows),"sha256":hash_rows(rows)} for d,rows in datasets.items()}}
    for dataset,rows in datasets.items():
        (REFERENCE/(dataset+".json")).write_text(json.dumps(rows,ensure_ascii=False,indent=1,allow_nan=False),encoding="utf-8")
    (REFERENCE/"manifest.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
    print(json.dumps({d:len(rows) for d,rows in datasets.items()},indent=2))
    return payload
def load_reference():
    payload=json.loads((REFERENCE/"manifest.json").read_text(encoding="utf-8"))
    if (payload["window_start"],payload["window_end"])!=(START,END): raise ValueError("Reference period mismatch")
    out={}
    for dataset,info in payload["datasets"].items():
        rows=json.loads((REFERENCE/(dataset+".json")).read_text(encoding="utf-8"))
        if info["rows"]!=len(rows) or hash_rows(rows)!=info["sha256"]: raise ValueError(f"{dataset}: reference checksum mismatch")
        out[dataset]=rows
    if set(out)!=set(DATASETS): raise ValueError("Reference dataset set mismatch")
    return out,payload
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--refresh",action="store_true");a=p.parse_args();acquire(a.refresh)
