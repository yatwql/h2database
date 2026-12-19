#!/usr/bin/env python3
"""Web entry point: a single page plus a JSON API over the shared actions.

  python app/web.py --port 8080

Routes:
  GET  /                    minimal HTML console (buttons per action)
  GET  /api/status          JSON: book + LLM status
  POST /api/run             JSON {"action": "...", "prompt": "..."} -> {"code", "output"}
  POST /api/reports/content JSON {"book", "edition"} -> {"code", "output"} (full report)
  GET  /api/snapshots       JSON: the current book's snapshots -> {"snapshots": [...]}
  POST /api/snapshots       JSON {"kind", "label", "force", "suffix"} -> {"code", "output"}
  POST /api/snapshots/delete    JSON {"label"} -> {"code", "output"} (names the trash path)
  GET  /api/snapshots/trash     JSON: what the trash holds -> {"trash": [...]}
  POST /api/snapshots/restore        JSON {"label", "force"} -> {"code", "output"}
  POST /api/snapshots/empty-trash    JSON {} -> {"code", "output"} (removes it for good)
  GET  /api/archives        JSON: the book's dated archive copies -> {"archives": [...]}
  POST /api/archives/delete     JSON {"date"} -> {"code", "output"} (names the trash path)
  GET  /api/archives/trash      JSON: what the archive trash holds -> {"trash": [...]}
  POST /api/archives/restore    JSON {"date"} -> {"code", "output"} (back on its own date)
  POST /api/archives/empty-trash     JSON {} -> {"code", "output"} (removes them for good)
  POST /api/snapshots/compare        JSON {"label"} -> {"code", "output", "report"} (the whole
                                     report plus the file it was saved to)

The snapshot routes only parse and answer: the labels, the dated names, the trash and the
`force`/`suffix` rules are `core.snapshots`', and a refusal arrives here already worded.
A refusal is answered 409 so the page can quote it and offer the overwrite.

Binds to 127.0.0.1 by default: the actions write to the repository.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import threading
import time
from http import server

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import actions, archives, menu, snapshots
from core import llm_session as _llm
from lib import _config, _errors, _fsutil, status

_fsutil.pin_stdout_utf8()

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>__APP__ · __BOOK__</title>
<style>body{font-family:system-ui;margin:2rem;max-width:52rem}
button{margin:.2rem;padding:.4rem .8rem}pre{background:#f5f5f5;padding:1rem;
white-space:pre-wrap}h2{font-size:1.1rem;margin:2rem 0 .5rem}
#report-out{max-height:40rem;overflow:auto;border:1px solid #ddd}
table{border-collapse:collapse}th,td{padding:.2rem .6rem;text-align:left;
border-bottom:1px solid #eee}#usage{font-weight:600}</style></head>
<body><h1>__APP__ · __BOOK__</h1>
<p id="startup-notice" style="color:#a00">__NOTICE__</p>
<p id="usage">本次启动 LLM：__USAGE__</p>
<p><label>书 <select id="book"></select></label>
<label>版本 <select id="edition"><option value="">main</option></select></label>
<span id="where"></span></p>
<p id="actions"></p>
<p><input id="prompt" size="50" placeholder="llm-ask 的提示词">
<button onclick="run('llm-ask')">llm-ask</button></p>
<h2>内容报告</h2>
<p><button onclick="contentReport()" style="font-weight:700"
title="生成产物与手稿的全维度分析报告">生成内容报告</button></p>
<pre id="report-out">内容报告：就绪</pre>
<h2>快照</h2>
<p><input id="snap-label" size="28" placeholder="标签（留空按日期）">
<button onclick="createSnapshot('manuscript')" title="只冻结手稿">手稿</button>
<button onclick="createSnapshot('artifacts')" title="只冻结产物（dist）">产物</button>
<button onclick="createSnapshot('pair')" title="成对冻结，两半同批">成对</button></p>
<table><thead><tr><th>标签</th><th>内容</th><th>成对</th><th>同批</th><th>文件</th><th>字节</th><th></th></tr></thead>
<tbody id="snap-rows"></tbody></table>
<pre id="snap-out">快照：就绪</pre>
<h2>归档副本</h2>
<p>每天构建留下的一份手稿／产物副本（gitignored，按保留天数自动清理）。点「移进回收站」只搬进同级的
<code>.trash/</code>，手动 mv 回来即可恢复。</p>
<table><thead><tr><th>日期</th><th>内容</th><th>文件</th><th>占用</th><th>保留</th><th></th></tr></thead>
<tbody id="archive-rows"></tbody></table>
<pre id="archive-out">归档副本：就绪</pre>
<h2>与快照比对</h2>
<p>点某一份快照的「比对」：手稿快照只比手稿，产物快照只比产物，成对的两侧都比。</p>
<pre id="compare-out">比对：就绪</pre>
<h2>回收站</h2>
<p><button onclick="emptyTrash()" title="彻底删除回收站里的所有快照">清空回收站</button></p>
<table><thead><tr><th>目录</th><th>原标签</th><th>删除于</th><th>文件</th><th>字节</th><th></th></tr></thead>
<tbody id="trash-rows"></tbody></table>
<pre id="trash-out">回收站：就绪</pre>
<pre id="out">就绪</pre>
<script>
const ACTIONS = __ACTIONS__;
document.getElementById('actions').innerHTML = Object.entries(ACTIONS)
  .map(([name, desc]) => `<button title="${desc}" onclick="run('${name}')">${name}</button>`)
  .join('');
async function loadBooks() {
  const data = await (await fetch('/api/books')).json();
  const book = document.getElementById('book');
  book.innerHTML = data.books.map(item =>
    `<option value="${item.root}"${item.root === data.current ? ' selected' : ''}>` +
    `${item.title || item.root}${item.edition ? ' · ' + item.edition : ''}</option>`).join('');
  document.getElementById('where').textContent =
    data.current ? `工作目录：${data.current}` : '';
}
loadBooks();
async function loadUsage() {
  const data = await (await fetch('/api/usage')).json();
  const compact = data.compact || '';
  const detail = compact.startsWith('本次启动：') ? compact.slice('本次启动：'.length) : compact;
  document.getElementById('usage').textContent = `本次启动 LLM：${detail || '未调用'}`;
}
async function run(action) {
  if (action === 'replan-chapters' && !confirm('重新规划章节会重写 book.toml 章节映射并备份旧章节，继续？')) return;
  if (action === 'rebuild-book' && !confirm('重建当前书籍会清空配置、手稿、基线与状态并恢复打包默认（保留书名、目录、源码与 srcref），继续？')) return;
  const out = document.getElementById('out');
  out.textContent = `运行 ${action} …`;
  const response = await fetch('/api/run', {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action, prompt: document.getElementById('prompt').value,
      force: action === 'rebuild-book',
      book: document.getElementById('book').value,
      edition: document.getElementById('edition').value})});
  const data = await response.json();
  out.textContent = `[退出码 ${data.code}]\\n${data.output}`;
  loadUsage();
}
async function contentReport() {
  const out = document.getElementById('report-out');
  out.textContent = '生成内容报告 …';
  try {
    const data = await snapshotPost('/api/reports/content', {
      book: document.getElementById('book').value,
      edition: document.getElementById('edition').value});
    out.textContent = `[退出码 ${data.code}]\\n${data.output}`;
  } catch (err) {
    out.textContent = `内容报告请求失败：${err}`;
  }
  loadUsage();
}
const KIND_TEXT = {manuscript: '手稿', artifacts: '产物', pair: '成对'};
const BATCH_TEXT = {true: '同批', false: '不同批'};
const HOLD_TEXT = {manuscript: '手稿', dist: '产物'};
async function loadArchives() {
  const data = await (await fetch('/api/archives')).json();
  document.getElementById('archive-rows').innerHTML = data.archives.map(one =>
    `<tr><td>${one.date}</td>` +
    `<td>${(one.kinds || []).map(k => HOLD_TEXT[k] || k).join(' + ') || '（空）'}</td>` +
    `<td>${one.files}</td><td>${(one.bytes / 1048576).toFixed(1)} MB</td>` +
    `<td>${one.retention_days} 天</td>` +
    `<td><button onclick="deleteArchive('${one.date}')">移进回收站</button></td></tr>`
  ).join('') || '<tr><td colspan="6">还没有归档副本</td></tr>';
}
async function deleteArchive(date) {
  if (!confirm(`把 ${date} 这一份归档移进回收站？（可以手动 mv 回来）`)) return;
  const data = await snapshotPost('/api/archives/delete', {date});
  document.getElementById('archive-out').textContent = data.output;
  loadArchives();
}
async function loadSnapshots() {
  const data = await (await fetch('/api/snapshots')).json();
  document.getElementById('snap-rows').innerHTML = data.snapshots.map(one =>
    `<tr><td>${one.label}</td><td>${KIND_TEXT[one.kind] || one.holds}</td>` +
    `<td>${one.companions.length ? one.companions.join('、') : '单边'}</td>` +
    `<td>${one.batch_agrees === null ? '—' : BATCH_TEXT[one.batch_agrees]}</td>` +
    `<td>${one.files}</td><td>${one.bytes}</td>` +
    `<td><button onclick="compareSnapshot('${one.label}')">比对</button>` +
    `<button onclick="deleteSnapshot('${one.label}')">删除</button></td></tr>`
  ).join('') || '<tr><td colspan="7">还没有快照</td></tr>';
}
async function compareSnapshot(label) {
  const out = document.getElementById('compare-out');
  out.textContent = `与 ${label} 比对 …`;
  const data = await snapshotPost('/api/snapshots/compare', {label});
  out.textContent = data.report ? `${data.output}\n报告文件：${data.report}` : data.output;
}
async function snapshotPost(path, body) {
  const response = await fetch(path, {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  return await response.json();
}
async function createSnapshot(kind) {
  const out = document.getElementById('snap-out');
  const label = document.getElementById('snap-label').value;
  out.textContent = `建立${KIND_TEXT[kind]}快照 …`;
  let data = await snapshotPost('/api/snapshots', {kind, label});
  if (data.code === 2) {
    // 服务拒绝了这次建立（多半是同名标签）；原话给操作者看，再问要不要覆盖
    if (!confirm(`${data.output}\\n用同一个标签覆盖？（旧的先移进回收站）`)) {
      out.textContent = data.output;
      return;
    }
    data = await snapshotPost('/api/snapshots', {kind, label, force: true});
  }
  out.textContent = data.output;
  loadSnapshots();
loadArchives();
}
async function deleteSnapshot(label) {
  const out = document.getElementById('snap-out');
  if (!confirm(`把快照 ${label} 移进回收站？（不会删除，可以手工移回来）`)) {
    return;
  }
  const data = await snapshotPost('/api/snapshots/delete', {label});
  out.textContent = data.output;
  loadSnapshots();
}
async function loadTrash() {
  const data = await (await fetch('/api/snapshots/trash')).json();
  document.getElementById('trash-rows').innerHTML = data.trash.map(one =>
    `<tr><td>${one.entry}</td><td>${one.label}</td><td>${one.deleted_at || '—'}</td>` +
    `<td>${one.files}</td><td>${one.bytes}</td>` +
    `<td><button onclick="restoreSnapshot('${one.entry}')">恢复</button></td></tr>`
  ).join('') || '<tr><td colspan="6">回收站是空的</td></tr>';
}
async function restoreSnapshot(entry) {
  const out = document.getElementById('trash-out');
  let data = await snapshotPost('/api/snapshots/restore', {label: entry});
  if (data.code === 2) {
    // 同名快照又在书里了：服务拒绝，原话给操作者，再问要不要把现在那份移走
    if (!confirm(`${data.output}\n把现在那份移进回收站再恢复？`)) {
      out.textContent = data.output;
      return;
    }
    data = await snapshotPost('/api/snapshots/restore', {label: entry, force: true});
  }
  out.textContent = data.output;
  loadSnapshots();
  loadTrash();
}
async function emptyTrash() {
  const out = document.getElementById('trash-out');
  if (!confirm('彻底删除回收站里的所有快照？这一步不能撤销。')) {
    return;
  }
  const data = await snapshotPost('/api/snapshots/empty-trash', {});
  out.textContent = data.output;
  loadTrash();
}
loadUsage();
loadSnapshots();
loadTrash();
</script></body></html>
"""

# Which action creates which kind of snapshot. The names are the action table's, and the
# map itself lives in the menu model, so the page-visible kind and the CLI action cannot
# drift into two vocabularies.
SNAPSHOT_KINDS = menu.SNAPSHOT_KINDS

# A snapshot action's exit code -> the HTTP status its answer carries: 0 ran, 2 refused by
# the service (the page quotes that sentence and offers the overwrite), anything else is a
# fault of this console rather than of the request.
STATUS_FOR_CODE = {0: 200, 2: 409}


# One action at a time: `core.actions` binds the chosen book on a module global,
# so concurrent requests that name different books would otherwise cross.
ACTION_LOCK = threading.Lock()
STARTUP_NOTES: list[str] = []


def _notice_html() -> str:
    if not STARTUP_NOTES:
        return ""
    return html.escape("；".join(STARTUP_NOTES))


def _book_banner() -> str:
    """The book this console serves, for the page title.

    Two consoles can be open on two books; the title is what tells them apart
    before any action runs.
    """
    cfg = _config.current()
    title = html.escape(cfg.title or os.path.basename(cfg.root))
    version = html.escape(cfg.version or "")
    return f"{title}（v{version}）" if version else title


def usage_payload() -> dict:
    """Cumulative session LLM usage for the page and its `/api/usage` route."""
    try:
        compact = _llm.session_compact()
        full = _llm.session_summary()
        totals = _llm.session_totals()
    except Exception:
        compact = "本次启动：—"
        full = "本次启动：—"
        totals = {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "tokens": 0,
            "cost": 0.0,
            "currency": "CNY",
        }
    return {"compact": compact, "full": full, "totals": totals}


def _usage_detail() -> str:
    compact = usage_payload()["compact"]
    prefix = "本次启动："
    return compact[len(prefix) :] if compact.startswith(prefix) else compact


def _remember_choice(book: str) -> None:
    """Keep the Web's latest book choice as the container default for non-interactive tools."""
    if not book:
        return
    from core import book_choice

    book_choice.remember(book)


def book_choices() -> dict:
    """Books this console can work on, plus the one it started with."""
    active = _config.current().root
    books = []
    for root in _config.candidate_books(active):
        # `config` is the book's directory name: with one book per directory it is
        # what tells two identically titled books apart
        entry = {"root": root, "title": "", "version": "", "config": os.path.basename(root)}
        try:
            cfg = _config.Config(root)
            entry["title"] = cfg.title
            entry["version"] = cfg.version
        # 一本配置读不出的书仍要出现在列表里，只是没有标题与版本
        except _config.ConfigError:
            pass
        books.append(entry)
    return {"current": active, "books": books}


class Handler(server.BaseHTTPRequestHandler):
    """Serve the console page and the JSON API."""

    def _send(self, code: int, body: str, content_type: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, code: int, payload: dict) -> None:
        self._send(code, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    def _body(self) -> dict | None:
        """The request's JSON object, or None after answering 400 itself."""
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"code": 2, "output": "invalid JSON"})
            return None
        if not isinstance(payload, dict):
            self._json(400, {"code": 2, "output": "the body must be a JSON object"})
            return None
        return payload

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            page = (
                PAGE.replace("__ACTIONS__", json.dumps(actions.ACTIONS, ensure_ascii=False))
                .replace("__APP__", _config.app_title())
                .replace("__BOOK__", _book_banner())
                .replace("__NOTICE__", _notice_html())
                .replace("__USAGE__", html.escape(_usage_detail()))
            )
            self._send(200, page, "text/html; charset=utf-8")
        elif self.path == "/api/books":
            self._json(200, book_choices())
        elif self.path == "/api/snapshots":
            self._json(200, {"snapshots": snapshots.list_snapshots()})
        elif self.path == "/api/snapshots/trash":
            self._json(200, {"trash": snapshots.list_trash()})
        elif self.path == "/api/archives":
            self._json(200, {"archives": archives.list_archives()})
        elif self.path == "/api/archives/trash":
            self._json(200, {"trash": archives.trash()})
        elif self.path == "/api/status":
            code, text = actions.run("status")
            self._json(200, {"code": code, "output": text})
        elif self.path == "/api/usage":
            self._json(200, usage_payload())
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        if self.path == "/api/run":
            self._post_run()
        elif self.path == "/api/reports/content":
            self._post_content_report()
        elif self.path == "/api/snapshots":
            self._post_snapshot()
        elif self.path == "/api/snapshots/delete":
            self._post_snapshot_delete()
        elif self.path == "/api/snapshots/restore":
            self._post_snapshot_restore()
        elif self.path == "/api/snapshots/empty-trash":
            self._run_snapshot("snapshot-empty-trash")
        elif self.path == "/api/snapshots/compare":
            self._post_snapshot_compare()
        elif self.path == "/api/archives/delete":
            self._post_archive_delete()
        elif self.path == "/api/archives/restore":
            self._run_archive("archive-restore", "date")
        elif self.path == "/api/archives/empty-trash":
            self._run_archive("archive-empty-trash")
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def _run_archive(self, action: str, field: str = "") -> None:
        """Run one archive verb; `field` names the payload key it takes, if any."""
        payload = self._body() if field else {}
        if payload is None:
            return
        kwargs = {field: str(payload.get(field, "") or "")} if field else {}
        code, text = actions.run(action, **kwargs)
        self._json(200, {"code": code, "output": text})

    def _post_archive_delete(self) -> None:
        """Move one dated archive into the trash; the answer names where it went."""
        payload = self._body()
        if payload is None:
            return
        date = str(payload.get("date", "") or "")
        code, text = actions.run("archive-delete", date=date)
        self._json(200, {"code": code, "output": text})

    def _post_snapshot(self) -> None:
        """Create one snapshot of the kind asked for, passing the two switches on."""
        payload = self._body()
        if payload is None:
            return
        kind = str(payload.get("kind", "") or "")
        action = SNAPSHOT_KINDS.get(kind)
        if action is None:
            self._json(400, {"code": 2, "output": f"未知的快照类型：{kind}"})
            return
        self._run_snapshot(
            action,
            label=str(payload.get("label", "") or ""),
            force=bool(payload.get("force")),
            suffix=bool(payload.get("suffix")),
        )

    def _post_snapshot_delete(self) -> None:
        """Move one snapshot into the trash; the answer names where it now sits."""
        payload = self._body()
        if payload is None:
            return
        self._run_snapshot("snapshot-delete", label=str(payload.get("label", "") or ""))

    def _post_snapshot_restore(self) -> None:
        """Put one trashed snapshot back; `force` moves a live copy of it aside first."""
        payload = self._body()
        if payload is None:
            return
        self._run_snapshot(
            "snapshot-restore",
            label=str(payload.get("label", "") or ""),
            force=bool(payload.get("force")),
        )

    def _post_snapshot_compare(self) -> None:
        """Compare with one snapshot and answer with the report and where it was saved.

        The side is the snapshot's own; this route does not know which one applies,
        which is why it passes only the label on.
        """
        payload = self._body()
        if payload is None:
            return
        label = str(payload.get("label", "") or "")
        try:
            with ACTION_LOCK:
                detail = actions.snapshot_compare_detail(label)
        except Exception as exc:
            self._json(500, {"code": 1, "output": f"{type(exc).__name__}: {exc}", "report": ""})
            return
        self._json(
            STATUS_FOR_CODE.get(detail["code"], 500),
            {"code": detail["code"], "output": detail["text"], "report": detail["report"]},
        )

    def _run_snapshot(self, action: str, **kwargs) -> None:
        """Run one snapshot action in the guarded place and answer with its verdict.

        The action's own sentence is the answer, word for word: on a taken label it says
        so and the page quotes it back to the operator, who is the only one deciding
        between overwriting and renaming.
        """
        try:
            with ACTION_LOCK:
                code, text = actions.run(action, **kwargs)
        except Exception as exc:
            self._json(500, {"code": 1, "output": f"{type(exc).__name__}: {exc}"})
            return
        self._json(STATUS_FOR_CODE.get(code, 500), {"code": code, "output": text})

    def _post_run(self) -> None:
        payload = self._body()
        if payload is None:
            return
        action = str(payload.get("action", ""))
        book = str(payload.get("book", "") or "")
        if book and not _config.config_file_of(book):
            self._json(400, {"code": 2, "output": f"没有找到 book.toml：{book}"})
            return
        _remember_choice(book)
        if action == "llm-ask":
            kwargs = {"prompt": str(payload.get("prompt", ""))}
        elif action in actions.ANALYZE_ACTIONS:
            kwargs = {"refresh": bool(payload.get("refresh")), "force": bool(payload.get("force"))}
        elif action in ("sync-templates", "rebuild-book"):
            kwargs = {"force": bool(payload.get("force"))}
        else:
            kwargs = {}
        # The active book is process state, so two requests that pick different
        # books must not interleave: one action runs to completion first.
        started = time.perf_counter()
        try:
            with ACTION_LOCK:
                code, text = actions.run(
                    action, book=book, edition=str(payload.get("edition", "") or ""), **kwargs
                )
        except Exception as exc:
            code, text = 1, f"{type(exc).__name__}: {exc}"
        # the same block the log and the TUI show: what was read, what came out
        elapsed = time.perf_counter() - started
        block = status.render(code == 0, action, elapsed, code)
        text = f"{text}\n{block}" if text.strip() else block
        self._json(200, {"code": code, "output": text})

    def _post_content_report(self) -> None:
        """Run the content report in the guarded place and answer with the whole text."""
        payload = self._body()
        if payload is None:
            return
        book = str(payload.get("book", "") or "")
        if book and not _config.config_file_of(book):
            self._json(400, {"code": 2, "output": f"没有找到 book.toml：{book}"})
            return
        _remember_choice(book)
        try:
            with ACTION_LOCK:
                code, text = actions.run(
                    "content-report",
                    book=book,
                    edition=str(payload.get("edition", "") or ""),
                )
        except Exception as exc:
            self._json(500, {"code": 1, "output": f"{type(exc).__name__}: {exc}"})
            return
        self._json(200, {"code": code, "output": text})

    def log_message(self, format: str, *args) -> None:
        sys.stderr.write("%s\n" % (format % args))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--book", default="", help="book root to serve")
    parser.add_argument("--edition", default="", help="manuscript edition to serve")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    from core import book_choice

    global STARTUP_NOTES
    STARTUP_NOTES = book_choice.cleanup_stale(out=sys.stderr)
    try:
        _config.current()
    except _config.ConfigError:
        from core import book_choice

        chosen = book_choice.resolve(args.book) or next(
            (entry["root"] for entry in book_choice.entries()), ""
        )
        if not chosen:
            print("error: 书库中没有书", file=sys.stderr)
            return 2
        os.environ["BOOK_ROOT"] = chosen
        book_choice.remember(chosen)
        _config.reset(_config.Config(chosen))

    _llm.session_start()
    httpd = None
    try:
        httpd = server.ThreadingHTTPServer((args.host, args.port), Handler)
        print(f"books toolchain on http://{args.host}:{args.port} (Ctrl+C 退出)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nbye")
        finally:
            httpd.server_close()
    finally:
        _llm.log_session_usage()
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
