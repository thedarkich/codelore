"""Static Observatory SPA assembler for ``codelore ui``.

Loads the split frontend assets from ``codelore/static/`` (``index.html``,
``app.css``, ``app.js``) and inlines them into one self-contained, offline-ready
HTML document served at ``GET /`` with zero external CDN requests.
"""
from __future__ import annotations

from pathlib import Path

_STATIC_DIR = Path(__file__).resolve().parent / "static"


def render_observatory_html() -> str:
    """Assemble the offline-ready Observatory SPA from ``codelore/static/*``."""
    tpl = (_STATIC_DIR / "index.html").read_text(encoding="utf-8")
    css = (_STATIC_DIR / "app.css").read_text(encoding="utf-8")
    js = (_STATIC_DIR / "app.js").read_text(encoding="utf-8")
    return tpl.replace("/*__CODELORE_CSS__*/", css, 1).replace("/*__CODELORE_JS__*/", js, 1)


OBSERVATORY_HTML: str = render_observatory_html()
