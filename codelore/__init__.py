"""codelore: Local AI-driven code analysis framework.

Hybrid Routing via Semantic Compression and AST Sidecars.
"""

__version__ = "3.5.0"

from .ast_engine import ASTEngine, parser_backend_info, watch_workspace
from .diagnostics import (
    architecture_health,
    build_architecture_brief,
    build_deep_wiki,
    find_cycles,
    git_history_analysis,
    redact_secrets,
    trace_flow,
)
from .integrations import (
    SUPPORTED_CLIENTS,
    auto_architecture_canvas,
    build_client_config,
    detect_installed_tools,
    export_obsidian_vault,
    export_vault,
    generate_pr_report,
    install_github_pr_workflow,
)
from .llm_client import AnthropicClient, OllamaClient, OllamaError
from .mcp_server import MCPServer
from .pack import PackResult, pack_workspace
from .patch import FilePatch, Hunk, apply_patch, parse_patch
from .review import review_changes
from .router import CodeloreRouter, FixResult
from .semantic import SemanticEngine, SemanticResult
from .symbol_index import CallerRef, SymbolDef, SymbolIndex
from .vault import check_lore_staleness, get_lore_note, list_lore_notes, load_vault, set_lore_note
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
    "SUPPORTED_CLIENTS",
    "SemanticEngine",
    "SemanticResult",
    "SymbolDef",
    "SymbolIndex",
    "apply_patch",
    "architecture_health",
    "auto_architecture_canvas",
    "build_architecture_brief",
    "build_client_config",
    "build_deep_wiki",
    "check_lore_staleness",
    "create_ui_server",
    "detect_installed_tools",
    "export_obsidian_vault",
    "export_vault",
    "find_cycles",
    "generate_pr_report",
    "get_lore_note",
    "git_history_analysis",
    "install_github_pr_workflow",
    "list_lore_notes",
    "load_vault",
    "pack_workspace",
    "parse_patch",
    "parser_backend_info",
    "redact_secrets",
    "review_changes",
    "serve_ui",
    "set_lore_note",
    "trace_flow",
    "watch_workspace",
    "__version__",
]
