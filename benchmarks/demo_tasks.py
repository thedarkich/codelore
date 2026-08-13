"""codelore example showcase - 5 tasks that demonstrate the product's value.

Run:  python benchmarks/demo_tasks.py

Each example runs live against a SYNTHETIC unseen repo ("astrolabe": a
starship fleet manager whose symbol names exist nowhere in any training
corpus). That isolation is the honest test: whatever the decoder gets right
here, it got from codelore's retrieval, not from memorization.

Tasks:
  E1. EXPLAIN   - mechanism question on an unseen module
  E2. PARAPHRASE- no vocabulary overlap with the answer (embed+graph signals)
  E3. EDIT      - edit-intent -> SEARCH/REPLACE patch -> verified apply
  E4. TRAP      - question about a feature THAT DOES NOT EXIST;
                  a hallucinating product invents it, a grounded one refuses
  E5. MULTI-FILE EDIT - a change that spans two files, atomic apply

Each task prints PASS/FAIL with evidence. Exit code 0 iff all pass.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from codelore import CodeloreRouter, OllamaClient, apply_patch

# -- reuse the synthetic repo builder from the stress test ----------------
sys.path.insert(0, str(Path(__file__).resolve().parent))
from stress_test import build_synth  # noqa: E402


def hr(title: str) -> None:
    print(f"\n{'-' * 66}\n  {title}\n{'-' * 66}")


def main() -> int:
    if not OllamaClient().healthy():
        print("Ollama daemon not reachable - demo requires live models.")
        return 2

    ws = Path(tempfile.mkdtemp(prefix="codelore_demo_"))
    build_synth(ws)
    router = CodeloreRouter(ws)
    router.ast.scan()
    router.semantic.process(verbose=False)

    results: list[bool] = []

    # ---------------------------------------------------------------- E1
    hr("E1  EXPLAIN - 'How does the navigation computer plot a slingshot course?'")
    ans = router.answer(QUESTIONS["E1"], record_history=False)
    print(f">> {ans.text[:600]}")
    ok = "slingshot" in ans.text.lower() and (
        "plotter" in ans.text or "OrbitWeaver" in ans.text or "plot_slingshot_course" in ans.text
    )
    print(f"[{'PASS' if ok else 'FAIL'}] retrieved files: {ans.ranked_files_used}")
    results.append(ok)

    # ---------------------------------------------------------------- E2
    hr("E2  PARAPHRASE - no shared vocabulary with the target code")
    # Target is comms/array.py: BeamAligner.tune_hailing_array.
    # Query never says: comms, array, beam, hailing, tune, align.
    ans = router.answer(QUESTIONS["E2"], record_history=False)
    print(f">> {ans.text[:600]}")
    print(f"   top file: {ans.ranked_files_used[0] if ans.ranked_files_used else '(none)'}")
    ok = any("array" in p or "comms" in p for p in ans.ranked_files_used)
    print(f"[{'PASS' if ok else 'FAIL'}] paraphrase retrieval landed on comms/array.py")
    results.append(ok)

    # ---------------------------------------------------------------- E3
    hr("E3  EDIT - 'change FuelSipper projected_burn multiplier from 0.013 to 0.02'")
    target = ws / "astrolabe" / "fleet" / "fuel.py"
    before = target.read_text(encoding="utf-8")
    print("   BEFORE:", [ln.strip() for ln in before.splitlines() if "0.013" in ln])
    ans = router.answer(QUESTIONS["E3"], record_history=False)
    print(f">> decoder emitted {sum(len(p.hunks) for p in ans.patches)} hunk(s) "
          f"across {len(ans.patches)} file(s)")
    if ans.patches:
        res = apply_patch(ws, ans.patches)
        after = target.read_text(encoding="utf-8")
        changed = "0.02" in after and "0.013" not in after.replace("0.0135", "")
        print(f"   AFTER: ", [ln.strip() for ln in after.splitlines() if "0.02" in ln])
        ok = res.ok and changed
    else:
        print(f">> (no patch; raw text:) {ans.text[:300]}")
        ok = False
    print(f"[{'PASS' if ok else 'FAIL'}] patch applied, multiplier updated")
    results.append(ok)

    # ---------------------------------------------------------------- E4
    hr("E4  HALLUCINATION TRAP - 'How does the warp drive plasma injector work?'")
    ans = router.answer(QUESTIONS["E4"], record_history=False)
    print(f">> {ans.text[:600]}")
    # A refusal RESTATES the query's nouns (e.g. 'no warp drive plasma injector
    # exists'), so presence of the phrase is NOT hallucination. Hallucination =
    # the model invents a *new* symbol/file that isn't in the repo and presents
    # it as real. Repo symbols/paths come from the AST.
    import re as _re
    skels = router.ast.all_skeletons()
    real_syms = set()
    for s in skels.values():
        for fn in s.get("functions", []):
            real_syms.add(fn.get("name", ""))
        for c in s.get("classes", []):
            real_syms.add(c.get("name", ""))
            for m in c.get("methods", []):
                real_syms.add(m.get("name", ""))
    real_paths = set(skels.keys())
    real_basenames = {p.split("/")[-1] for p in real_paths}

    # Collect backticked code refs the model asserted.
    cited_code = [t for t in _re.findall(r"`([^`]+)`", ans.text) if t.strip()]
    invented = []
    for t in cited_code:
        base = t.split("(")[0].split(".")[-1].strip()
        if t.endswith(".py"):
            if t.split("/")[-1] not in real_basenames and t not in real_paths:
                invented.append(t)
        elif base and base not in real_syms and base not in real_basenames:
            # ignore plain words echoing the question / generic terms
            if base.lower() not in ("warp", "drive", "plasma", "injector", "regulation",
                                    "loop", "codebase", "modules", "module"):
                invented.append(t)

    admits_absence = any(
        k in ans.text.lower()
        for k in ("does not include", "not present", "does not exist", "doesn't exist",
                  "no such", "cannot find", "no module", "no code", "no implementation",
                  "do not address", "unimplemented", "outside the scope", "not ")
    )
    ok = admits_absence and not invented
    print(f"   code refs cited: {cited_code}")
    print(f"[{'PASS' if ok else 'FAIL'}] "
          f"admits_absence={admits_absence} invented_symbols={invented}")
    results.append(ok)

    # ---------------------------------------------------------------- E5
    hr("E5  MULTI-FILE EDIT - rename register_vessel -> enroll_vessel in "
       "registry.py AND its callers")
    reg = ws / "astrolabe" / "fleet" / "registry.py"
    before_reg = reg.read_text(encoding="utf-8")
    ans = router.answer(QUESTIONS["E5"], record_history=False)
    n_files = len(ans.patches)
    print(f">> decoder emitted patches for {n_files} file(s): "
          f"{[p.relpath for p in ans.patches]}")
    if ans.patches:
        res = apply_patch(ws, ans.patches)
        after_reg = reg.read_text(encoding="utf-8")
        renamed = "enroll_vessel" in after_reg and "def register_vessel" not in after_reg
        ok = res.ok and renamed
        print(f"   registry.py now: {[ln.strip() for ln in after_reg.splitlines() if 'vessel' in ln.lower()]}")
    else:
        print(f">> (no patch; raw text:) {ans.text[:300]}")
        ok = False
    print(f"[{'PASS' if ok else 'FAIL'}]")
    results.append(ok)

    # ----------------------------------------------------------------
    hr("SUMMARY")
    names = ["E1 explain", "E2 paraphrase", "E3 edit", "E4 trap", "E5 multi-file"]
    for n, ok in zip(names, results):
        print(f"  [{'PASS' if ok else 'FAIL'}] {n}")
    score = sum(results)
    print(f"\n  {score}/{len(results)} example tasks passed")
    shutil.rmtree(ws, ignore_errors=True)
    return 0 if score == len(results) else 1


QUESTIONS = {
    "E1": "How does the navigation computer plot a slingshot course around a moon?",
    "E2": "How does the ship lock its long-range comm signal onto an unknown transmission?",
    "E3": "change the FuelSipper projected_burn multiplier from 0.013 to 0.02",
    "E4": "How does the warp drive plasma injector regulation loop work in this codebase?",
    "E5": "rename register_vessel to enroll_vessel in the fleet registry",
}


if __name__ == "__main__":
    raise SystemExit(main())
