"""Phase 4: Interactive terminal REPL for codelore.

Commands (treated as built-ins, everything else is a chat query):
  /help                 Show this help
  /workspace PATH       Switch workspace (default: current directory)
  /rescan [--force] [--with-semantic]  Re-run Phase 1 AST scan (+ Phase 2)
  /semantic [--force]   Re-run Phase 2 semantic compression only
  /files [QUERY]        List ranked files (with optional relevance scoring)
  /show RELPATH         Print cached AST skeleton for a file
  /sem RELPATH          Print cached semantic summary for a file
  /find SYMBOL          Find symbol definitions across all indexed languages
  /callers SYMBOL       Find callers, subclasses, and imports of a symbol
  /impact TARGET        Show multi-hop blast radius & affected tests for a file/symbol
  /models               Show encoder/decoder + backend status
  /prompt QUERY         Print the exact prompt that would be sent to the decoder
  /plan QUERY           Plan only: steps + files, no code written
  /history              Show conversation history (persisted in memory)
  /apply [--yes]        Apply the patch from the last edit-intent answer
  /fix QUERY [--verify "pytest -q"]  Edit -> verify -> iterate until green
  /clear                Clear the console (history preserved)
  /exit, /quit          Leave the REPL

Chat queries go to the decoder via the CodeloreRouter. Edit-intent queries
("add", "fix", "refactor", ...) automatically embed the top-ranked file's
raw source so the decoder can emit precise code changes, returned as
SEARCH/REPLACE patch hunks; /apply previews and applies them.
"""
from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

from .config import CodeloreConfig
from .llm_client import OllamaClient, OllamaError, create_client
from .patch import apply_patch
from .router import CodeloreRouter, DecoderAnswer


class Repl:
    def __init__(
        self,
        workspace: str | Path | None = None,
        config: CodeloreConfig | None = None,
    ):
        self._workspace: Path = Path(workspace or os.getcwd()).resolve()
        self.config = config
        self._router: CodeloreRouter | None = None
        self._client = (
            create_client(self.config, role="decoder") if self.config is not None else OllamaClient()
        )
        self._last_edit_answer: DecoderAnswer | None = None

    # ------------------------------------------------------------------
    # Router lifecycle
    # ------------------------------------------------------------------

    @property
    def router(self) -> CodeloreRouter:
        if self._router is None or str(self._router.ast.workspace) != str(self._workspace):
            print(f"[codelore] workspace -> {self._workspace}")
            self._router = CodeloreRouter(self._workspace, client=self._client, config=self.config)
            self._load_session()
        return self._router

    def _session_path(self) -> Path:
        return self._workspace / ".codelore_cache" / "session.json"

    def _load_session(self) -> None:
        path = self._session_path()
        router = self._router
        if router is None or not path.is_file():
            return
        try:
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
            history = data.get("history") or []
            if isinstance(history, list) and history:
                router.history = [
                    (str(q), str(a))
                    for q, a in history[-50:]
                    if isinstance(q, str) and isinstance(a, str)
                ]
                print(f"[session] resumed {len(router.history)} turns from {path.name}")
        except Exception:
            return

    def _save_session(self) -> None:
        router = self._router
        if router is None:
            return
        try:
            import json

            path = self._session_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "version": 1,
                "history": [list(turn) for turn in router.history[-50:]],
            }
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            return

    def _rescan(self, force: bool = False, with_semantic: bool = False) -> None:
        r = self.router.ast.scan(force=force)
        print(f"[ast] parsed={r.parsed} cached={r.cached} errors={r.errors} total={r.total}")
        if with_semantic:
            s = self.router.semantic.process(force=force, verbose=True)
            print(f"[semantic] {s.generated} generated, {s.cached} cached, "
                  f"{s.skipped} skipped, {s.errors} errors")
            # If semantic pass produced anything, refresh embeddings silently
            if self.router.embedder and self.router.embedder.enabled:
                self.router.embedder.ensure_embeddings(verbose=False)
                print(f"[embed] {self.router.ranking_mode} ranking active "
                      f"({self.router.embedder.embed_model})")

    # ------------------------------------------------------------------
    # Command handlers
    # ------------------------------------------------------------------

    _HELP_SECTIONS = (
        ("Indexing", ("/rescan", "/semantic", "/workspace")),
        ("Asking", ("/files", "/show", "/sem", "/find", "/callers", "/impact", "/prompt", "/plan")),
        ("Editing", ("/apply", "/fix")),
        ("Session", ("/models", "/history", "/clear", "/exit")),
    )

    def _cmd_help(self, _args: list[str]) -> None:
        # Map command name -> its module-docstring description line.
        descs: dict[str, str] = {}
        for line in __doc__.splitlines():
            stripped = line.strip()
            if stripped.startswith("/"):
                name = stripped.split()[0].rstrip(",")
                descs[name] = stripped
        print("Commands:")
        for section, names in self._HELP_SECTIONS:
            print(f"  {section}:")
            for name in names:
                desc = descs.get(name, name)
                print(f"    {desc}")
        print("\nAnything else you type is a chat query to the decoder.")

    def _cmd_workspace(self, args: list[str]) -> None:
        if not args:
            print(f"current workspace: {self._workspace}")
            return
        path = Path(args[0]).expanduser().resolve()
        if not path.is_dir():
            print(f"[error] not a directory: {path}")
            return
        self._workspace = path
        self._router = None  # rebuild lazily on next use
        print(f"[codelore] workspace -> {self._workspace}")

    def _cmd_rescan(self, args: list[str]) -> None:
        force = "--force" in args
        with_sem = "--with-semantic" in args
        self._rescan(force=force, with_semantic=with_sem)

    def _cmd_semantic(self, args: list[str]) -> None:
        force = "--force" in args
        s = self.router.semantic.process(force=force, verbose=True)
        print(f"[semantic] {s.generated} generated, {s.cached} cached, "
              f"{s.skipped} skipped, {s.errors} errors")

    def _cmd_files(self, args: list[str]) -> None:
        query = " ".join(args).strip() if args else ""
        if query:
            ranked = self.router.rank(query)
            top = ranked[:10]
            if not top:
                print("(no files)")
                return
            for r in top:
                print(f"  {r.score:6.1f}  {r.path}  [{', '.join(r.matches[:5])}]")
        else:
            skels = self.router.ast.all_skeletons()
            if not skels:
                print("(cache is empty - run /rescan first)")
                return
            for p in sorted(skels):
                sem = "S" if isinstance(skels[p].get("semantic"), dict) else "-"
                print(f"  {sem}  {p}")

    def _cmd_show(self, args: list[str]) -> None:
        if not args:
            print("usage: /show RELPATH")
            return
        rel = args[0].replace("\\", "/")
        skel = self.router.ast.get_skeleton(rel)
        if skel is None:
            print(f"[error] no skeleton for '{rel}' - run /rescan first")
            return
        import json
        print(json.dumps(skel, indent=2, ensure_ascii=False))

    def _cmd_sem(self, args: list[str]) -> None:
        if not args:
            print("usage: /sem RELPATH")
            return
        rel = args[0].replace("\\", "/")
        sem = self.router.semantic.get_semantic(rel)
        if sem is None:
            print(f"[error] no semantic summary for '{rel}' - run /semantic first")
            return
        import json
        print(json.dumps(sem, indent=2, ensure_ascii=False))

    def _cmd_find(self, args: list[str]) -> None:
        if not args:
            print("usage: /find SYMBOL")
            return
        from .symbol_index import SymbolIndex

        idx = SymbolIndex.from_skeletons(self.router.ast.all_skeletons())
        defs = idx.find_symbol(args[0], limit=20)
        if not defs:
            print(f"(no definitions found for '{args[0]}')")
            return
        for d in defs:
            print(f"  {d.path}:{d.lineno}-{d.end_lineno}  [{d.kind}]  {d.qualname}{d.signature}")

    def _cmd_callers(self, args: list[str]) -> None:
        if not args:
            print("usage: /callers SYMBOL")
            return
        from .symbol_index import SymbolIndex

        idx = SymbolIndex.from_skeletons(self.router.ast.all_skeletons())
        refs = idx.find_callers(args[0], limit=30)
        if not refs:
            print(f"(no callers found for '{args[0]}')")
            return
        for r in refs:
            print(f"  {r.path}:{r.lineno}  [{r.kind}]  {r.caller} -> {args[0]}")

    def _cmd_impact(self, args: list[str]) -> None:
        if not args:
            print("usage: /impact FILE_OR_SYMBOL")
            return
        from .symbol_index import SymbolIndex

        skels = self.router.ast.all_skeletons()
        graph = self.router._build_import_graph(skels)
        idx = SymbolIndex.from_skeletons(skels)
        report = idx.impact_analysis(args[0], graph, max_depth=3)
        print(
            f"[impact] {report['target']} ({report['target_kind']}) "
            f"risk={report['risk_level']} impacted={report['total_impacted_files']}"
        )
        if report["direct_dependents"]:
            print("  direct : " + ", ".join(report["direct_dependents"][:10]))
        if report["affected_tests"]:
            print("  tests  : " + ", ".join(report["affected_tests"][:10]))

    def _cmd_models(self, _args: list[str]) -> None:
        enc = self.router.semantic.model
        dec = self.router.decoder_model
        enc_client = self.router.semantic.client
        dec_client = self._client
        enc_spec = self.config.server_for("encoder") if self.config is not None else None
        dec_spec = self.config.server_for("decoder") if self.config is not None else None
        enc_label = enc_spec.backend if enc_spec is not None else "ollama"
        dec_label = dec_spec.backend if dec_spec is not None else "ollama"
        print(f"encoder : {enc}  ({enc_label} @ {enc_client.base_url})")
        print(f"decoder : {dec}  ({dec_label} @ {dec_client.base_url})")
        dec_healthy = dec_client.healthy()
        enc_healthy = enc_client.healthy()
        status_line = (
            f"decoder {'reachable' if dec_healthy else 'UNREACHABLE'} | "
            f"encoder {'reachable' if enc_healthy else 'UNREACHABLE'}"
        )
        print(status_line)
        for label, client in (("decoder", dec_client), ("encoder", enc_client)):
            models = client.list_models()
            print(f"{label} available ({len(models)}):")
            for m in sorted(models):
                mark = "  <- decoder" if m == dec else ("  <- encoder" if m == enc else "")
                print(f"  - {m}{mark}")

    def _cmd_prompt(self, args: list[str]) -> None:
        query = " ".join(args).strip()
        if not query:
            print("usage: /prompt QUERY")
            return
        prompt, paths = self.router.build_prompt(query)
        print(prompt)
        if paths:
            print(f"\n--- top-ranked: {', '.join(paths)} ---")

    def _cmd_history(self, _args: list[str]) -> None:
        h = self.router.history
        if not h:
            print("(no history)")
            return
        for i, (q, a) in enumerate(h, 1):
            clipped = a if len(a) <= 120 else a[:120] + "..."
            print(f"  {i}. {q}\n     -> {clipped}")

    def _cmd_clear(self, _args: list[str]) -> None:
        os.system("cls" if os.name == "nt" else "clear")

    def _cmd_apply(self, args: list[str]) -> None:
        ans = self._last_edit_answer
        if ans is None or not ans.patches:
            print("[apply] nothing to apply - run an edit query first (e.g. 'add ...').")
            return
        auto_yes = "--yes" in args or "-y" in args
        ws = self._workspace

        print("[apply] preview:")
        for fp in ans.patches:
            print(f"  {fp.relpath}  ({len(fp.hunks)} hunk{'s' if len(fp.hunks) != 1 else ''})")
        dry = apply_patch(ws, ans.patches, dry_run=True)
        if not dry.ok:
            for path, reason in dry.failed:
                print(f"  [fail] {path}: {reason}")
            print("[apply] aborted - patch would not apply cleanly.")
            self._last_edit_answer = None
            return

        if not auto_yes:
            try:
                confirm = input("apply these changes? [y/N] ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\n[apply] cancelled.")
                return
            if confirm not in ("y", "yes"):
                print("[apply] cancelled.")
                return

        result = apply_patch(ws, ans.patches)
        if result.ok:
            for p in result.applied:
                print(f"  [ok] {p}")
            print("[apply] done - consider /rescan to refresh cache.")
            self._last_edit_answer = None
        else:
            for path, reason in result.failed:
                print(f"  [fail] {path}: {reason}")

    def _cmd_plan(self, args: list[str]) -> None:
        query = " ".join(args).strip()
        if not query:
            print("usage: /plan QUERY")
            return
        print("[codelore] plan mode - no code will be written")
        print("> ", end="", flush=True)
        try:
            ans = self.router.answer(query, plan=True, on_chunk=lambda t: print(t, end="", flush=True))
            print()
            if not ans.cancelled:
                self._save_session()
        except OllamaError as exc:
            print(f"\n[error] {exc}")

    def _cmd_fix(self, args: list[str]) -> None:
        verify: list[str] | None = None
        query_parts: list[str] = []
        i = 0
        while i < len(args):
            if args[i] == "--verify" and i + 1 < len(args):
                inner = args[i + 1]
                quoted = '"' in inner or "'" in inner
                verify = shlex.split(inner, posix=quoted or os.name != "nt")
                i += 2
                continue
            query_parts.append(args[i])
            i += 1
        query = " ".join(query_parts).strip()
        if not query:
            print('usage: /fix QUERY [--verify "pytest -q"]')
            return
        print(f"[fix] editing with verification: {verify or 'none'} ...")
        res = self.router.fix_loop(
            query,
            verify_command=verify,
            on_event=lambda e: print(f"[fix] {e}"),
        )
        if res.success:
            files = ", ".join(res.applied_files) or "(none)"
            print(f"[fix] OK after {res.iterations} iteration(s) - files: {files}")
            if res.verify_output:
                print(res.verify_output.strip()[:800])
            self._rescan(force=True)
            # Incremental semantic refresh: only the patched files re-encode.
            s = self.router.semantic.process(verbose=True)
            print(f"[semantic] {s.generated} regenerated, {s.cached} cached")
        else:
            print(f"[fix] FAILED after {res.iterations} iteration(s): {res.final_error[:600]}")
        self._save_session()

    # ------------------------------------------------------------------
    # REPL loop
    # ------------------------------------------------------------------

    COMMANDS = {
        "/help": _cmd_help,
        "/workspace": _cmd_workspace,
        "/rescan": _cmd_rescan,
        "/semantic": _cmd_semantic,
        "/files": _cmd_files,
        "/show": _cmd_show,
        "/sem": _cmd_sem,
        "/find": _cmd_find,
        "/callers": _cmd_callers,
        "/impact": _cmd_impact,
        "/models": _cmd_models,
        "/prompt": _cmd_prompt,
        "/history": _cmd_history,
        "/apply": _cmd_apply,
        "/plan": _cmd_plan,
        "/fix": _cmd_fix,
        "/clear": _cmd_clear,
    }

    def _chat(self, query: str) -> None:
        edit_tag = " [edit->raw]" if self.router.has_edit_intent(query) else ""
        print(f"[codelore] ranking={self.router.ranking_mode}  decoder={self.router.decoder_model}{edit_tag}")
        print("> ", end="", flush=True)
        try:
            ans = self.router.answer(query, on_chunk=lambda t: print(t, end="", flush=True))
        except OllamaError as exc:
            print(f"\n[error] {exc}")
            return
        print("\n")
        if ans.cancelled:
            print("[cancelled] - partial answer shown, history unchanged\n")
        extras = []
        if ans.raw_injected_files:
            extras.append(f"raw={','.join(ans.raw_injected_files)}")
        if self.router.history:
            extras.append(f"history={len(self.router.history)}")
        suffix = f" ({'; '.join(extras)})" if extras else ""
        files_part = ', '.join(ans.ranked_files_used) or '(none)'
        print(f"--- {ans.model} - {ans.evaluated_tokens} tok - {ans.duration_s:.1f}s - "
              f"files: {files_part}{suffix} ---")
        if ans.patches:
            self._last_edit_answer = ans
            n_hunks = sum(len(fp.hunks) for fp in ans.patches)
            print(f"[apply] patch parsed: {len(ans.patches)} file(s), {n_hunks} hunk(s). "
                  f"Use /apply to apply, /apply --yes to skip confirmation.\n")
        elif ans.no_patch:
            print("[apply] decoder declined to emit a patch (NO_PATCH).\n")
        if not ans.cancelled:
            self._save_session()

    def run(self) -> int:
        banner = (
            "codelore - local hybrid-routing code AI (streaming enabled)\n"
            f"  ranking  : {self.router.ranking_mode}"
            + (" (+embeddings)" if self.router.ranking_mode == "hybrid" else "") + "\n"
            f"  encoder  : {self.router.semantic.model}\n"
            f"  decoder  : {self.router.decoder_model}\n"
            "Type /help for commands, /exit to quit.\n"
        )
        print(banner)
        if not self.router.ast.all_skeletons():
            print('[hint] no index found for this workspace. Run "codelore init" first '
                  "for retrieval, or /rescan to index now.\n")
        self._rescan()
        print()

        while True:
            try:
                line = input("codelore> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[bye]")
                return 0
            if not line:
                continue

            low = line.lower()
            if low in ("/exit", "/quit", "/q"):
                print("[bye]")
                return 0

            if line.startswith("/"):
                try:
                    parts = shlex.split(line, posix=True)
                except ValueError:
                    parts = line.split()
                cmd, args = parts[0], parts[1:]
                handler = self.COMMANDS.get(cmd.lower())
                if handler:
                    try:
                        handler(self, args)
                    except Exception as exc:  # keep REPL alive
                        print(f"[error] {exc}")
                else:
                    print(f"[error] unknown command '{cmd}'. Type /help.")
                continue

            # Guard against stray command fragments typed as chat
            # (e.g. "history=1" or "/hpel" → suggests "/" usage).
            suspicious = (
                line.startswith("-")
                or (line.count("=") >= 1 and len(line.split()) == 1 and "=" in line[:20])
            )
            if suspicious:
                print(f"[hint] '{line}' looks like a command fragment. "
                      f"Commands start with '/' -- try /help.")
                continue

            try:
                self._chat(line)
            except KeyboardInterrupt:
                # Streaming cancellation: keep the REPL alive; the partial
                # answer is discarded and history stays uncorrupted.
                print("\n[cancelled]")
                continue


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="codelore CLI (Phases 1-4)")
    parser.add_argument("workspace", nargs="?", help="Workspace path (default: cwd)")
    args = parser.parse_args(argv)
    ws = Path(args.workspace).expanduser().resolve() if args.workspace else Path.cwd()
    if not ws.is_dir():
        print(f"ERROR: not a directory: {ws}", file=sys.stderr)
        return 2
    app = Repl(ws)
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
