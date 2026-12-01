"""Shared helpers for loading test rows and writing system outputs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "results" / "outputs"


def load_test(dataset: str, sample: bool = True, asset_level: str = "B1") -> list[dict]:
    """Test rows for one dataset, with 'target_level' filled in (ASSET -> asset_level)."""
    rows = [json.loads(l) for l in (ROOT / "data" / "processed" / "test.jsonl").open(encoding="utf-8")]
    rows = [r for r in rows if r["dataset"] == dataset]
    if sample:
        keep = set(json.loads((ROOT / "data" / "test_sample_ids.json").read_text(encoding="utf-8"))[dataset])
        rows = [r for r in rows if r["id"] in keep]
    for r in rows:
        r["target_level"] = r["level"] or asset_level
    return rows


def write_outputs(system: str, dataset: str, rows: list[dict], outputs: list[str], meta: dict) -> Path:
    out_dir = OUTPUTS / system
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"test_{dataset}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for r, o in zip(rows, outputs):
            f.write(json.dumps({"id": r["id"], "system": system, "dataset": dataset,
                                "target_level": r["target_level"], "source": r["source"],
                                "output": o, **meta}, ensure_ascii=False) + "\n")
    return path


def read_outputs(system: str, dataset: str) -> list[dict]:
    path = OUTPUTS / system / f"test_{dataset}.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.open(encoding="utf-8")]
