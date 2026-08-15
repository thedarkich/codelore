"""codelore stress test.

Sections:
  A. Synthetic private repo generation ("astrolabe" - a starship fleet manager;
     every name is invented, so qwen3:8b has ZERO training prior on it)
  B. Cold-start throughput (AST scan, semantic pass, embeddings)
  C. Rank latency percentiles (hybrid vs lexical) + PageRank microbench
  D. Pathological query handling (empty, stop-words-only, 1000-char, unicode)
  E. Patch stress: volume, accept/reject correctness, atomicity, throughput
  F. E2E shootout on the unseen repo: codelore vs baseline (grounding + gold)

Writes {OUT_DIR}/stress_results.json. All output ASCII (cp1251-safe).
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codelore import CodeloreRouter, OllamaClient
from codelore.patch import FilePatch, Hunk, apply_patch

OUT_DIR = Path(os.environ.get("CODELORE_OUT_DIR", Path(__file__).resolve().parent / "output"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
RESULTS: dict = {}


def section(name: str) -> None:
    print(f"\n=== {name} ===")


# ---------------------------------------------------------------------------
# A. Synthetic repo generation
# ---------------------------------------------------------------------------

# (relpath, content) - invented domain, cross-imports form a real graph.
SYNTH: dict[str, str] = {}


def _mod(doc: str, body: str) -> str:
    return f'"""{doc}"""\n{body}'


def build_synth(root: Path) -> dict[str, list[str]]:
    """Write the astrolabe package; returns {qid: [gold markers]}."""
    files: dict[str, str] = {
        "astrolabe/__init__.py": _mod("Astrolabe fleet manager.", ""),
        # nav --------------------------------------------------------------
        "astrolabe/nav/__init__.py": _mod("Navigation package.", ""),
        "astrolabe/nav/plotter.py": _mod(
            "Course plotting via gravitational slingshots.",
            """
from astrolabe.fleet.fuel import FuelSipper
from astrolabe.reactor.throttle import emergency_brake


class OrbitWeaver:
    \"\"\"Plots multi-body slingshot courses.\"\"\"

    def plot_slingshot_course(self, vessel, moon, approach_vector):
        \"\"\"Compute a slingshot course using the moon's gravity well.\"\"\"
        sipper = FuelSipper(vessel.tanks)
        if sipper.projected_burn(moon.mass) > 0.8:
            emergency_brake(vessel.reactor, 0.3)
        return self._stitch(approach_vector, moon.periapsis)

    def _stitch(self, vector, periapsis):
        return (vector, periapsis)
"""),
        "astrolabe/nav/eta.py": _mod(
            "Arrival-time estimation.",
            """
def estimate_arrival(course, current_velocity, course_corrections):
    \"\"\"Estimate arrival ticks after applying pending course corrections.\"\"\"
    remaining = course[1]
    burn = sum(c.delta_v for c in course_corrections)
    return remaining / max(current_velocity + burn, 1e-6)
"""),
        "astrolabe/nav/starfix.py": _mod(
            "Star-fix calibration for the nav telescope.",
            """
class StarFix:
    def calibrate(self, telescope, reference_stars):
        return len(reference_stars) > 3
"""),
        # fleet ------------------------------------------------------------
        "astrolabe/fleet/__init__.py": _mod("Fleet package.", ""),
        "astrolabe/fleet/fuel.py": _mod(
            "Cryo fuel management.",
            """
class FuelSipper:
    \"\"\"Tracks cryo tank levels and projects burn.\"\"\"

    def __init__(self, tanks):
        self.tanks = tanks

    def projected_burn(self, gravity_mass):
        return gravity_mass * 0.013


def rebalance_cryo_tanks(tanks, target_ratio):
    \"\"\"Move cryo between tanks until port/starboard ratio hits the target.\"\"\"
    total = sum(t.level for t in tanks)
    for t in tanks:
        t.level = total * target_ratio / len(tanks)
    return tanks
"""),
        "astrolabe/fleet/registry.py": _mod(
            "Vessel registry.",
            """
VESSELS = {}

def register_vessel(name, vessel):
    VESSELS[name] = vessel
"""),
        # comms ------------------------------------------------------------
        "astrolabe/comms/__init__.py": _mod("Comms package.", ""),
        "astrolabe/comms/dispatch.py": _mod(
            "Distress call routing.",
            """
from astrolabe.crew.manifest import CryoManifest


class DistressRouter:
    \"\"\"Routes incoming distress calls to the duty officer.\"\"\"

    def route(self, call, manifest: CryoManifest):
        officer = manifest.duty_officer()
        return (officer, call.priority)
"""),
        "astrolabe/comms/array.py": _mod(
            "Hailing array beam alignment.",
            """
class BeamAligner:
    \"\"\"Steers the phased hailing array.\"\"\"

    def tune_hailing_array(self, alien_signal):
        \"\"\"Lock the array onto an unknown signal by sweeping sub-bands.\"\"\"
        for band in alien_signal.subbands:
            if band.snr() > 0.5:
                return band
        return None
"""),
        # crew -------------------------------------------------------------
        "astrolabe/crew/__init__.py": _mod("Crew package.", ""),
        "astrolabe/crew/manifest.py": _mod(
            "Crew manifest and cryosleep tracking.",
            """
class CryoManifest:
    \"\"\"Tracks which crew members are in cryosleep.\"\"\"

    def __init__(self):
        self._sleepers = {}

    def freeze(self, member, wake_tick):
        self._sleepers[member] = wake_tick

    def thaw(self, member):
        self._sleepers.pop(member, None)

    def in_cryo(self, member):
        return member in self._sleepers

    def duty_officer(self):
        return "officer-on-deck"
"""),
        "astrolabe/crew/gravity.py": _mod(
            "Habitat drum spin control.",
            """
class GravityDrum:
    \"\"\"Spins the crew habitat drum to simulate gravity.\"\"\"

    def spin_up(self, target_rpm, ramp_seconds):
        \"\"\"Ramp drum rotation to target rpm over ramp_seconds.\"\"\"
        return (target_rpm, ramp_seconds)

    def spin_down(self):
        return self.spin_up(0, 60)
"""),
        # cargo ------------------------------------------------------------
        "astrolabe/cargo/__init__.py": _mod("Cargo package.", ""),
        "astrolabe/cargo/bulkhead.py": _mod(
            "Bulkhead sealing after breach.",
            """
def seal_bulkhead(bay, breach_sector):
    \"\"\"Seal a breached bulkhead in the cargo bay.\"\"\"
    bay.depressurize(breach_sector)
    return bay.lockdown(breach_sector)
"""),
        "astrolabe/cargo/limits.py": _mod(
            "Cargo mass limit checks.",
            """
def check_mass_limit(manifest, hull_rating):
    \"\"\"Reject manifests whose total mass exceeds the hull rating.\"\"\"
    return manifest.total_mass() <= hull_rating
"""),
        # reactor ----------------------------------------------------------
        "astrolabe/reactor/__init__.py": _mod("Reactor package.", ""),
        "astrolabe/reactor/throttle.py": _mod(
            "Reactor throttling.",
            """
def emergency_brake(reactor, fraction):
    \"\"\"Dump reactor output during emergency braking.\"\"\"
    reactor.output *= max(0.0, 1.0 - fraction)
    return reactor.output
"""),
        "astrolabe/reactor/containment.py": _mod(
            "Antimatter containment field.",
            """
class ContainmentField:
    def integrity(self):
        return 1.0
"""),
    }
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text.lstrip(), encoding="utf-8")

    # Extra filler modules so the repo has realistic scale (graph leaves).
    for pkg in ("nav", "fleet", "comms", "crew", "cargo", "reactor"):
        for i in range(1, 9):
            rel = f"astrolabe/{pkg}/util_{i:02d}.py"
            p = root / rel
            if not p.exists():
                p.write_text(
                    f'"""Auxiliary {pkg} helper {i}."""\n\n\n'
                    f"def helper_{pkg}_{i}(payload):\n"
                    f"    return payload\n",
                    encoding="utf-8",
                )

    gold = {
        "q1_slingshot": ["nav/plotter.py", "OrbitWeaver", "plot_slingshot_course"],
        "q2_cryo": ["fuel.py", "rebalance_cryo_tanks", "FuelSipper"],
        "q3_distress": ["dispatch.py", "DistressRouter"],
        "q4_bulkhead": ["bulkhead.py", "seal_bulkhead"],
        "q5_drum": ["gravity.py", "GravityDrum", "spin_up"],
        "q6_hailing": ["array.py", "tune_hailing_array", "BeamAligner"],
        "q7_brake": ["throttle.py", "emergency_brake"],
        "q8_cryosleep": ["manifest.py", "CryoManifest", "in_cryo"],
        "q9_eta": ["eta.py", "estimate_arrival"],
        "q10_mass": ["limits.py", "check_mass_limit"],
    }
    return gold


QUESTIONS = {
    "q1_slingshot": "How does the navigation computer plot a slingshot course around a moon?",
    "q2_cryo": "Where exactly is cryo fuel rebalanced between tanks?",
    "q3_distress": "Which module routes incoming distress calls to the duty officer?",
    "q4_bulkhead": "How does the cargo bay seal a breached bulkhead?",
    "q5_drum": "What controls the spin rate of the crew habitat drum, and how is it ramped?",
    "q6_hailing": "How is the hailing array tuned to lock onto an alien signal?",
    "q7_brake": "Where does reactor output get dumped during emergency braking?",
    "q8_cryosleep": "How does the crew manifest track who is in cryosleep?",
    "q9_eta": "Which function estimates arrival time after a course correction?",
    "q10_mass": "How are cargo manifests checked against the hull mass rating?",
}


CITE_RE = re.compile(r"`[^`]+`|\b[A-Za-z_][A-Za-z0-9_]*\([^)]*\)|\b[\w./\\-]+\.py\b")
BUILTIN_IGNORE = {"print", "len", "str", "int", "float", "open", "range", "sum",
                  "max", "min", "abs", "list", "dict", "set", "type", "round"}


def make_grounding(skels: dict[str, dict]) -> callable:
    """Build a grounding scorer against the AST skeletons of the repo.

    Returns f(text) -> fraction of cited symbols/paths that actually exist.
    """
    ast_symbols: set[str] = set()
    for s in skels.values():
        for fn in s.get("functions", []):
            ast_symbols.add(fn.get("name", ""))
        for c in s.get("classes", []):
            ast_symbols.add(c.get("name", ""))
            for m in c.get("methods", []):
                ast_symbols.add(m.get("name", ""))
    ast_paths = set(skels.keys())
    ast_basenames = {p.split("/")[-1] for p in ast_paths}

    def grounding(text: str) -> float:
        cited: list[str] = []
        verified = 0
        for m in CITE_RE.finditer(text):
            tok = m.group(0).strip("`")
            if tok.endswith(")"):
                name = tok.split("(")[0].split(".")[-1].split("\\")[-1]
                if len(name) < 3 or name in BUILTIN_IGNORE:
                    continue
                cited.append(name)
                if name in ast_symbols:
                    verified += 1
            elif tok.endswith(".py"):
                base = tok.split("/")[-1].split("\\")[-1]
                cited.append(base)
                if base in ast_basenames:
                    verified += 1
            else:
                inner = tok.split(".")[-1]
                if len(inner) >= 3 and inner not in BUILTIN_IGNORE and not inner[0].isdigit():
                    cited.append(inner)
                    if inner in ast_symbols or any(
                        tok in p or tok.split(".")[0] + ".py" in ast_basenames for p in ast_paths
                    ):
                        verified += 1
        return verified / len(cited) if cited else 1.0

    return grounding


# ---------------------------------------------------------------------------
# C. latency helpers
# ---------------------------------------------------------------------------

def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round(q * (len(s) - 1)))))
    return s[k]


def run_latency(router: CodeloreRouter, label: str, n: int = 100) -> dict:
    probes = [
        "how does slingshot plotting handle fuel projection",
        "where is the duty officer chosen for distress calls",
        "spin rate of the habitat drum ramp profile",
        "cargo breach seal procedure and depressurization",
        "antimatter containment field integrity check",
        "cryosleep roster thaw scheduling",
        "hailing beam subband sweep lock threshold",
        "arrival estimate after midcourse correction burn",
        "registry of active vessels and names",
        "hull rating versus total cargo mass",
    ]
    times: list[float] = []
    for i in range(n):
        q = probes[i % len(probes)] + f" #{i}"  # defeat any caching
        t0 = time.perf_counter()
        router.rank(q)
        times.append((time.perf_counter() - t0) * 1000)
    out = {
        "n": n,
        "p50_ms": round(pct(times, 0.50), 2),
        "p95_ms": round(pct(times, 0.95), 2),
        "p99_ms": round(pct(times, 0.99), 2),
        "mean_ms": round(statistics.fmean(times), 2),
    }
    print(f"  {label}: p50={out['p50_ms']}ms p95={out['p95_ms']}ms "
          f"p99={out['p99_ms']}ms mean={out['mean_ms']}ms (n={n})")
    return out


def main() -> int:
    import tempfile
    client = OllamaClient()
    live = client.healthy()
    print(f"ollama: {'up' if live else 'DOWN (latency/patch sections only)'}")

    # ------------------------------------------------------------------ A
    section("A. synthetic repo")
    ws = Path(tempfile.mkdtemp(prefix="codelore_astrolabe_"))
    gold = build_synth(ws)
    n_files = len(list(ws.rglob("*.py")))
    total_chars = sum(p.stat().st_size for p in ws.rglob("*.py"))
    print(f"  astrolabe: {n_files} files, {total_chars} chars "
          f"(~{total_chars//4} tokens) - ZERO decoder prior possible")
    RESULTS["synth"] = {"files": n_files, "chars": total_chars}

    # ------------------------------------------------------------------ B
    section("B. cold-start throughput")
    router = CodeloreRouter(ws)
    client = router.client
    print(f"  models in use: decoder={router.decoder_model} | "
          f"encoder={os.environ.get('CODELORE_ENCODER_MODEL', 'qwen3:0.6b')} | "
          f"embed={os.environ.get('CODELORE_EMBED_MODEL', 'auto-detect')}")
    print("  (override any of them via CODELORE_DECODER_MODEL / "
          "CODELORE_ENCODER_MODEL / CODELORE_EMBED_MODEL)")
    RESULTS["models"] = {
        "decoder": router.decoder_model,
        "encoder": os.environ.get("CODELORE_ENCODER_MODEL", "qwen3:0.6b"),
        "embed": os.environ.get("CODELORE_EMBED_MODEL", "auto-detect"),
    }
    t0 = time.perf_counter()
    rep = router.ast.scan()
    scan_s = time.perf_counter() - t0
    print(f"  AST scan: {rep.parsed} parsed in {scan_s:.2f}s "
          f"({rep.parsed/max(scan_s,1e-9):.0f} files/s)")
    RESULTS["cold_start"] = {"ast_scan_s": round(scan_s, 2), "files": rep.parsed}

    skels = router.ast.all_skeletons()

    if live:
        t0 = time.perf_counter()
        sem = router.semantic.process(verbose=False)
        sem_s = time.perf_counter() - t0
        print(f"  semantic: {sem.generated} summaries in {sem_s:.1f}s "
              f"({sem_s/max(sem.generated,1):.2f}s/file)")
        RESULTS["cold_start"]["semantic_s"] = round(sem_s, 1)
        RESULTS["cold_start"]["semantic_per_file_s"] = round(sem_s / max(sem.generated, 1), 2)
        skels = router.ast.all_skeletons()  # refresh to pick up summaries

    # compression ratio
    skel_chars = sum(
        len(str(s.get("functions", []))) + len(str(s.get("classes", [])))
        + len(str(s.get("imports", []))) for s in skels.values()
    )
    sem_data = router.semantic.all_semantics() if hasattr(router.semantic, "all_semantics") else {}
    sem_chars = sum(len(str(v)) for v in sem_data.values()) if sem_data else 0
    sidecar = skel_chars + sem_chars if sem_chars else skel_chars
    ratio = total_chars / max(sidecar, 1)
    print(f"  context compression: {total_chars} raw chars -> "
          f"{sidecar} sidecar chars ({ratio:.1f}x smaller)")
    RESULTS["compression_x"] = round(ratio, 1)

    # ------------------------------------------------------------------ C
    section("C. rank latency")
    lat_hybrid = run_latency(router, "hybrid (lex+embed+graph)")
    embedder_backup, router._embedder = router._embedder, None
    lat_lex = run_latency(router, "lexical+graph only")
    router._embedder = embedder_backup
    RESULTS["latency"] = {"hybrid": lat_hybrid, "lexical": lat_lex}

    # PageRank microbench on the sqlalchemy graph (255 files) if cache exists
    sa_src = os.environ.get("SQLALCHEMY_SRC")
    sa_cache = Path(sa_src) if sa_src else None
    if sa_cache and sa_cache.is_dir():
        from codelore.ast_engine import ASTEngine
        sa_ast = ASTEngine(sa_cache)
        sk = sa_ast.all_skeletons()
        if sk:
            micro = CodeloreRouter(sa_cache)
            t0 = time.perf_counter()
            for _ in range(20):
                g = micro._build_import_graph(sk)
            build_ms = (time.perf_counter() - t0) / 20 * 1000
            dense_base = dict.fromkeys(sk, 1.0)
            t0 = time.perf_counter()
            for _ in range(20):
                micro._pagerank(g, dense_base)
            pr_ms = (time.perf_counter() - t0) / 20 * 1000
            edges = sum(len(v) for v in g.values())
            print(f"  PageRank microbench (sqlalchemy: {len(sk)} files, {edges} edges): "
                  f"graph build={build_ms:.2f}ms, pagerank={pr_ms:.2f}ms, "
                  f"total graph signal ~{build_ms+pr_ms:.2f}ms")
            RESULTS["pagerank_micro"] = {
                "files": len(sk), "edges": edges,
                "build_ms": round(build_ms, 2), "pagerank_ms": round(pr_ms, 2),
            }
        else:
            print("  (sqlalchemy cache empty - run benchmarks first)")

    # ------------------------------------------------------------------ D
    section("D. pathological queries")
    patho = {
        "empty": "",
        "stop_words_only": "the can to in of a",
        "1000_char": "how does the reactor " + "flux capacitor " * 60,
        "unicode": "What about na\u00efve caf\u00e9 \u00fcber-resonance in the \u4e2d\u6587 module?",
        "control_chars": "where\x00is\x07the\x1b dispatcher",
        "markers_in_query": "explain <<<<<<< SEARCH ======= >>>>>>> REPLACE in plotter",
    }
    patho_ok = 0
    for name, q in patho.items():
        try:
            ranked = router.rank(q) if q else router.rank("")
            top = ranked[0].path if ranked else "(none)"
            print(f"  {name:18s}: ok (top={top})")
            patho_ok += 1
        except Exception as exc:
            print(f"  {name:18s}: FAIL {type(exc).__name__}: {exc}")
    RESULTS["pathological"] = {"ok": patho_ok, "total": len(patho)}

    # ------------------------------------------------------------------ E
    section("E. patch stress")

    def fresh_ws(n_files: int = 40) -> tuple[Path, list[str]]:
        r = Path(tempfile.mkdtemp(prefix="codelore_pstress_"))
        names = []
        for i in range(n_files):
            rel = f"mod_{i:03d}.py"
            (r / rel).write_text(
                f"def func_{i}(x):\n    return x * {i}\n\n\nvalue_{i} = {i}\n",
                encoding="utf-8",
            )
            names.append(rel)
        return r, names

    def mk(rel: str, pairs: list[tuple[str, str]]) -> FilePatch:
        return FilePatch(relpath=rel, hunks=[Hunk(search=s, replace=rp) for s, rp in pairs])

    # E1: 100 exact patches across 40 files
    r1, names = fresh_ws()
    patches = []
    for i in range(100):
        idx = i % 40
        patches.append(mk(names[idx], [(f"def func_{idx}(x):", f"def func_{idx}_v{i}(x):")]))
    t0 = time.perf_counter()
    res1 = apply_patch(r1, patches)
    exact_ms = (time.perf_counter() - t0) * 1000
    applied_files = len(getattr(res1, "applied", []))
    ok1 = getattr(res1, "ok", False) and applied_files == 40
    print(f"  exact 100 hunks/40 files: ok={ok1} files_written={applied_files} in {exact_ms:.0f}ms")

    # E2: whitespace-drifted search
    r2, names2 = fresh_ws()
    patches = [mk(names2[i], [(f"def func_{i}(x):   ", f"def func_{i}(x):")]) for i in range(40)]
    res2 = apply_patch(r2, patches)
    print(f"  whitespace-drifted 40 hunks: ok={res2.ok}")

    # E3: single-char typo (off-by-one multiplier) -> fuzzy accept or safe reject
    r3, names3 = fresh_ws()
    patches = [mk(names3[i], [(f"    return x * {(i + 1) % 40}  # oops",
                               f"    return x * {i}  # corrected")]) for i in range(40)]
    res3 = apply_patch(r3, patches)
    fuzzy_count = len(getattr(res3, "applied", []))
    print(f"  typo'd search 40 hunks: fuzzy-accepted={fuzzy_count} rejected={40 - fuzzy_count}")

    # E4: total garbage must 100% reject, ZERO writes
    r4, names4 = fresh_ws()
    before4 = {n: (r4 / n).read_text() for n in names4}
    patches = [mk(names4[i], [("xylophone quasar nothing whatsoever here", "bad()")]) for i in range(40)]
    res4 = apply_patch(r4, patches)
    unchanged4 = all((r4 / n).read_text() == before4[n] for n in names4)
    all_rej4 = not res4.ok
    print(f"  garbage 40 hunks: all_rejected={all_rej4} zero_writes={unchanged4}")

    # E5: path escapes must reject
    r5, _ = fresh_ws()
    patches = [mk("../evil.py", [("", "bad")]), mk("sub/../../evil2.py", [("", "bad")])]
    res5 = apply_patch(r5, patches)
    no_escape_file = not (r5.parent / "evil.py").exists()
    print(f"  path-escape 2 patches: rejected={not res5.ok} no_escape_file={no_escape_file}")

    # E6: atomicity - one bad hunk in multi-file set -> nothing writes
    r6, names6 = fresh_ws(5)
    before6 = {n: (r6 / n).read_text() for n in names6}
    patches = [mk(n, [(f"value_{i} = {i}", f"value_{i} = {i + 100}")]) for i, n in enumerate(names6)]
    patches[2].hunks.append(Hunk(search="GARBAGE_THAT_CANNOT_MATCH", replace="x"))
    res6 = apply_patch(r6, patches)
    untouched6 = all((r6 / n).read_text() == before6[n] for n in names6)
    print(f"  atomicity 5-file set w/ 1 bad hunk: rejected={not res6.ok} all_untouched={untouched6}")

    # E7: create new files
    r7, _ = fresh_ws()
    patches = [FilePatch(relpath=f"new_{i}.py", hunks=[Hunk(search="", replace=f"N{i} = {i}")])
               for i in range(20)]
    apply_patch(r7, patches)
    created = sum(1 for i in range(20) if (r7 / f"new_{i}.py").exists())
    print(f"  create 20 new files: created={created}/20")

    # E8: throughput - 200 hunks against one 500-line file
    r8 = Path(tempfile.mkdtemp(prefix="codelore_pthrough_"))
    big = "\n".join(f"val_{i:04d} = {i}" for i in range(500)) + "\n"
    (r8 / "big.py").write_text(big, encoding="utf-8")
    patches = [FilePatch(relpath="big.py", hunks=[
        Hunk(search=f"val_{i:04d} = {i}", replace=f"val_{i:04d} = {i * 10}") for i in range(200)])]
    t0 = time.perf_counter()
    res8 = apply_patch(r8, patches)
    tp_ms = (time.perf_counter() - t0) * 1000
    hps = int(200 / max(tp_ms / 1000, 1e-9))
    print(f"  throughput: 200 exact hunks in {tp_ms:.0f}ms -> {hps} hunks/s, ok={res8.ok}")

    RESULTS["patch_stress"] = {
        "exact_100": {"ok": bool(ok1), "ms": round(exact_ms), "files_written": applied_files},
        "whitespace_drift_ok": bool(res2.ok),
        "typo_fuzzy_accepted": fuzzy_count, "typo_rejected": 40 - fuzzy_count,
        "garbage_all_rejected": bool(all_rej4 and unchanged4),
        "path_escape_rejected": bool((not res5.ok) and no_escape_file),
        "atomic_on_bad_hunk": bool((not res6.ok) and untouched6),
        "created_files": created,
        "throughput_hunks_per_s": hps,
    }

    # ------------------------------------------------------------------ F
    if not live:
        print("\n(no Ollama - skipping E2E shootout)")
    else:
        section("F. E2E shootout on UNSEEN repo (codelore vs baseline)")
        gold_hits = {"codelore": 0, "baseline": 0}
        ground = {"codelore": [], "baseline": []}
        toks = {"codelore": 0, "baseline": 0}

        # baseline: paste first 6 alphabetical .py files
        all_py = sorted(ws.rglob("*.py"))
        blob = "\n\n".join(
            f"# === {p.relative_to(ws)} ===\n{p.read_text(encoding='utf-8')}" for p in all_py[:6]
        )
        baseline_names = [p.name for p in all_py[:6]]
        print(f"  baseline pastes: {baseline_names} ({len(blob)} chars)")

        grounding = make_grounding(skels)

        for qid, q in QUESTIONS.items():
            markers = gold[qid]
            # codelore
            ans = router.answer(q, record_history=False)
            text_c = ans.text
            hit_c = sum(1 for m in markers if m in text_c)
            g_c = grounding(text_c)
            gold_hits["codelore"] += hit_c
            ground["codelore"].append(g_c)
            toks["codelore"] += ans.prompt_length // 4
            # baseline
            bp = (f"You are a code assistant. Answer using ONLY this code:\n\n{blob}\n\n"
                  f"Question: {q}")
            br = client.generate(prompt=bp, model=router.decoder_model,
                                 temperature=0.2, num_predict=768, timeout=600)
            text_b = br.text
            hit_b = sum(1 for m in markers if m in text_b)
            g_b = grounding(text_b)
            gold_hits["baseline"] += hit_b
            ground["baseline"].append(g_b)
            toks["baseline"] += len(bp) // 4
            print(f"  {qid:14s} codelore gold={hit_c}/{len(markers)} gnd={g_c:.2f} "
                  f"| baseline gold={hit_b}/{len(markers)} gnd={g_b:.2f}")

        total_marks = sum(len(v) for v in gold.values())
        avg_g = {k: statistics.fmean(v) for k, v in ground.items()}
        print(f"\n  UNSEEN-REPO TOTALS (n=10 questions, {total_marks} markers):")
        print(f"  codelore: gold={gold_hits['codelore']}/{total_marks} "
              f"grounding={avg_g['codelore']:.2f} prompt_tokens~{toks['codelore']}")
        print(f"  baseline: gold={gold_hits['baseline']}/{total_marks} "
              f"grounding={avg_g['baseline']:.2f} prompt_tokens~{toks['baseline']}")
        RESULTS["unseen_shootout"] = {
            "gold": gold_hits, "gold_total": total_marks,
            "grounding_avg": {k: round(v, 3) for k, v in avg_g.items()},
            "prompt_tokens_approx": toks,
        }

    out_path = OUT_DIR / "stress_results.json"
    out_path.write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
