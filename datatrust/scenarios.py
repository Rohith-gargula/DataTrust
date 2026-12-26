"""Controlled fault injection. Faulted rows are never source observations or eligible for publication."""
from copy import deepcopy
SCENARIOS=[
 ("duplicate_key","ecb_fx","unique_key","Repeat one currency/date row."),
 ("null_metric","weather_daily","required_values","Replace one maximum temperature with null."),
 ("schema_change","ecb_fx","schema_shape","Rename the rate field on one row."),
 ("invalid_range","weather_daily","numeric_bounds","Set one precipitation value to an impossible negative number."),
 ("missing_period","weather_daily","calendar_coverage","Remove 12 consecutive Berlin daily records from the middle of the window."),
 ("stale_period","ecb_fx","period_freshness","Remove the last 10 calendar days across all currency series."),
 ("type_change","ecb_fx","field_types","Convert a numeric rate to an invalid string."),
 ("distribution_shift","ecb_fx","median_shift","Multiply all USD rates by 1.25; a valid-looking persistent shift."),
 ("inverted_bounds","weather_daily","cross_field","Make one daily minimum greater than the maximum."),
 ("unexpected_entity","ecb_fx","entity_domain","Change one currency to a code outside the contract.")
]
def inject(rows,name):
    x=deepcopy(rows)
    if not x:raise ValueError("Cannot inject faults into an empty reference")
    if name=="duplicate_key":x.append(deepcopy(x[0]))
    elif name=="null_metric":x[0]["temp_max_c"]=None
    elif name=="schema_change":x[0]["renamed_rate"]=x[0].pop("rate")
    elif name=="invalid_range":x[0]["precip_mm"]=-5
    elif name=="missing_period":x=[r for r in x if not(r["city"]=="Berlin" and "2024-03-10"<=r["date"]<="2024-03-21")]
    elif name=="stale_period":x=[r for r in x if r["date"]<="2024-06-18"]
    elif name=="type_change":x[0]["rate"]="not_numeric"
    elif name=="distribution_shift":
        for r in x:
            if r["currency"]=="USD":r["rate"]*=1.25
    elif name=="inverted_bounds":x[0]["temp_min_c"]=x[0]["temp_max_c"]+5
    elif name=="unexpected_entity":x[0]["currency"]="UNCONFIGURED"
    else:raise ValueError("Unknown fault scenario")
    return x
