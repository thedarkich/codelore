# codelore for VS Code

Thin, zero-dependency VS Code companion for [`codelore`](https://github.com/thedarkich/codelore) (**Obsidian for Codebases**).

## Features

- **Embedded Minimal-Obsidian Vault (`codelore: Open Codebase Vault`)** — launches `codelore ui --no-open` locally and opens the Global Graph, Spatial JSON Canvas, Living DeepWiki, and Lore Notes right beside your editor.
- **Live Blast-Radius Status Bar** — shows direct dependents and impacted tests for your active file in real time; click to jump directly to its Vault document and Local Graph.
- **1-Click Native MCP Setup (`codelore: Connect VS Code MCP`)** — writes `.vscode/mcp.json` (`servers` + `stdio`) so VS Code Copilot Agent Mode gets all 15 zero-dependency `codelore` tools automatically.
- **PR Blast-Radius & Health Preview (`codelore: Show PR Blast-Radius & Health Report`)** — renders the current working-tree blast radius, architecture grade, and minimal `pytest` command in a side-by-side Markdown tab.

## Quick Start

1. Install the Python engine once:
   ```bash
   pip install codelore
   ```
2. Open `vscode-extension/` in VS Code and press **F5** (Extension Development Host), or package it locally:
   ```bash
   cd vscode-extension
   npx @vscode/vsce package
   code --install-extension codelore-vscode-2.4.0.vsix
   ```
