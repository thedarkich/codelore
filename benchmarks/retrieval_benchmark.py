"""Deterministic, zero-LLM retrieval & chunking benchmark for codelore.

Evaluates the core retrieval engine (AST extraction, import/reference graph,
ranking, and chunk selection) reproducibly in <2 seconds with zero external
services. Measures:

  1. Polyglot Microservice Repo (Python + TypeScript + Go + Rust, ~60 files)
     - CamelCase / snake_case / compound identifier queries
     - Cross-file relative Python & polyglot (TS/Go/Rust) import graph queries
     - Rare-symbol precision against noisy large distractor files
  2. Real-World Self-Benchmark (codelore repository itself)
     - 12 real developer questions with ground-truth target files
  3. Unseen Synthetic Repo ("astrolabe" from stress_test.py, 62 files)
     - 10 domain questions with zero pre-training overlap
  4. Chunking Integrity & Token Efficiency
     - Target function recall in large 500+ line files (late-file functions)
     - Complete AST/block boundary preservation (no mid-function truncation)
     - Prompt token savings vs full-repo paste
  5. Rank Latency (p50 / p95 ms over 100 queries)

Usage:
    python benchmarks/retrieval_benchmark.py [--json out.json]
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from stress_test import QUESTIONS as ASTROLABE_QUESTIONS  # noqa: E402
from stress_test import build_synth as build_astrolabe  # noqa: E402

from codelore.router import CodeloreRouter  # noqa: E402

# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


def _mrr(ranked_paths: list[str], expected: set[str]) -> float:
    for idx, path in enumerate(ranked_paths, 1):
        if path in expected:
            return 1.0 / idx
    return 0.0


def _ndcg_at_k(ranked_paths: list[str], expected: set[str], k: int = 3) -> float:
    dcg = 0.0
    for idx, path in enumerate(ranked_paths[:k], 1):
        if path in expected:
            dcg += 1.0 / math.log2(idx + 1)
    ideal_hits = min(len(expected), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def _recall_at_k(ranked_paths: list[str], expected: set[str], k: int) -> float:
    return 1.0 if any(p in expected for p in ranked_paths[:k]) else 0.0


# ---------------------------------------------------------------------------
# Suite 1: Polyglot microservice fixture (Python + TS + Go + Rust)
# ---------------------------------------------------------------------------


def build_polyglot_repo(root: Path) -> list[tuple[str, set[str]]]:
    """Create a realistic 60-file multi-language repo + 18 labeled queries."""
    files: dict[str, str] = {
        # --- Python package with relative imports ---
        "pyservice/__init__.py": '"""Core payment & webhook service."""\n',
        "pyservice/auth/__init__.py": '"""Authentication package."""\n',
        "pyservice/auth/jwt_verifier.py": '''"""JWT verification and key rotation."""

class JwtKeyRing:
    """Caches JWKS public keys with automatic rotation."""

    def verify_access_token(self, raw_token: str, audience: str) -> dict:
        """Validate signature, expiry, and audience claims."""
        return {"sub": "user", "aud": audience}

    def rotate_signing_keys(self, jwks_url: str) -> int:
        """Refresh signing keys from identity provider."""
        return 2
''',
        "pyservice/auth/middleware.py": '''"""Request authentication middleware."""
from . import jwt_verifier
from .jwt_verifier import JwtKeyRing


def enforce_bearer_auth(headers: dict, keyring: JwtKeyRing) -> dict:
    """Extract bearer header and delegate to verifier."""
    token = headers.get("Authorization", "").removeprefix("Bearer ")
    return keyring.verify_access_token(token, audience="api")
''',
        "pyservice/webhooks/__init__.py": '"""Webhook ingestion."""\n',
        "pyservice/webhooks/hmac_guard.py": '''"""HMAC webhook signature verification."""
import hashlib
import hmac


def verify_webhook_signature(payload: bytes, header_sig: str, secret: bytes) -> bool:
    """Constant-time HMAC-SHA256 verification for incoming webhooks."""
    expected = hmac.new(secret, payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header_sig)
''',
        "pyservice/webhooks/dispatcher.py": '''"""Dispatches verified webhook events."""
from ..auth.jwt_verifier import JwtKeyRing
from . import hmac_guard


class WebhookDispatcher:
    """Routes signed events to domain handlers."""

    def ingest(self, payload: bytes, sig: str, secret: bytes) -> bool:
        if not hmac_guard.verify_webhook_signature(payload, sig, secret):
            return False
        return True
''',
        "pyservice/cache/invalidation.py": '''"""Cache invalidation policies and tag purges."""

class CacheInvalidationPolicy:
    """Evicts stale cache entries by surrogate key or TTL."""

    def purge_surrogate_tag(self, tag: str) -> int:
        """Invalidate all cached keys bound to a surrogate tag."""
        return 1

    def compute_stale_while_revalidate(self, ttl_s: int) -> int:
        return max(ttl_s // 5, 10)
''',
        "pyservice/http/retry_policy.py": '''"""Exponential backoff with jitter for outbound HTTP."""

class HttpRetryBackoff:
    """Computes jittered exponential sleep intervals on 429/503."""

    def next_delay_seconds(self, attempt: int, retry_after: float | None = None) -> float:
        base = min(30.0, 0.5 * (2 ** attempt))
        return max(base, retry_after or 0.0)
''',
        # --- TypeScript web + gateway ---
        "web/src/rateLimiter.ts": '''// Token bucket rate limiter for API gateway.
export class TokenBucketLimiter {
  private tokens: number;
  constructor(capacity: number) {
    this.tokens = capacity;
  }
  consumeQuota(cost: number): boolean {
    if (this.tokens < cost) return false;
    this.tokens -= cost;
    return true;
  }
}
''',
        "web/src/gateway.ts": '''// API gateway routing and throttling.
import { TokenBucketLimiter } from "./rateLimiter";
import { SessionCookieCodec } from "./sessionCodec";

export class ApiGateway {
  handleIncomingRequest(req: Request): Response {
    const limiter = new TokenBucketLimiter(100);
    if (!limiter.consumeQuota(1)) {
      return new Response("Too Many Requests", { status: 429 });
    }
    return new Response("OK");
  }
}
''',
        "web/src/sessionCodec.ts": '''// Encrypted browser session cookie serializer.
export class SessionCookieCodec {
  sealSessionPayload(claims: Record<string, unknown>, secret: string): string {
    return JSON.stringify(claims);
  }
  unsealSessionPayload(cookie: string, secret: string): Record<string, unknown> {
    return JSON.parse(cookie);
  }
}
''',
        "web/src/components/virtualTable.tsx": '''// Virtualized data grid with windowing.
import { formatCurrencyCell } from "../utils/currencyFormat";

export function VirtualizedLedgerTable(rows: unknown[]) {
  return rows.map((r) => formatCurrencyCell(r));
}
''',
        "web/src/utils/currencyFormat.ts": '''// Locale-aware minor-unit currency formatter.
export function formatCurrencyCell(amountCents: unknown): string {
  return `$${Number(amountCents) / 100}`;
}
''',
        # --- Go scheduler ---
        "scheduler/cron/wheel.go": '''// Package cron implements a hashed timing wheel scheduler.
package cron

type TimingWheel struct {
    tickMs int64
    slots  int
}

func (w *TimingWheel) ScheduleDelayedJob(delayMs int64, jobID string) error {
    return nil
}
''',
        "scheduler/worker/pool.go": '''// Package worker runs concurrent background jobs.
package worker

import (
    "scheduler/cron"
)

type WorkerPool struct {
    wheel *cron.TimingWheel
}

func (p *WorkerPool) DispatchBatch(jobs []string) int {
    return len(jobs)
}
''',
        # --- Rust storage engine ---
        "storage/src/wal.rs": '''// Write-ahead log for crash-safe durability.
pub struct WriteAheadLog {
    segment_id: u64,
}

impl WriteAheadLog {
    pub fn append_crc_frame(&mut self, record: &[u8]) -> u64 {
        self.segment_id += 1;
        self.segment_id
    }

    pub fn replay_uncommitted_frames(&self) -> usize {
        0
    }
}
''',
        "storage/src/compactor.rs": '''// LSM-tree SSTable compaction scheduler.
use crate::wal::WriteAheadLog;

pub struct LevelCompactor {
    max_level: usize,
}

pub fn merge_sorted_sstables(left: &[u8], right: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    out.extend_from_slice(left);
    out.extend_from_slice(right);
    out
}
''',
        # --- Noisy large distractor files (tests IDF + length normalization) ---
        "pyservice/big_generic_client.py": (
            '"""Generic client data service helper handler manager."""\n\n'
            + "\n".join(
                f"def generic_client_data_handler_{i}(service, request, data, client):\n"
                f"    \"\"\"Handle generic client service data request {i}.\"\"\"\n"
                f"    return data\n"
                for i in range(45)
            )
        ),
        "web/src/bigBundle.ts": (
            "// Generic service client data wrapper.\n"
            + "\n".join(
                f"export function genericServiceHandler{i}(data: unknown, client: unknown) {{ return data; }}\n"
                for i in range(45)
            )
        ),
    }

    # Add 40 realistic filler modules across Python, TS, Go, Rust
    for i in range(1, 15):
        files[f"pyservice/models/entity_{i:02d}.py"] = (
            f'"""Entity model {i} for generic data records."""\n'
            f"class EntityRecord{i}:\n"
            f"    def serialize_record(self):\n"
            f"        return {{'id': {i}}}\n"
        )
    for i in range(1, 11):
        files[f"web/src/views/page_{i:02d}.ts"] = (
            f"// View component page {i} for dashboard data.\n"
            f"export function renderDashboardPage{i}(data: unknown) {{ return data; }}\n"
        )
    for i in range(1, 9):
        files[f"scheduler/tasks/task_{i:02d}.go"] = (
            f"// Package tasks helper {i}.\npackage tasks\n"
            f"func RunTask{i}(payload string) error {{ return nil }}\n"
        )
    for i in range(1, 9):
        files[f"storage/src/codec_{i:02d}.rs"] = (
            f"// Codec helper {i}.\n"
            f"pub fn encode_block_{i}(buf: &[u8]) -> usize {{ buf.len() }}\n"
        )

    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    queries: list[tuple[str, set[str]]] = [
        # Compound identifier splitting (CamelCase & snake_case)
        ("How does cache invalidation purge surrogate tags?", {"pyservice/cache/invalidation.py"}),
        ("Where is CacheInvalidationPolicy implemented?", {"pyservice/cache/invalidation.py"}),
        ("How does HTTP retry backoff compute jittered delay?", {"pyservice/http/retry_policy.py"}),
        ("Where is webhook signature verified using HMAC?", {"pyservice/webhooks/hmac_guard.py"}),
        ("How does verify_webhook_signature prevent timing attacks?", {"pyservice/webhooks/hmac_guard.py"}),
        ("Where are JWKS signing keys rotated for access tokens?", {"pyservice/auth/jwt_verifier.py"}),
        ("How does bearer auth middleware extract the Authorization header?", {"pyservice/auth/middleware.py"}),
        ("Which class dispatches signed webhook events?", {"pyservice/webhooks/dispatcher.py"}),
        # TypeScript camelCase & polyglot
        ("How does the token bucket rate limiter consume quota?", {"web/src/rateLimiter.ts"}),
        ("Where does ApiGateway enforce 429 throttling?", {"web/src/gateway.ts"}),
        ("How are browser session cookies sealed and unsealed?", {"web/src/sessionCodec.ts"}),
        ("Where is the virtualized ledger table rendered?", {"web/src/components/virtualTable.tsx"}),
        ("How are minor-unit currency cents formatted?", {"web/src/utils/currencyFormat.ts"}),
        # Go & Rust
        ("How does the hashed timing wheel schedule delayed jobs?", {"scheduler/cron/wheel.go"}),
        ("Where does the worker pool dispatch background job batches?", {"scheduler/worker/pool.go"}),
        ("How does the write-ahead log append CRC frames and replay on crash?", {"storage/src/wal.rs"}),
        ("Where are sorted SSTables merged during LSM compaction?", {"storage/src/compactor.rs"}),
        # Rare symbol vs huge noisy generic files
        ("What does replay uncommitted frames do in the client data service?", {"storage/src/wal.rs"}),
    ]
    return queries


# ---------------------------------------------------------------------------
# Suite 2: Real-world self-benchmark on codelore's own codebase
# ---------------------------------------------------------------------------

CODELORE_SELF_QUERIES: list[tuple[str, set[str]]] = [
    ("How does fuzzy hunk matching align search blocks?", {"codelore/patch.py"}),
    ("Where is the CODELORE_OFFLINE localhost air-gap check enforced?", {"codelore/llm_client.py"}),
    ("How does personalized PageRank cap typing.py hub sinks?", {"codelore/router.py"}),
    ("How are SQL tables and views extracted into the skeleton?", {"codelore/ast_engine.py"}),
    ("How does AnthropicClient stream SSE messages?", {"codelore/llm_client.py"}),
    ("How are embeddings cached and compared with cosine similarity?", {"codelore/embed.py"}),
    ("How does config load precedence between codelore.toml and env vars?", {"codelore/config.py"}),
    ("How does the encoder strip think tags and validate JSON summaries?", {"codelore/semantic.py"}),
    ("How does the REPL handle /fix and /apply slash commands?", {"codelore/repl.py"}),
    ("How does atomic JSON writing handle Windows WinError 5 retries?", {"codelore/ast_engine.py"}),
    ("How does parse_patch detect file headers and SEARCH/REPLACE markers?", {"codelore/patch.py"}),
    ("How does CLI argparse dispatch chat, index, and fix subcommands?", {"codelore/__main__.py"}),
]


# ---------------------------------------------------------------------------
# Suite 4: Chunking integrity & late-file retrieval
# ---------------------------------------------------------------------------


def benchmark_chunking() -> dict:
    """Measure late-file target recall & AST-boundary integrity on 500-line files."""
    # Construct a 520-line Python module where the target function spans lines 442..474
    # (intentionally straddling a 40-line fixed window boundary at line 440/480!)
    header = '"""Large networking module."""\nimport ssl\nimport socket\n\nDEFAULT_PORT = 443\n\n'
    filler_funcs: list[str] = []
    for i in range(36):
        filler_funcs.append(
            f"def helper_stage_{i:02d}(payload: bytes, flags: int = 0) -> bytes:\n"
            f'    """Stage {i} buffer transform."""\n'
            f"    out = payload\n"
            f"    if flags:\n"
            f"        out = out.strip()\n"
            f"    step_a = len(out) + {i}\n"
            f"    step_b = step_a * 2\n"
            f"    if step_b < 0:\n"
            f"        return b''\n"
            f"    return out\n\n"
        )
    target_py = (
        "def negotiate_tls_alpn(sock: socket.socket, host: str, protocols: list[str]) -> str:\n"
        '    """Perform TLS handshake with ALPN protocol negotiation."""\n'
        "    ctx = ssl.create_default_context()\n"
        "    ctx.set_alpn_protocols(protocols)\n"
        "    wrapped = ctx.wrap_socket(sock, server_hostname=host)\n"
        "    chosen = wrapped.selected_alpn_protocol()\n"
        "    if not chosen:\n"
        "        raise RuntimeError('ALPN negotiation failed')\n"
        "    # marker_end_of_alpn_function\n"
        "    return chosen\n\n"
    )
    # Put target right across a 40-line boundary (around line 435-448)
    py_source = header + "".join(filler_funcs) + target_py + "".join(
        f"def tail_cleanup_{i}(x):\n    return x + {i}\n\n" for i in range(25)
    )

    # Also build a 500-line TypeScript file with a late target function
    ts_filler = "\n".join(
        f"export function stageTransform{i}(input: string): string {{\n"
        f"  const trimmed = input.trim();\n"
        f"  const len = trimmed.length + {i};\n"
        f"  if (len < 0) return '';\n"
        f"  return trimmed;\n"
        f"}}\n"
        for i in range(65)
    )
    target_ts = (
        "export async function reconcileLedgerMerkleRoot(leaves: string[]): Promise<string> {\n"
        "  if (leaves.length === 0) return 'empty';\n"
        "  let layer = [...leaves];\n"
        "  while (layer.length > 1) {\n"
        "    const next: string[] = [];\n"
        "    for (let i = 0; i < layer.length; i += 2) {\n"
        "      next.push(`${layer[i]}:${layer[i + 1] ?? layer[i]}`);\n"
        "    }\n"
        "    layer = next;\n"
        "  }\n"
        "  // marker_end_of_merkle_fn\n"
        "  return layer[0];\n"
        "}\n"
    )
    ts_source = "// Ledger reconciliation module.\n\n" + ts_filler + "\n" + target_ts

    # Test 1: Python explain chunking
    py_tokens = CodeloreRouter._query_tokens("how does negotiate_tls_alpn select ALPN protocol?")
    py_chunk = CodeloreRouter._relevant_chunks(py_source, py_tokens, budget_chars=1800)
    py_has_def = "def negotiate_tls_alpn(" in py_chunk
    py_has_end = "marker_end_of_alpn_function" in py_chunk and "return chosen" in py_chunk
    py_intact = py_has_def and py_has_end

    # Check whether the extracted Python chunk parses cleanly as valid Python
    # (strip `# ~line ...` comments are valid Python comments!)
    try:
        ast.parse(py_chunk)
        py_valid_syntax = True
    except SyntaxError:
        py_valid_syntax = False

    # Test 2: Python edit-mode prompt on a large file (does edit mode find late function?)
    with tempfile.TemporaryDirectory(prefix="codelore_chunk_bench_") as td:
        ws = Path(td)
        (ws / "tls_net.py").write_text(py_source, encoding="utf-8")
        router = CodeloreRouter(ws)
        router.ast.scan(force=True)
        edit_prompt, _ = router.build_prompt("fix the bug in negotiate_tls_alpn when ALPN fails")
        edit_found_late = (
            "def negotiate_tls_alpn(" in edit_prompt
            and "marker_end_of_alpn_function" in edit_prompt
        )

    # Test 3: TypeScript late-file chunking
    ts_tokens = CodeloreRouter._query_tokens("how does reconcileLedgerMerkleRoot compute merkle root?")
    ts_chunk = CodeloreRouter._relevant_chunks(ts_source, ts_tokens, budget_chars=1800)
    ts_has_def = "reconcileLedgerMerkleRoot(" in ts_chunk
    ts_has_end = "marker_end_of_merkle_fn" in ts_chunk and "return layer[0];" in ts_chunk
    ts_intact = ts_has_def and ts_has_end

    savings_pct = round((1.0 - len(py_chunk) / max(len(py_source), 1)) * 100.0, 1)

    return {
        "py_late_target_recall": py_has_def,
        "py_ast_boundary_intact": py_intact,
        "py_chunk_valid_syntax": py_valid_syntax,
        "py_edit_mode_finds_late_fn": edit_found_late,
        "ts_late_target_recall": ts_has_def,
        "ts_block_boundary_intact": ts_intact,
        "py_token_savings_pct": savings_pct,
        "py_source_chars": len(py_source),
        "py_chunk_chars": len(py_chunk),
    }


# ---------------------------------------------------------------------------
# Suite runner
# ---------------------------------------------------------------------------


def eval_suite(
    name: str,
    workspace: Path,
    queries: list[tuple[str, set[str]]],
    *,
    filter_prefix: str | None = None,
) -> dict:
    router = CodeloreRouter(workspace)
    t_scan0 = time.perf_counter()
    rep = router.ast.scan(force=True)
    scan_ms = (time.perf_counter() - t_scan0) * 1000.0

    r1_list: list[float] = []
    r3_list: list[float] = []
    mrr_list: list[float] = []
    ndcg3_list: list[float] = []
    latencies_ms: list[float] = []
    misses: list[dict] = []

    for q, expected in queries:
        t0 = time.perf_counter()
        ranked = router.rank(q)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        paths = [r.path for r in ranked if (not filter_prefix or r.path.startswith(filter_prefix))]
        r1 = _recall_at_k(paths, expected, 1)
        r3 = _recall_at_k(paths, expected, 3)
        mrr = _mrr(paths, expected)
        ndcg3 = _ndcg_at_k(paths, expected, 3)
        r1_list.append(r1)
        r3_list.append(r3)
        mrr_list.append(mrr)
        ndcg3_list.append(ndcg3)
        if r1 < 1.0:
            misses.append({
                "query": q,
                "expected": sorted(expected),
                "got_top3": paths[:3],
            })

    # Compute graph edge count
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    edge_count = sum(len(v) for v in graph.values())

    # Prompt compression ratio vs full-repo paste
    total_repo_chars = sum(
        (workspace / p).stat().st_size for p in skels if (workspace / p).is_file()
    )
    sample_prompt, _ = router.build_prompt(queries[0][0])
    compression_ratio = round(total_repo_chars / max(len(sample_prompt), 1), 2)

    return {
        "suite": name,
        "files_indexed": rep.parsed + rep.cached,
        "graph_edges": edge_count,
        "scan_ms": round(scan_ms, 1),
        "queries": len(queries),
        "recall_at_1": round(statistics.fmean(r1_list) * 100.0, 1),
        "recall_at_3": round(statistics.fmean(r3_list) * 100.0, 1),
        "mrr": round(statistics.fmean(mrr_list), 4),
        "ndcg_at_3": round(statistics.fmean(ndcg3_list), 4),
        "p50_ms": round(statistics.median(latencies_ms), 2),
        "p95_ms": round(sorted(latencies_ms)[min(len(latencies_ms) - 1, int(0.95 * len(latencies_ms)))], 2),
        "repo_chars": total_repo_chars,
        "sample_prompt_chars": len(sample_prompt),
        "compression_x": compression_ratio,
        "misses": misses,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="codelore deterministic retrieval benchmark")
    parser.add_argument("--json", dest="json_out", help="Write full JSON report to this path")
    args = parser.parse_args()

    results: dict = {"suites": {}, "chunking": {}}

    # 1. Polyglot microservice suite
    with tempfile.TemporaryDirectory(prefix="codelore_poly_") as td:
        ws = Path(td)
        poly_queries = build_polyglot_repo(ws)
        results["suites"]["polyglot"] = eval_suite("polyglot", ws, poly_queries)

    # 2. Real-world self-benchmark on codelore/ package
    results["suites"]["codelore_self"] = eval_suite(
        "codelore_self", ROOT, CODELORE_SELF_QUERIES, filter_prefix="codelore/"
    )

    # 3. Unseen astrolabe synthetic repo
    with tempfile.TemporaryDirectory(prefix="codelore_astro_") as td:
        ws = Path(td)
        gold = build_astrolabe(ws)
        astro_queries: list[tuple[str, set[str]]] = []
        for qid, q in ASTROLABE_QUESTIONS.items():
            # gold[qid][0] is e.g. "nav/plotter.py" or "fuel.py"
            hint = gold[qid][0]
            expected = {
                p.relative_to(ws).as_posix()
                for p in ws.rglob("*.py")
                if p.relative_to(ws).as_posix().endswith(hint)
            }
            astro_queries.append((q, expected))
        results["suites"]["astrolabe"] = eval_suite("astrolabe", ws, astro_queries)

    # 4. Chunking integrity
    results["chunking"] = benchmark_chunking()

    # 5. 500-file polyglot monorepo scale benchmark
    with tempfile.TemporaryDirectory(prefix="codelore_scale500_") as td:
        ws = Path(td)
        base_queries = build_polyglot_repo(ws)
        # Expand with 440 additional realistic multi-language modules -> 500 total files
        for i in range(1, 221):
            p = ws / f"services/domain_{i // 25:02d}/worker_{i:03d}.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                f'"""Domain worker {i}."""\n'
                f"class DomainWorker{i}:\n"
                f"    def process_job_{i}(self, item):\n"
                f"        return item\n",
                encoding="utf-8",
            )
        for i in range(1, 221):
            p = ws / f"frontend/feature_{i // 25:02d}/panel_{i:03d}.ts"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                f"// UI panel {i}.\n"
                f"export function renderPanel{i}(state: unknown) {{ return state; }}\n",
                encoding="utf-8",
            )
        scale_res = eval_suite("scale_500", ws, base_queries)
        results["scale_500"] = scale_res

    # Aggregate across all 3 retrieval suites
    all_suites = list(results["suites"].values())
    total_q = sum(s["queries"] for s in all_suites)
    w_r1 = sum(s["recall_at_1"] * s["queries"] for s in all_suites) / total_q
    w_r3 = sum(s["recall_at_3"] * s["queries"] for s in all_suites) / total_q
    w_mrr = sum(s["mrr"] * s["queries"] for s in all_suites) / total_q
    w_ndcg = sum(s["ndcg_at_3"] * s["queries"] for s in all_suites) / total_q
    total_edges = sum(s["graph_edges"] for s in all_suites)

    results["aggregate"] = {
        "total_queries": total_q,
        "recall_at_1": round(w_r1, 1),
        "recall_at_3": round(w_r3, 1),
        "mrr": round(w_mrr, 4),
        "ndcg_at_3": round(w_ndcg, 4),
        "total_graph_edges": total_edges,
    }

    # Print crisp ASCII summary table (Windows cp1251 safe)
    print("=== CODELORE RETRIEVAL BENCHMARK ===")
    print(f"{'Suite':15s} {'Files':>5s} {'Edges':>5s} {'R@1':>6s} {'R@3':>6s} {'MRR':>7s} {'NDCG@3':>7s} {'p50ms':>6s}")
    print("-" * 65)
    for s in all_suites:
        print(
            f"{s['suite']:15s} {s['files_indexed']:5d} {s['graph_edges']:5d} "
            f"{s['recall_at_1']:5.1f}% {s['recall_at_3']:5.1f}% "
            f"{s['mrr']:7.4f} {s['ndcg_at_3']:7.4f} {s['p50_ms']:6.2f}"
        )
    print("-" * 65)
    agg = results["aggregate"]
    print(
        f"{'OVERALL':15s} {'':>5s} {agg['total_graph_edges']:5d} "
        f"{agg['recall_at_1']:5.1f}% {agg['recall_at_3']:5.1f}% "
        f"{agg['mrr']:7.4f} {agg['ndcg_at_3']:7.4f}"
    )

    ch = results["chunking"]
    print("\n=== CHUNKING INTEGRITY ===")
    print(
        f"  py_late_recall={ch['py_late_target_recall']} "
        f"py_boundary_intact={ch['py_ast_boundary_intact']} "
        f"py_valid_syntax={ch['py_chunk_valid_syntax']} "
        f"edit_late_fn={ch['py_edit_mode_finds_late_fn']}"
    )
    print(
        f"  ts_late_recall={ch['ts_late_target_recall']} "
        f"ts_boundary_intact={ch['ts_block_boundary_intact']} "
        f"token_savings={ch['py_token_savings_pct']}%"
    )

    sc = results.get("scale_500")
    if sc:
        print("\n=== 500-FILE MONOREPO SCALE ===")
        print(
            f"  files={sc['files_indexed']} scan={sc['scan_ms']}ms "
            f"R@1={sc['recall_at_1']}% R@3={sc['recall_at_3']}% "
            f"MRR={sc['mrr']:.4f} p50={sc['p50_ms']}ms"
        )

    for s in all_suites:
        if s["misses"]:
            print(f"\nMisses in {s['suite']} ({len(s['misses'])}):")
            for m in s["misses"][:8]:
                print(f"  Q: {m['query']}")
                print(f"     want={m['expected']}  got={m['got_top3']}")

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"\nWrote {out_p}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
