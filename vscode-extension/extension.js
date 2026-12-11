// Thin zero-dependency VS Code extension for codelore (v2.4.0)
// Spawns `codelore ui --no-open`, embeds the Minimal-Obsidian Vault inside VS Code,
// shows a live Blast-Radius status bar for the active file, and writes .vscode/mcp.json.
'use strict';

const vscode = require('vscode');
const cp = require('child_process');
const path = require('path');

let serverProc = null;
let serverUrl = null;
let statusBarItem = null;
let impactTimer = null;

function getWorkspaceRoot() {
  const folders = vscode.workspace.workspaceFolders;
  return folders && folders.length ? folders[0].uri.fsPath : null;
}

function getCliCommand() {
  const cfg = vscode.workspace.getConfiguration('codelore');
  const raw = String(cfg.get('executable') || 'codelore').trim();
  const parts = raw.split(/\s+/).filter(Boolean);
  return { bin: parts[0] || 'codelore', prefix: parts.slice(1) };
}

function runCli(args, cwd) {
  const { bin, prefix } = getCliCommand();
  return new Promise((resolve, reject) => {
    cp.execFile(bin, [...prefix, ...args], { cwd, maxBuffer: 4 * 1024 * 1024 }, (err, stdout, stderr) => {
      if (err) {
        reject(new Error((stderr || err.message || '').trim()));
      } else {
        resolve(stdout);
      }
    });
  });
}

function ensureServer(cwd) {
  if (serverProc && serverUrl) {
    return Promise.resolve(serverUrl);
  }
  const cfg = vscode.workspace.getConfiguration('codelore');
  const port = Number(cfg.get('port') || 8765);
  const { bin, prefix } = getCliCommand();

  return new Promise((resolve, reject) => {
    const proc = cp.spawn(bin, [...prefix, 'ui', cwd, '--port', String(port), '--no-open'], {
      cwd,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    serverProc = proc;
    let settled = false;
    let errBuf = '';

    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        reject(new Error('Timed out waiting for codelore ui server. Ensure codelore is installed (pip install codelore).'));
      }
    }, 10000);

    proc.stdout.on('data', (chunk) => {
      const text = chunk.toString('utf8');
      const m = text.match(/http:\/\/127\.0\.0\.1:\d+\//);
      if (m && !settled) {
        settled = true;
        clearTimeout(timer);
        serverUrl = m[0];
        resolve(serverUrl);
      }
    });

    proc.stderr.on('data', (chunk) => {
      errBuf += chunk.toString('utf8');
    });

    proc.on('exit', () => {
      serverProc = null;
      serverUrl = null;
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        reject(new Error(errBuf.trim() || 'codelore ui exited before binding.'));
      }
    });
  });
}

async function openVault(queryParams = '') {
  const cwd = getWorkspaceRoot();
  if (!cwd) {
    vscode.window.showWarningMessage('codelore: Open a folder or workspace first.');
    return;
  }
  try {
    const base = await ensureServer(cwd);
    const targetUrl = queryParams ? `${base}?${queryParams}` : base;
    const panel = vscode.window.createWebviewPanel(
      'codeloreVault',
      'codelore Vault',
      vscode.ViewColumn.Beside,
      { enableScripts: true, retainContextWhenHidden: true }
    );
    panel.webview.html = `<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8" /><style>html,body,iframe{margin:0;padding:0;width:100%;height:100%;border:0;overflow:hidden;background:#14161a;}</style></head>
<body><iframe src="${targetUrl}" allow="clipboard-read; clipboard-write"></iframe></body>
</html>`;
  } catch (err) {
    vscode.window.showErrorMessage(`codelore: ${err.message}`);
  }
}

function scheduleBlastUpdate(editor) {
  if (!statusBarItem) return;
  const cfg = vscode.workspace.getConfiguration('codelore');
  if (!cfg.get('showBlastStatusBar')) {
    statusBarItem.hide();
    return;
  }
  const cwd = getWorkspaceRoot();
  if (!cwd || !editor || editor.document.uri.scheme !== 'file') {
    statusBarItem.hide();
    return;
  }
  const rel = path.relative(cwd, editor.document.uri.fsPath).replace(/\\/g, '/');
  if (!rel || rel.startsWith('..')) {
    statusBarItem.hide();
    return;
  }
  clearTimeout(impactTimer);
  impactTimer = setTimeout(async () => {
    try {
      const raw = await runCli(['impact', cwd, rel, '--json'], cwd);
      const data = JSON.parse(raw);
      const deps = (data.direct_dependents || []).length;
      const tests = (data.affected_tests || []).length;
      const risk = String(data.risk_level || 'low');
      statusBarItem.text = `$(type-hierarchy) codelore: ${deps} deps · ${tests} tests`;
      statusBarItem.tooltip = `Blast radius for ${rel} (${risk} risk). Click to open in codelore Vault.`;
      statusBarItem.show();
    } catch (_) {
      statusBarItem.hide();
    }
  }, 450);
}

function activate(context) {
  statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
  statusBarItem.command = 'codelore.openActiveFileInVault';
  context.subscriptions.push(statusBarItem);

  context.subscriptions.push(
    vscode.commands.registerCommand('codelore.openVault', () => openVault('')),
    vscode.commands.registerCommand('codelore.openActiveFileInVault', () => {
      const cwd = getWorkspaceRoot();
      const ed = vscode.window.activeTextEditor;
      if (cwd && ed && ed.document.uri.scheme === 'file') {
        const rel = path.relative(cwd, ed.document.uri.fsPath).replace(/\\/g, '/');
        if (rel && !rel.startsWith('..')) {
          return openVault(`file=${encodeURIComponent(rel)}`);
        }
      }
      return openVault('');
    }),
    vscode.commands.registerCommand('codelore.writeMcp', async () => {
      const cwd = getWorkspaceRoot();
      if (!cwd) {
        vscode.window.showWarningMessage('codelore: Open a folder or workspace first.');
        return;
      }
      try {
        await runCli(['setup', 'vscode', '--workspace', cwd, '--write'], cwd);
        vscode.window.showInformationMessage('codelore: Connected 15 MCP tools in .vscode/mcp.json');
      } catch (err) {
        vscode.window.showErrorMessage(`codelore setup failed: ${err.message}`);
      }
    }),
    vscode.commands.registerCommand('codelore.prReport', async () => {
      const cwd = getWorkspaceRoot();
      if (!cwd) {
        vscode.window.showWarningMessage('codelore: Open a folder or workspace first.');
        return;
      }
      try {
        const md = await runCli(['pr-report', cwd], cwd);
        const doc = await vscode.workspace.openTextDocument({ content: md, language: 'markdown' });
        await vscode.window.showTextDocument(doc, vscode.ViewColumn.Beside);
      } catch (err) {
        vscode.window.showErrorMessage(`codelore pr-report failed: ${err.message}`);
      }
    }),
    vscode.commands.registerCommand('codelore.review', async () => {
      const cwd = getWorkspaceRoot();
      if (!cwd) {
        vscode.window.showWarningMessage('codelore: Open a folder or workspace first.');
        return;
      }
      try {
        const md = await runCli(['review', cwd], cwd);
        const doc = await vscode.workspace.openTextDocument({ content: md, language: 'markdown' });
        await vscode.window.showTextDocument(doc, vscode.ViewColumn.Beside);
      } catch (err) {
        vscode.window.showErrorMessage(`codelore review failed: ${err.message}`);
      }
    }),
    vscode.commands.registerCommand('codelore.exportObsidian', async () => {
      const cwd = getWorkspaceRoot();
      if (!cwd) {
        vscode.window.showWarningMessage('codelore: Open a folder or workspace first.');
        return;
      }
      try {
        const raw = await runCli(['export-obsidian', cwd, '--json'], cwd);
        const res = JSON.parse(raw);
        vscode.window.showInformationMessage(
          `codelore: Exported ${res.notes_written} Obsidian notes + Architecture.canvas to ${res.output_dir}`
        );
      } catch (err) {
        vscode.window.showErrorMessage(`codelore export-obsidian failed: ${err.message}`);
      }
    }),
    vscode.window.onDidChangeActiveTextEditor((ed) => scheduleBlastUpdate(ed))
  );

  if (vscode.window.activeTextEditor) {
    scheduleBlastUpdate(vscode.window.activeTextEditor);
  }
}

function deactivate() {
  clearTimeout(impactTimer);
  if (serverProc) {
    serverProc.kill();
    serverProc = null;
    serverUrl = null;
  }
}

module.exports = { activate, deactivate };
