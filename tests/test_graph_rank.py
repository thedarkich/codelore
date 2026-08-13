"""Tests for graph-ranked context (personalized PageRank over the import graph).

Toy package fixture:

    pkg/
      __init__.py
      core.py        # imported by a.py and b.py  -> should gain PageRank mass
      a.py           # imports pkg.core
      b.py           # imports pkg.core
      orphan.py      # imports nothing, imported by nothing

Query tokens hit ``a.py`` only. Expected: ``core.py`` outranks ``orphan.py``
even though neither matches the query lexically — it is structurally central
to the only file that does.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from codelore.router import CodeloreRouter

FILES = {
    "pkg/__init__.py": '"""toy package."""\n',
    "pkg/core.py": '"""Core primitives."""\n\n\ndef core_fn() -> int:\n    return 1\n',
    "pkg/a.py": '"""Module a."""\n\nfrom pkg.core import core_fn\n\n\ndef a_fn() -> int:\n    return core_fn()\n',
    "pkg/b.py": '"""Module b."""\n\nimport pkg.core\n\n\ndef b_fn() -> int:\n    return pkg.core.core_fn()\n',
    "pkg/orphan.py": '"""Unconnected module."""\n\n\ndef orphan_fn() -> int:\n    return 0\n',
}


def _workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="codelore_graph_"))
    for rel, text in FILES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def _router(root: Path) -> CodeloreRouter:
    router = CodeloreRouter(root)
    router._embedder = None  # force lexical-only base ranking
    router._embed_checked = True
    router.ast.scan()
    return router


def test_import_graph_edges() -> None:
    """Graph builder resolves absolute imports inside the workspace."""
    router = _router(_workspace())
    graph = router._build_import_graph(router.ast.all_skeletons())
    assert graph["pkg/a.py"] == {"pkg/core.py"}
    assert graph["pkg/b.py"] == {"pkg/core.py"}
    assert graph["pkg/orphan.py"] == set()
    assert graph["pkg/core.py"] == set()
    assert set(graph) == set(FILES)


def test_pagerank_uniform_when_no_personalization() -> None:
    """All-zero personalization degenerates to plain PageRank (no crash)."""
    router = _router(_workspace())
    graph = router._build_import_graph(router.ast.all_skeletons())
    ranks = router._pagerank(graph, dict.fromkeys(graph, 0.0))
    assert abs(sum(ranks.values()) - 1.0) < 1e-6, "ranks stay normalized"
    assert ranks["pkg/core.py"] > ranks["pkg/orphan.py"], "hub beats leaf"


def test_graph_ranking_elevates_central_dependency() -> None:
    """core.py must outrank orphan.py for a query that only matches a.py."""
    router = _router(_workspace())
    ranked = router.rank("what does a_fn return?")
    by_path = {r.path: r for r in ranked}

    assert by_path["pkg/core.py"].graph_score is not None
    assert by_path["pkg/orphan.py"].graph_score is not None
    assert (
        by_path["pkg/core.py"].graph_score > by_path["pkg/orphan.py"].graph_score
    ), "graph score: central dependency beats isolated file"
    assert ranked[-1].path != "pkg/core.py", "core.py must not be ranked last"

    # The lexical match still wins overall: graph must nudge, not hijack.
    assert ranked[0].path == "pkg/a.py", f"expected a.py on top, got {ranked[0].path}"


def test_graph_scores_empty_when_no_edges() -> None:
    """A workspace with no internal imports yields no graph signal."""
    root = Path(tempfile.mkdtemp(prefix="codelore_graph_flat_"))
    (root / "one.py").write_text("x = 1\n", encoding="utf-8")
    (root / "two.py").write_text("y = 2\n", encoding="utf-8")
    router = _router(root)
    assert router._graph_scores(router.ast.all_skeletons(), {"one.py": 1.0}) == {}
    ranked = router.rank("what is x?")
    assert all(r.graph_score is None for r in ranked)


def test_typing_hub_capped() -> None:
    """A typing.py-style sink (imported by all, imports none) must not top the graph."""
    root = Path(tempfile.mkdtemp(prefix="codelore_graph_hub_"))
    (root / "typing.py").write_text("T = object\n", encoding="utf-8")
    (root / "real.py").write_text(
        "import typing\n\n\ndef real_fn() -> int:\n    return 1\n", encoding="utf-8"
    )
    (root / "other.py").write_text(
        "import typing\nimport real\n\n\ndef other_fn() -> int:\n    return real.real_fn()\n",
        encoding="utf-8",
    )
    router = _router(root)
    # Query matching nothing -> personalization is uniform, pure structure wins.
    ranked = router.rank("zzz no lexical match zzz")
    by_path = {r.path: r for r in ranked}
    assert by_path["real.py"].graph_score is not None
    assert by_path["typing.py"].graph_score is not None
    assert by_path["real.py"].graph_score > by_path["typing.py"].graph_score, (
        f"hub cap failed: real={by_path['real.py'].graph_score} "
        f"typing={by_path['typing.py'].graph_score}"
    )
    assert ranked[0].path != "typing.py", f"typing.py hijacked: {[r.path for r in ranked]}"


if __name__ == "__main__":
    test_import_graph_edges()
    test_pagerank_uniform_when_no_personalization()
    test_graph_ranking_elevates_central_dependency()
    test_graph_scores_empty_when_no_edges()
    test_typing_hub_capped()
    print("ALL GRAPH RANKING TESTS PASSED")
