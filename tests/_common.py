"""Wspólne pomocniki testów (ścieżki, dane, scenariusze)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

PATIENTS_PATH = ROOT / "data" / "patients_250.json"
SAMPLE_CSV = ROOT / "data" / "sample_clinic_export.csv"


def load_patients():
    return json.loads(PATIENTS_PATH.read_text(encoding="utf-8"))
