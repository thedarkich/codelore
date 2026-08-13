"""codelore: Local AI-driven code analysis framework.

Hybrid Routing via Semantic Compression and AST Sidecars.
"""

__version__ = "1.1.0"

from .ast_engine import ASTEngine
from .llm_client import OllamaClient, OllamaError
from .patch import FilePatch, Hunk, apply_patch, parse_patch
from .router import CodeloreRouter
from .semantic import SemanticEngine, SemanticResult

try:  # optional module; degrades cleanly if embedding models absent
    from .embed import EmbeddingEngine  # noqa: F401
except Exception:  # pragma: no cover
    EmbeddingEngine = None  # type: ignore[assignment]

__all__ = [
    "ASTEngine",
    "EmbeddingEngine",
    "FilePatch",
    "Hunk",
    "OllamaClient",
    "OllamaError",
    "CodeloreRouter",
    "SemanticEngine",
    "SemanticResult",
    "apply_patch",
    "parse_patch",
    "__version__",
]
