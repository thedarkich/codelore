"""Model x answer-length shootout on the UNSEEN astrolabe repo.

Reuses the stress-test harness (synthetic repo, gold markers, grounding
metric) and sweeps decoder model against answer-length caps to answer the
question: does a shorter (~120-word) answer improve precision?

Run:  python benchmarks/shootout_matrix.py
Env:  CODELORE_OUT_DIR (output dir, default benchmarks/output)
      SHOOTOUT_MODELS  (comma-separated, default as below)
      SHOOTOUT_CAPS    (comma-separated token caps)

Writes {OUT_DIR}/shootout_matrix.json and prints a summary table.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from stress_test import QUESTIONS, build_synth, make_grounding

from codelore import CodeloreRouter, OllamaClient
from codelore.config import CodeloreConfig

OUT_DIR = Path(os.environ.get("CODELORE_OUT_DIR", Path(__file__).resolve().parent / "output"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

MODELS = [m.strip() for m in os.environ.get("SHOOTOUT_MODELS",
                                            "qwen3:8b,llama3:8b-instruct-q4_K_M").split(",") if m.strip()]
CAPS = [int(c) for c in os.environ.get("SHOOTOUT_CAPS", "768,200").split(",") if c.strip()]
# 200 tokens ≈ 120 words.


def run_repo(ws: Path, model: str, cap: int, ground, gold: dict) -> dict:
    cfg = CodeloreConfig.defaults()
    cfg.decoder_model = model
    router = CodeloreRouter(ws, config=cfg)
    router.ast.scan()
    hits = 0
    gnd_scores: list[float] = []
    for qid, q in QUESTIONS.items():
        ans = router.answer(q, num_predict=cap, record_history=False)
        hits += sum(1 for m in gold[qid] if m in ans.text)
        gnd_scores.append(ground(ans.text) * 100)
    return {"model": model, "cap": cap, "gold": hits,
            "gold_total": sum(len(v) for v in gold.values()),
            "grounding_pct": round(statistics.fmean(gnd_scores), 1)}


def main() -> int:
    client = OllamaClient()
    if not client.healthy():
        print("ollama offline")
        return 1

    ws = Path(tempfile.mkdtemp(prefix="codelore_shootout_"))
    gold = build_synth(ws)
    sem_router = CodeloreRouter(ws, config=CodeloreConfig.defaults())
    sem_router.ast.scan()
    sem_router.semantic.process(verbose=False)
    skels = sem_router.ast.all_skeletons()  # refresh w/ summaries
    ground = make_grounding(skels)

    print(f"models={MODELS} caps={CAPS}  (200 tokens ~= 120 words)\n")
    rows: list[dict] = []

    for model in MODELS:
        for cap in CAPS:
            row = run_repo(ws, model, cap, ground, gold)
            rows.append(row)
            print(f"  {model:26s} cap={cap:>4}: gold={row['gold']}/{row['gold_total']} "
                  f"grounding={row['grounding_pct']}%")

    out_path = OUT_DIR / "shootout_matrix.json"
    out_path.write_text(json.dumps({"models": MODELS, "caps": CAPS, "rows": rows},
                                   indent=2), encoding="utf-8")

    print(f"\nWrote {out_path}")
    print("      gold = exact marker hits on the UNSEEN repo (25 total)")
    print("      grounding = % of cited symbols/paths that really exist")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
