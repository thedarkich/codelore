"""codelore: Local AI-driven code analysis framework.

Hybrid Routing via Semantic Compression and AST Sidecars.
"""

__version__ = "2.3.0"

from .ast_engine import ASTEngine
from .diagnostics import (
    architecture_health,
    build_architecture_brief,
    build_deep_wiki,
    find_cycles,
    git_history_analysis,
    redact_secrets,
    trace_flow,
)
from .llm_client import AnthropicClient, OllamaClient, OllamaError
from .mcp_server import MCPServer
from .pack import PackResult, pack_workspace
from .patch import FilePatch, Hunk, apply_patch, parse_patch
from .router import CodeloreRouter, FixResult
from .semantic import SemanticEngine, SemanticResult
from .symbol_index import CallerRef, SymbolDef, SymbolIndex
from .web_ui import create_ui_server, serve_ui

try:  # optional module; degrades cleanly if embedding models absent
    from .embed import EmbeddingEngine  # noqa: F401
except Exception:  # pragma: no cover
    EmbeddingEngine = None  # type: ignore[assignment, misc]

__all__ = [
    "ASTEngine",
    "AnthropicClient",
    "CallerRef",
    "EmbeddingEngine",
    "FilePatch",
    "FixResult",
    "Hunk",
    "MCPServer",
    "OllamaClient",
    "OllamaError",
    "PackResult",
    "CodeloreRouter",
    "SemanticEngine",
    "SemanticResult",
    "SymbolDef",
    "SymbolIndex",
    "apply_patch",
    "architecture_health",
    "build_architecture_brief",
    "build_deep_wiki",
    "create_ui_server",
    "find_cycles",
    "git_history_analysis",
    "pack_workspace",
    "parse_patch",
    "redact_secrets",
    "serve_ui",
    "trace_flow",
    "__version__",
]
