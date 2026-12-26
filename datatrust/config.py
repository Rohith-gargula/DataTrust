import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/"data"/"raw"
REFERENCE=ROOT/"data"/"reference"
EXPORTS=ROOT/"data"/"exports"
CONTRACTS=json.loads((ROOT/"config"/"contracts.json").read_text(encoding="utf-8"))
START=CONTRACTS["window_start"];END=CONTRACTS["window_end"]
DATASETS=CONTRACTS["datasets"]
