"""Query-focused, token-budgeted context packing (Repomix-style, AST-ranked).

Unlike static repo packers that dump every file verbatim, ``pack_workspace``
uses codelore's AST sidecar, hybrid BM25F + PageRank ranking, and AST-boundary
chunking to fit the most relevant code + repo map inside an exact token budget.

Formats:
  * ``xml``  -- Claude/LLM-native XML envelope (default)
  * ``md``   -- Clean Markdown with language-tagged fenced blocks
  * ``json`` -- Structured JSON payload for scripts & pipelines

Pure standard library + codelore core (no network or LLM required).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .diagnostics import redact_secrets
from .router import CodeloreRouter, RankedFile
from .vault import load_vault

CHARS_PER_TOKEN = 4

_LANG_FENCE: dict[str, str] = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "go": "go",
    "rust": "rust",
    "java": "java",
    "kotlin": "kotlin",
    "c": "c",
    "cpp": "cpp",
    "csharp": "csharp",
    "ruby": "ruby",
    "lua": "lua",
    "php": "php",
    "swift": "swift",
    "shell": "bash",
    "sql": "sql",
    "json": "json",
}


@dataclass
class PackResult:
    """Rendered context pack plus compression telemetry."""

    content: str
    fmt: str
    workspace: str
    query: str
    files_included: list[str] = field(default_factory=list)
    total_workspace_files: int = 0
    total_workspace_chars: int = 0
    packed_chars: int = 0
    secrets_redacted: int = 0

    @property
    def estimated_tokens(self) -> int:
        return max(1, self.packed_chars // CHARS_PER_TOKEN)

    @property
    def workspace_tokens(self) -> int:
        return max(1, self.total_workspace_chars // CHARS_PER_TOKEN)

    @property
    def compression_ratio(self) -> float:
        return self.total_workspace_chars / max(self.packed_chars, 1)


def _fence_lang(skeleton: dict[str, Any]) -> str:
    lang = str(skeleton.get("language") or "python")
    return _LANG_FENCE.get(lang, "")


def _select_source_excerpt(
    router: CodeloreRouter,
    rf: RankedFile,
    q_tokens: list[str],
    char_budget: int,
) -> str:
    src_path = router.ast.workspace / rf.path
    try:
        raw = src_path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
    except OSError:
        return ""
    if not raw:
        return ""
    if len(raw) <= char_budget:
        return raw
    return router._relevant_chunks(raw, q_tokens, char_budget, skeleton=rf.skeleton)


def pack_workspace(
    workspace: str | Path,
    *,
    query: str = "",
    budget_tokens: int = 12_000,
    max_files: int = 10,
    fmt: str = "xml",
    include_map: bool = True,
    rescan: bool = True,
    redact: bool = True,
) -> PackResult:
    """Build a token-budgeted context pack for ``workspace``.

    Args:
        workspace: Path to the repository root.
        query: Optional focus query; when empty, ranks files by structural
            PageRank centrality so the most important modules come first.
        budget_tokens: Target token ceiling (~4 chars/token).
        max_files: Maximum number of full/chunked files to embed.
        fmt: Output format (``"xml"``, ``"md"``, or ``"json"``).
        include_map: Include the PageRank-prioritized project symbol map.
        rescan: Ensure the AST cache is fresh before packing.
    """
    fmt_low = fmt.strip().lower()
    if fmt_low not in ("xml", "md", "json"):
        raise ValueError(f"unsupported pack format {fmt!r}; expected 'xml', 'md', or 'json'")

    ws_path = Path(workspace).resolve()
    has_embed_cache = (ws_path / ".codelore_cache" / "embeddings.json").is_file()
    router = CodeloreRouter(ws_path, enable_embeddings=has_embed_cache)
    if rescan or not router.ast.all_skeletons():
        router.ast.scan()

    skeletons = router.ast.all_skeletons()
    total_files = len(skeletons)
    total_chars = 0
    for rel in skeletons:
        p = router.ast.workspace / rel
        try:
            total_chars += p.stat().st_size
        except OSError:
            continue

    budget_chars = max(1200, int(budget_tokens) * CHARS_PER_TOKEN)

    if query.strip():
        ranked = router.top_relevant(query, max_files=max_files)
        q_tokens = router._query_tokens(query, project_name=router.ast.workspace.name.lower() or None)
    else:
        # No query: rank by global import+reference PageRank centrality.
        graph_scores = router._graph_scores(skeletons, dict.fromkeys(skeletons, 1.0))
        ranked = []
        for rel, skel in skeletons.items():
            if skel.get("parse_error"):
                continue
            g = graph_scores.get(rel, 0.0)
            sem = skel.get("semantic")
            ranked.append(
                RankedFile(
                    path=rel,
                    score=g,
                    matches=["pagerank"] if g > 0 else [],
                    skeleton=skel,
                    semantic=sem if isinstance(sem, dict) else {},
                    graph_score=g if graph_scores else None,
                )
            )
        ranked.sort(key=lambda r: (-r.score, r.path))
        ranked = ranked[:max_files]
        q_tokens = []

    map_text = ""
    if include_map:
        map_budget = min(4000, budget_chars // 4)
        map_text = router._project_map(
            ranked_order=[r.path for r in ranked],
            budget_chars=map_budget,
        )

    remaining_chars = max(800, budget_chars - len(map_text) - 600)
    vault_notes: dict[str, str] = load_vault(router.ast.workspace).get("notes") or {}
    entries: list[dict[str, Any]] = []
    used_chars = 0
    total_redacted = 0
    n_target = max(1, len(ranked))

    for idx, rf in enumerate(ranked):
        left = remaining_chars - used_chars
        if left < 300:
            break
        # Give top-ranked files a larger share of the remaining budget.
        slots_left = max(1, n_target - idx)
        fair_share = left // slots_left
        per_file_budget = min(left, max(1200, int(fair_share * 1.4)))
        excerpt = _select_source_excerpt(router, rf, q_tokens, per_file_budget)
        if not excerpt:
            continue
        if redact:
            excerpt, n_red = redact_secrets(excerpt)
            total_redacted += n_red
        sem_summary = str(rf.semantic.get("summary") or "") if rf.semantic else ""
        lore_note = str(vault_notes.get(rf.path) or "").strip()
        entries.append(
            {
                "path": rf.path,
                "language": str(rf.skeleton.get("language") or "python"),
                "score": round(rf.score, 4),
                "matches": list(rf.matches[:8]),
                "summary": sem_summary,
                "lore_note": lore_note,
                "content": excerpt,
            }
        )
        used_chars += len(excerpt) + len(sem_summary) + len(lore_note) + 120

    files_included = [e["path"] for e in entries]

    if fmt_low == "json":
        payload = {
            "workspace": str(router.ast.workspace),
            "query": query,
            "total_workspace_files": total_files,
            "total_workspace_chars": total_chars,
            "secrets_redacted": total_redacted,
            "project_map": map_text,
            "files": entries,
        }
        rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    elif fmt_low == "md":
        parts = [
            f"# Codelore Context Pack ({router.ast.workspace.name})",
            f"- Query: `{query or '(structural overview)'}`",
            f"- Files: {len(entries)} / {total_files} indexed",
            "",
        ]
        if map_text:
            parts.extend(["## Project Map", "```text", map_text, "```", ""])
        for e in entries:
            fence = _LANG_FENCE.get(e["language"], "")
            parts.append(f"## `{e['path']}` (score={e['score']})")
            if e["summary"]:
                parts.append(f"> {e['summary']}\n")
            if e["lore_note"]:
                parts.append(f"> **Lore note:** {e['lore_note']}\n")
            parts.append(f"```{fence}\n{e['content']}\n```\n")
        rendered = "\n".join(parts)
    else:
        parts = [
            f'<codelore_pack workspace="{router.ast.workspace.name}" '
            f'files="{len(entries)}/{total_files}">',
        ]
        if query:
            parts.append(f"<query>{query}</query>")
        if map_text:
            parts.append(f"<project_map>\n{map_text}\n</project_map>")
        parts.append("<files>")
        for e in entries:
            parts.append(
                f'<file path="{e["path"]}" language="{e["language"]}" score="{e["score"]}">'
            )
            if e["summary"]:
                parts.append(f"<summary>{e['summary']}</summary>")
            if e["lore_note"]:
                parts.append(f"<lore_note>{e['lore_note']}</lore_note>")
            parts.append(f"<source>\n{e['content']}\n</source>")
            parts.append("</file>")
        parts.append("</files>")
        parts.append("</codelore_pack>")
        rendered = "\n".join(parts)

    return PackResult(
        content=rendered,
        fmt=fmt_low,
        workspace=str(router.ast.workspace),
        query=query,
        files_included=files_included,
        total_workspace_files=total_files,
        total_workspace_chars=total_chars,
        packed_chars=len(rendered),
        secrets_redacted=total_redacted,
    )
