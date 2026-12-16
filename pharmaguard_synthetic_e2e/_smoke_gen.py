import os, sys
from pathlib import Path
LEVEL = os.environ.get("LEVEL", "medium")
RUN = os.environ.get("RUN_ID", "smoke_" + LEVEL)
BASE = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode" / ("pharmaguard_synthetic_e2e_" + RUN)
BASE.mkdir(parents=True, exist_ok=True)
os.environ["PHARMAGUARD_DATA_DIR"] = str(BASE)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_dataset as g
m = g.generate(LEVEL, Path(__file__).resolve().parent)
print("DB:", BASE / "pharmaguard.db")
print("COUNTS:", m["counts"])
