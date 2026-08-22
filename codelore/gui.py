"""codelore desktop app: minimal, terminal-styled.

One window, flat, monospace - the aesthetic of a good TUI (opencode-style):

* chat area is the app; everything else collapses away
* settings live in a collapsed config row, hidden until toggled
* slash commands in the input: /plan, /clear, /help
* nothing leaves the machine except prompts to the server you configure
"""
from __future__ import annotations

import contextlib
import json
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from .config import CONFIG_FILE_CANDIDATES, CodeloreConfig
from .llm_client import create_client
from .router import CodeloreRouter

# ---------------------------------------------------------------------------
# Palette: opencode-dark, flat, muted
# ---------------------------------------------------------------------------

BG = "#0e1116"
PANEL = "#131720"
BORDER = "#1e2530"
FG = "#e8edf3"
MUTED = "#5f6b76"
ACCENT = "#4da3ff"
USER = "#9cc6ff"
ERROR = "#ff6b6b"
OK = "#4ade80"
WARN = "#e0b34d"

BACKENDS = ("ollama", "openai", "openai-response", "anthropic")

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# opencode's terminal look: Geist Mono (opencode.ai) with the usual
# developer-terminal fallbacks, resolved at runtime per machine.
MONO_CANDIDATES = (
    "Geist Mono",
    "JetBrains Mono",
    "Cascadia Mono",
    "Cascadia Code",
    "Consolas",
    "Courier New",
)


def _mono_family(root: tk.Misc) -> str:
    import tkinter.font as tkfont

    available = set(tkfont.families(root))
    for family in MONO_CANDIDATES:
        if family in available:
            return family
    return "Courier New"


def _dark_titlebar(root: tk.Tk) -> None:
    """Paint the native Windows title bar dark (no white box on top)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11/Win10)
            try:
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int)
                )
                break
            except Exception:
                continue
    except Exception:
        pass


def _escape_toml(value: str) -> str:
    """Render a string as a TOML basic string (json escaping is a superset)."""
    return json.dumps(str(value), ensure_ascii=False)


class CodeloreApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._busy = False
        self._busy_note = ""
        self._busy_tick: str | None = None
        self._router: CodeloreRouter | None = None
        self._ui_queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._cancel_event: threading.Event | None = None
        self._watch_on = False
        self._watch_reindexing = False
        self._watch_sig: list[tuple[str, float, int]] = []

        family = _mono_family(root)
        self._f = (family, 11)
        self._fs = (family, 10)
        self._fb = (family, 11, "bold")
        self._ft = (family, 12, "bold")

        self._build_style()
        self._build_layout()
        _dark_titlebar(root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._load_saved_config()
        self._welcome()
        self._poll_queue()
        self.root.after(500, self._refresh_health)

    def _on_close(self) -> None:
        self._watch_on = False
        self._save_session()
        self.root.destroy()

    # ------------------------------------------------------------------
    # Style
    # ------------------------------------------------------------------

    def _build_style(self) -> None:
        style = ttk.Style(self.root)
        with contextlib.suppress(tk.TclError):
            style.theme_use("clam")
        style.configure("App.TButton", background=PANEL, foreground=FG,
                        borderwidth=0, relief="flat", padding=(8, 4),
                        font=self._fs)
        style.map("App.TButton",
                  background=[("active", BORDER), ("disabled", PANEL)],
                  foreground=[("disabled", "#3a4550")])
        style.configure("Accent.TButton", background=ACCENT, foreground=BG,
                        borderwidth=0, relief="flat", padding=(12, 5),
                        font=self._fb)
        style.map("Accent.TButton", background=[("active", "#6db8ff"),
                                                ("disabled", "#1c2a3a")])
        style.configure("App.TCombobox", fieldbackground=PANEL, background=PANEL,
                        foreground=FG, bordercolor=BORDER, lightcolor=BORDER,
                        darkcolor=BORDER, arrowcolor=MUTED, padding=2)
        style.map("App.TCombobox", fieldbackground=[("readonly", PANEL)])

    def _entry(self, parent: tk.Widget, **kw: Any) -> tk.Entry:
        return tk.Entry(
            parent, bg=PANEL, fg=FG, insertbackground=FG, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT, font=self._f, **kw,
        )

    def _combo(self, parent: tk.Widget, values: tuple[str, ...] | list[str]) -> ttk.Combobox:
        box = ttk.Combobox(parent, values=values, state="readonly",
                           style="App.TCombobox", font=self._fs, width=18)
        box.set(values[0] if values else "")
        return box

    # ------------------------------------------------------------------
    # Layout: header / chat / settings / input
    # ------------------------------------------------------------------

    def _build_layout(self) -> None:
        root = self.root
        root.title("codelore")
        root.minsize(860, 560)
        root.configure(bg=BG)
        self._logo: tk.PhotoImage | None = None
        try:
            logo = tk.PhotoImage(file=ASSETS / "codelore_logo.png")
            self._logo = logo
            root.iconphoto(True, logo)
        except tk.TclError:
            pass
        self._center(1000, 680)

        # -- header ------------------------------------------------------
        header = tk.Frame(root, bg=BG, highlightthickness=0)
        header.pack(fill="x", padx=14, pady=(10, 0))
        tk.Label(header, text="codelore", bg=BG, fg=FG,
                 font=self._ft).pack(side="left")
        tk.Label(header, text="local-first code intelligence", bg=BG, fg=MUTED,
                 font=self._fs).pack(side="left", padx=(8, 0), pady=(3, 0))
        self.health_dot = tk.Canvas(header, width=10, height=10, bg=BG,
                                    highlightthickness=0)
        self.health_dot.pack(side="right", pady=(5, 0))
        self.status_text = tk.Label(header, text="--", bg=BG, fg=MUTED,
                                    font=self._fs)
        self.status_text.pack(side="right", padx=(6, 0), pady=(4, 0))
        tk.Frame(root, bg=BORDER, height=1).pack(fill="x", pady=(10, 0))

        # -- chat ---------------------------------------------------------
        self.chat = tk.Text(
            root, bg=BG, fg=FG, font=self._f, relief="flat", borderwidth=0,
            wrap="word", padx=14, pady=10, spacing1=2, spacing3=2,
            insertbackground=FG, state="disabled",
        )
        self.chat.tag_configure("title", foreground=FG, font=self._ft)
        self.chat.tag_configure("user", foreground=USER)
        self.chat.tag_configure("assistant", foreground=FG)
        self.chat.tag_configure("muted", foreground=MUTED)
        self.chat.tag_configure("error", foreground=ERROR)
        self.chat.tag_configure("ok", foreground=OK)
        self.chat.tag_configure("warn", foreground=WARN)
        self.chat.pack(fill="both", expand=True)

        tk.Frame(root, bg=BORDER, height=1).pack(fill="x")

        # -- settings (collapsed by default) --------------------------------
        self.settings = tk.Frame(root, bg=PANEL)
        self.settings.grid_columnconfigure(1, weight=1)
        row = 0
        tk.Label(self.settings, text="workspace", bg=PANEL, fg=MUTED,
                 font=self._fs).grid(row=row, column=0, sticky="w", padx=(14, 8), pady=(8, 2))
        self.ws_entry = self._entry(self.settings)
        self.ws_entry.grid(row=row, column=1, columnspan=2, sticky="ew", pady=(8, 2))
        ttk.Button(self.settings, text="browse", style="App.TButton",
                   command=self._on_browse).grid(row=row, column=3, padx=(6, 14), pady=(8, 2))
        self.index_btn = ttk.Button(self.settings, text="index", style="Accent.TButton",
                                    command=self._on_index)
        self.index_btn.grid(row=row + 1, column=3, sticky="ew", padx=(6, 14), pady=(2, 2))

        row += 1
        tk.Label(self.settings, text="backend", bg=PANEL, fg=MUTED,
                 font=self._fs).grid(row=row, column=0, sticky="w", padx=(14, 8), pady=2)
        self.backend_combo = self._combo(self.settings, BACKENDS)
        self.backend_combo.bind("<<ComboboxSelected>>", self._on_backend_change)
        self.backend_combo.grid(row=row, column=1, sticky="w", pady=2)
        tk.Label(self.settings, text="base url", bg=PANEL, fg=MUTED,
                 font=self._fs).grid(row=row, column=2, sticky="e", padx=(10, 8), pady=2)
        self.url_entry = self._entry(self.settings)
        self.url_entry.insert(0, "http://127.0.0.1:11434")
        self.url_entry.grid(row=row, column=3, sticky="ew", padx=(0, 14), pady=2)

        row += 1
        tk.Label(self.settings, text="api key", bg=PANEL, fg=MUTED,
                 font=self._fs).grid(row=row, column=0, sticky="w", padx=(14, 8), pady=2)
        self.key_entry = self._entry(self.settings, show="\u2022")
        self.key_entry.grid(row=row, column=1, columnspan=2, sticky="ew", pady=2)
        self.key_btn = ttk.Button(self.settings, text="show", style="App.TButton", width=6,
                                  command=self._toggle_key)
        self.key_btn.grid(row=row, column=3, sticky="w", padx=(6, 14), pady=2)

        row += 1
        tk.Label(self.settings, text="models", bg=PANEL, fg=MUTED,
                 font=self._fs).grid(row=row, column=0, sticky="w", padx=(14, 8), pady=2)
        model_row = tk.Frame(self.settings, bg=PANEL)
        model_row.grid(row=row, column=1, columnspan=3, sticky="ew", pady=2)
        tk.Label(model_row, text="decoder", bg=PANEL, fg=MUTED, font=self._fs).pack(side="left")
        self.decoder_combo = self._combo(model_row, [])
        self.decoder_combo.pack(side="left", padx=(6, 10))
        tk.Label(model_row, text="encoder", bg=PANEL, fg=MUTED, font=self._fs).pack(side="left")
        self.encoder_combo = self._combo(model_row, [])
        self.encoder_combo.pack(side="left", padx=(6, 10))
        tk.Label(model_row, text="embed", bg=PANEL, fg=MUTED, font=self._fs).pack(side="left")
        self.embed_combo = self._combo(model_row, [])
        self.embed_combo.pack(side="left", padx=(6, 10))
        tk.Label(model_row, text="max tok", bg=PANEL, fg=MUTED, font=self._fs).pack(side="left")
        self.tokens_entry = self._entry(model_row, width=6, justify="right")
        self.tokens_entry.insert(0, "768")
        self.tokens_entry.pack(side="left", padx=(6, 0))
        self.fetch_btn = ttk.Button(model_row, text="fetch", style="App.TButton",
                                    command=self._on_fetch_models)
        self.fetch_btn.pack(side="left", padx=(10, 0))
        self.save_btn = ttk.Button(model_row, text="save", style="App.TButton",
                                   command=self._save_config)
        self.save_btn.pack(side="left", padx=(6, 0))

        # -- footer bar ------------------------------------------------------
        bar = tk.Frame(root, bg=BG)
        bar.pack(fill="x", padx=14, pady=(8, 10))
        self.config_btn = ttk.Button(bar, text="config", style="App.TButton", width=8,
                                     command=self._toggle_settings)
        self.config_btn.pack(side="left")
        self.input_entry = self._entry(bar)
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(8, 8))
        self.input_entry.bind("<Return>", lambda _e: self._on_ask())
        self.send_btn = ttk.Button(bar, text="send", style="Accent.TButton",
                                   command=self._on_ask)
        self.send_btn.pack(side="right")

    def _toggle_settings(self) -> None:
        if self.settings.winfo_manager():
            self.settings.pack_forget()
        else:
            self.settings.pack(fill="x", before=self.input_entry.master)
            self.settings.lift()

    # ------------------------------------------------------------------
    # Chat rendering (terminal-style, no bubbles)
    # ------------------------------------------------------------------

    def _log(self, text: str, tag: str = "muted") -> None:
        self.chat.configure(state="normal")
        if tag == "user":
            self.chat.insert("end", "> " + text + "\n", tag)
        else:
            self.chat.insert("end", text + "\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _welcome(self) -> None:
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.insert("end", "codelore", "title")
        self.chat.insert("end", "  -  grounded code intelligence on your own models\n", "muted")
        for line in (
            "pick a folder, open config, index, then ask",
            "",
            "/plan <question>   plan only - no code written",
            "/clear             clear the screen",
            "",
        ):
            self.chat.insert("end", line + "\n", "muted")
        badge = self._stress_badge()
        if badge:
            self.chat.insert("end", badge + "\n", "muted")
        self.chat.configure(state="disabled")

    def _stress_badge(self) -> str:
        """Last stress-battery score from a source checkout (hidden otherwise)."""
        try:
            here = Path(__file__).resolve().parent.parent
            raw = (here / "benchmarks" / "output" / "stress_results.json").read_text(encoding="utf-8")
            data = json.loads(raw)
            shoot = data.get("unseen_shootout", {})
            gold = shoot.get("gold", {}).get("codelore")
            total = shoot.get("gold_total")
            gnd = shoot.get("grounding_avg", {}).get("codelore")
            decoder = (data.get("models") or {}).get("decoder", "?")
            if gold is None or total is None or gnd is None:
                return ""
            return f"last stress run: {decoder} -> gold {gold}/{total}, grounding {gnd:.2f}"
        except Exception:
            return ""

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------

    def _config_path(self) -> Path | None:
        ws = self.ws_entry.get().strip()
        if not ws:
            return None
        return Path(ws) / "codelore.toml"

    def _current_config(self) -> CodeloreConfig:
        backend = self.backend_combo.get() or "ollama"
        return CodeloreConfig(
            backend=backend,
            base_url=self.url_entry.get().strip(),
            api_key=self.key_entry.get().strip(),
            decoder_model=self.decoder_combo.get().strip() or "qwen3:8b",
            encoder_model=self.encoder_combo.get().strip() or "qwen3:0.6b",
            embed_model=self.embed_combo.get().strip(),
        )

    def _load_saved_config(self) -> None:
        ws = self.ws_entry.get().strip()
        if not ws:
            return
        for name in CONFIG_FILE_CANDIDATES:
            path = Path(ws) / name
            if not path.is_file():
                continue
            try:
                cfg = CodeloreConfig.from_file(path)
            except Exception as exc:
                self._log(f"warning: could not read {path.name}: {exc}", "warn")
                continue
            self._apply_config(cfg)
            self._log(f"loaded settings from {path.name}", "muted")
            return
        found = CodeloreConfig.find(ws)
        if found is not None:
            self._apply_config(found)
            self._log("loaded settings from CODELORE_CONFIG", "muted")

    def _apply_config(self, cfg: CodeloreConfig) -> None:
        self.backend_combo.set(cfg.backend if cfg.backend in BACKENDS else "ollama")
        if cfg.base_url:
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, cfg.base_url)
        if cfg.api_key:
            self.key_entry.delete(0, "end")
            self.key_entry.insert(0, cfg.api_key)
        if cfg.decoder_model:
            self.decoder_combo.configure(values=[cfg.decoder_model])
            self.decoder_combo.set(cfg.decoder_model)
        if cfg.encoder_model:
            self.encoder_combo.configure(values=[cfg.encoder_model])
            self.encoder_combo.set(cfg.encoder_model)
        if cfg.embed_model:
            self.embed_combo.configure(values=[cfg.embed_model])
            self.embed_combo.set(cfg.embed_model)

    def _save_config(self) -> None:
        path = self._config_path()
        if path is None:
            self._log("choose a workspace folder first", "warn")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        cfg = self._current_config()
        lines = [
            "[model]",
            f"encoder = {_escape_toml(cfg.encoder_model)}",
            f"decoder = {_escape_toml(cfg.decoder_model)}",
        ]
        if cfg.embed_model:
            lines.append(f"embed = {_escape_toml(cfg.embed_model)}")
        lines += ["", "[server]"]
        lines.append(f"backend = {_escape_toml(cfg.backend)}")
        if cfg.base_url:
            lines.append(f"base_url = {_escape_toml(cfg.base_url)}")
        if cfg.api_key:
            lines.append(f"api_key = {_escape_toml(cfg.api_key)}")
        try:
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as exc:
            self._log(f"could not save settings: {exc}", "error")
            return
        self._log(f"settings saved to {path.name}", "ok")

    # ------------------------------------------------------------------
    # Session persistence
    # ------------------------------------------------------------------

    def _session_path(self) -> Path | None:
        ws = self.ws_entry.get().strip()
        if not ws or not Path(ws).is_dir():
            return None
        return Path(ws) / ".codelore_cache" / "session.json"

    def _load_session(self) -> None:
        router = self._router
        path = self._session_path()
        if router is None or path is None or not path.is_file():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            history = data.get("history") or []
            if isinstance(history, list) and history:
                router.history = [
                    (str(q), str(a))
                    for q, a in history[-50:]
                    if isinstance(q, str) and isinstance(a, str)
                ]
                self._log(f"resumed {len(router.history)}-turn session", "muted")
        except Exception:
            return

    def _save_session(self) -> None:
        router = self._router
        path = self._session_path()
        if router is None or path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "version": 1,
                "history": [list(turn) for turn in router.history[-50:]],
            }
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            return

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _on_browse(self) -> None:
        chosen = filedialog.askdirectory(title="Choose a code folder")
        if not chosen:
            return
        self.ws_entry.delete(0, "end")
        self.ws_entry.insert(0, chosen)
        self._load_saved_config()

    def _on_backend_change(self, _e: object = None) -> None:
        backend = self.backend_combo.get()
        defaults = {
            "ollama": "http://127.0.0.1:11434",
            "openai": "https://api.openai.com/v1",
            "openai-response": "https://api.openai.com/v1/responses",
            "anthropic": "https://api.anthropic.com",
        }
        if backend in defaults and (
            not self.url_entry.get().strip()
            or self.url_entry.get().strip() in defaults.values()
        ):
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, defaults[backend])
        if self._router is not None:
            self._router = None
            self._log("backend changed - index your folder again to apply it", "warn")

    def _toggle_key(self) -> None:
        self.key_entry.config(show="" if self.key_entry.cget("show") else "\u2022")
        self.key_btn.config(text="hide" if self.key_entry.cget("show") else "show")

    def _on_fetch_models(self) -> None:
        if self._busy:
            return
        cfg = self._current_config()  # read widgets on the main thread only
        self._set_busy(True, "fetching models")
        threading.Thread(target=self._fetch_worker, args=(cfg,), daemon=True).start()

    def _fetch_worker(self, cfg: CodeloreConfig) -> None:
        try:
            client = create_client(cfg, role="decoder")
            models = client.list_models(timeout=15)
            self._ui_queue.put(("models", sorted(models)))
        except Exception as exc:
            self._ui_queue.put(("err", f"could not fetch models: {exc}"))
        finally:
            self._ui_queue.put(("busy", False))

    def _on_index(self) -> None:
        if self._busy:
            return
        ws = self.ws_entry.get().strip()
        if not ws or not Path(ws).is_dir():
            self._log("choose a valid workspace folder first", "error")
            return
        cfg = self._current_config()  # read widgets on the main thread only
        self._set_busy(True, "indexing")
        threading.Thread(target=self._index_worker, args=(ws, cfg), daemon=True).start()

    def _index_worker(self, ws: str, cfg: CodeloreConfig) -> None:
        try:
            router = CodeloreRouter(ws, config=cfg)
            t0 = time.perf_counter()
            rep = router.ast.scan()
            scan_s = time.perf_counter() - t0
            t0 = time.perf_counter()
            sem = router.semantic.process(verbose=False)
            sem_s = time.perf_counter() - t0
            embedder = router.embedder
            embed = embedder.embed_model if embedder is not None and embedder.enabled else None
            self._ui_queue.put(("indexed", {
                "router": router,
                "parsed": rep.parsed + rep.cached,
                "scan_s": scan_s,
                "summaries": sem.generated + sem.cached,
                "sem_s": sem_s,
                "embed": embed,
                "rank": router.ranking_mode,
                "decoder": router.decoder_model,
                "encoder": router.semantic.model,
            }))
        except Exception as exc:
            self._ui_queue.put(("err", f"index failed: {exc}"))
            self._ui_queue.put(("busy", False))

    def _on_ask(self) -> None:
        if self._busy:
            return
        q = self.input_entry.get().strip()
        if not q:
            return
        low = q.lower()
        if low in ("/clear",):
            self._on_clear()
            self.input_entry.delete(0, "end")
            return
        if low in ("/help", "/h"):
            self._welcome()
            self.input_entry.delete(0, "end")
            return
        plan = low.startswith("/plan ")
        if plan:
            q = q[6:].strip()
            if not q:
                return
        if self._router is None:
            self._log("pick a folder and index it first", "warn")
            return
        self.input_entry.delete(0, "end")
        self._log(q, "user")
        if plan:
            self._log("(plan mode - no code will be written)", "muted")
        try:
            cap = int(self.tokens_entry.get().strip() or "768")  # main thread only
        except ValueError:
            cap = 768
        self._cancel_event = threading.Event()
        self._set_busy(True, "thinking", cancellable=True)
        threading.Thread(
            target=self._ask_worker, args=(q, cap, plan, self._cancel_event), daemon=True
        ).start()

    def _ask_worker(self, q: str, cap: int, plan: bool, cancel_event: threading.Event) -> None:
        try:
            router = self._router
            if router is None:
                self._ui_queue.put(("err", "nothing indexed yet - pick a folder and index it first"))
                self._ui_queue.put(("busy", False))
                return
            ans = router.answer(
                q,
                num_predict=cap,
                plan=plan,
                on_chunk=self._on_chunk,
                cancel_event=cancel_event,
            )
            self._ui_queue.put(("done", ans.cancelled))
        except Exception as exc:
            self._ui_queue.put(("err", f"answer failed: {exc}"))
            self._ui_queue.put(("busy", False))

    def _on_stop(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
        self._log("stopping...", "muted")

    def _on_chunk(self, piece: str) -> None:
        self._ui_queue.put(("chunk", piece))

    def _on_clear(self) -> None:
        if self._router is not None:
            self._router.history.clear()
        self._welcome()

    def _refresh_health(self) -> None:
        def probe() -> None:
            try:
                cfg = self._current_config()
                client = create_client(cfg, role="decoder")
                self._ui_queue.put(("health", bool(client.healthy())))
            except Exception:
                self._ui_queue.put(("health", False))

        threading.Thread(target=probe, daemon=True).start()
        self.root.after(5000, self._refresh_health)

    # ------------------------------------------------------------------
    # Watch mode: auto re-index when files change (Aider-style)
    # ------------------------------------------------------------------

    def _start_watch(self) -> None:
        router = self._router
        if router is None:
            return
        try:
            self._watch_sig = router.ast.signature()
        except Exception:
            self._watch_sig = []
        if not self._watch_on:
            self._watch_on = True
            threading.Thread(target=self._watch_worker, daemon=True).start()

    def _watch_worker(self) -> None:
        while self._watch_on:
            time.sleep(5)
            router = self._router
            if router is None or self._busy or self._watch_reindexing:
                continue
            try:
                sig = router.ast.signature()
            except Exception:
                continue
            if sig == self._watch_sig:
                continue
            # Re-index off the UI thread; the poller just logs the outcome.
            self._watch_reindexing = True
            try:
                router.ast.scan(force=True)
                # Update the signature BEFORE the semantic pass: if the
                # encoder is unreachable the cache still recorded the new
                # files, so we don't retry (and spam) every 5 seconds.
                self._watch_sig = router.ast.signature()
                router.semantic.process(verbose=False)
                self._ui_queue.put(("watch_done", None))
            except Exception as exc:
                self._ui_queue.put(("watch_err", str(exc)))
            finally:
                self._watch_reindexing = False

    # ------------------------------------------------------------------
    # UI plumbing
    # ------------------------------------------------------------------

    def _center(self, w: int, h: int) -> None:
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max((sw - w) // 2, 0)
        y = max((sh - h) // 3, 0)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _set_busy(self, busy: bool, note: str = "", cancellable: bool = False) -> None:
        self._busy = busy
        if busy:
            self._busy_note = note
            self._animate_busy()
            if cancellable:
                self.send_btn.config(state="normal", text="stop", command=self._on_stop)
            else:
                self.send_btn.config(state="disabled", text="send", command=self._on_ask)
        else:
            self._busy_note = ""
            if self._busy_tick is not None:
                with contextlib.suppress(Exception):
                    self.root.after_cancel(self._busy_tick)
                self._busy_tick = None
            self.status_text.config(text="ready")
            self.send_btn.config(state="normal", text="send", command=self._on_ask)
        state = "disabled" if busy else "normal"
        for w in (self.index_btn, self.save_btn, self.fetch_btn):
            w.config(state=state)

    def _animate_busy(self, n: int = 0) -> None:
        if not self._busy:
            return
        dots = "." * (n % 4)
        self.status_text.config(text=f"{self._busy_note}{dots}")
        self._busy_tick = self.root.after(300, lambda: self._animate_busy(n + 1))

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self._ui_queue.get_nowait()
                if kind == "chunk":
                    self.chat.configure(state="normal")
                    self.chat.insert("end", payload, "assistant")
                    self.chat.configure(state="disabled")
                    self.chat.see("end")
                elif kind == "models":
                    names = payload
                    self.decoder_combo.configure(values=names)
                    self.encoder_combo.configure(values=names)
                    embeds = [n for n in names if "embed" in n.lower()] or names
                    self.embed_combo.configure(values=embeds)
                    self._log(f"{len(names)} models found on the server", "ok")
                elif kind == "indexed":
                    data = payload
                    self._router = data["router"]
                    self._load_session()
                    if data["parsed"] == 0:
                        self._log(
                            "no supported source files found in this folder - "
                            "codelore indexes Python, JavaScript/TypeScript, "
                            "Java, Go, Rust, JSON and more (this looks like a "
                            "language we don't parse, e.g. a pure Dart/Flutter "
                            "project)", "warn"
                        )
                        self._set_busy(False)
                        break
                    embed = data["embed"] or "none (lexical ranking)"
                    self._log(
                        f"indexed {data['parsed']} files in {data['scan_s']:.2f}s, "
                        f"{data['summaries']} summaries in {data['sem_s']:.1f}s", "ok"
                    )
                    self._log(
                        f"embeddings: {embed}  |  ranking: {data['rank']}", "muted"
                    )
                    self._set_busy(False)
                    self.status_text.config(
                        text=f"{data['decoder']}  |  {self.backend_combo.get()}"
                    )
                    self._start_watch()
                elif kind == "done":
                    self.chat.configure(state="normal")
                    if payload:
                        self.chat.insert("end", "\n[stopped]", "warn")
                    self.chat.insert("end", "\n", "muted")
                    self.chat.configure(state="disabled")
                    self._set_busy(False)
                    self._save_session()
                elif kind == "err":
                    self._log(payload, "error")
                    self._set_busy(False)
                elif kind == "health":
                    up = payload
                    self.health_dot.delete("all")
                    color = OK if up else ERROR
                    self.health_dot.create_oval(1, 1, 9, 9, fill=color, outline="")
                elif kind == "watch_done":
                    self._log("files changed - re-indexed", "muted")
                elif kind == "watch_err":
                    self._log(f"auto re-index failed: {payload}", "warn")
                elif kind == "busy":
                    self._set_busy(payload, "ready")
        except queue.Empty:
            pass
        self.root.after(60, self._poll_queue)


def main() -> int:
    root = tk.Tk()
    try:
        CodeloreApp(root)
    except Exception as exc:
        messagebox.showerror("codelore", f"could not start: {exc}")
        return 1
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
