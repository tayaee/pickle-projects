"""A one-page local dashboard for the dataset and the reward stack.

Serves, at ``http://127.0.0.1:<port>/``:

* each built dataset family, its row counts and the validation result recorded when it
  was built;
* the reward probes from :mod:`eval_local`, so a broken verifier is visible before a
  Halo run is launched;
* a short explanation of what a degenerate GRPO group means.

``/api/summary`` returns the same data as JSON. Nothing is trained here and nothing
leaves the machine.

Run it through ``start.sh`` (which also keeps a pid file and a log), or directly::

    python3 src/dashboard.py --port 4112

Standard library only.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eval_local  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = PROJECT_ROOT / "data"

STYLE = """
:root { color-scheme: light dark; }
body { font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
       margin: 0 auto; max-width: 62rem; padding: 2rem 1.25rem 4rem; line-height: 1.5; }
h1 { font-size: 1.6rem; margin-bottom: 0.25rem; }
h2 { font-size: 1.15rem; margin-top: 2rem; border-bottom: 1px solid #8884; padding-bottom: 0.3rem; }
p.lede { color: #888; margin-top: 0; }
table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
th, td { text-align: left; padding: 0.35rem 0.6rem; border-bottom: 1px solid #8883; }
th { font-weight: 600; color: #888; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
.pass { color: #17803d; font-weight: 600; }
.fail { color: #b42318; font-weight: 600; }
code { background: #88888822; padding: 0.1rem 0.35rem; border-radius: 4px; }
footer { margin-top: 3rem; color: #888; font-size: 0.85rem; }
"""


def collect(data_root: Path, limit: int) -> dict[str, Any]:
    checks, summary = eval_local.run_probes(data_root, limit)
    return {
        "summary": eval_local.summarize(data_root),
        "probes": {"summary": summary, "checks": checks},
    }


def render(payload: dict[str, Any]) -> str:
    families = payload["summary"]["families"]
    checks = payload["probes"]["checks"]
    probe_summary = payload["probes"]["summary"]

    family_rows = []
    for name, info in families.items():
        if not info["present"]:
            family_rows.append(
                f"<tr><td>{html.escape(name)}</td><td colspan=3>not built "
                f"(<code>python3 src/build_dataset.py</code>)</td></tr>"
            )
            continue
        ok = info["validation_ok"]
        family_rows.append(
            "<tr>"
            f"<td>{html.escape(name)}</td>"
            f"<td class=num>{info['train_rows']}</td>"
            f"<td class=num>{info['test_rows']}</td>"
            f"<td class={'pass' if ok else 'fail'}>{'clean' if ok else 'problems recorded'}</td>"
            "</tr>"
        )

    check_rows = []
    for check in checks:
        mark = "pass" if check["ok"] else "fail"
        label = "PASS" if check["ok"] else "FAIL"
        check_rows.append(
            "<tr>"
            f"<td>{html.escape(check['case'])}</td>"
            f"<td class=num>{check['expected']:.2f}</td>"
            f"<td class=num>{check['actual']:.2f}</td>"
            f"<td class={mark}>{label}</td>"
            "</tr>"
        )

    failed = probe_summary["failed"]
    banner = (
        f"<p class={'pass' if failed == 0 else 'fail'}>"
        f"{probe_summary['passed']}/{probe_summary['checks']} reward checks passed"
        f"{'' if failed == 0 else f' / {failed} failed'}</p>"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>halo-2026-grpo | local check</title>
<style>{STYLE}</style>
</head>
<body>
<h1>halo-2026-grpo</h1>
<p class="lede">Local check only. Nothing here trains a model or calls Halo.</p>

<h2>Datasets</h2>
<table>
<thead><tr><th>Family</th><th>Train rows</th><th>Test rows</th><th>Validation</th></tr></thead>
<tbody>{''.join(family_rows)}</tbody>
</table>

<h2>Reward stack</h2>
{banner}
<table>
<thead><tr><th>Case</th><th>Expected</th><th>Actual</th><th>Result</th></tr></thead>
<tbody>{''.join(check_rows)}</tbody>
</table>

<h2>Reading a GRPO group</h2>
<p>One prompt produces <code>num_generations</code> completions. The advantage of each is
its reward minus the group mean, divided by the group spread. A group where every
completion earns the same reward therefore has zero advantage on every row and trains
nothing: on a binary reward that means every completion failed, or every one passed.
The failure mode to watch in a Halo run is <code>frac_reward_zero_std</code> staying near 1.</p>

<footer>JSON: <a href="/api/summary">/api/summary</a> &middot; dataset root:
<code>{html.escape(payload["summary"]["data_root"])}</code></footer>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    data_root: Path = DEFAULT_DATA
    limit: int = 3

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        path = self.path.split("?", 1)[0]
        try:
            payload = collect(self.data_root, self.limit)
        except Exception as error:  # keep the dashboard alive and show the reason
            message = f"dashboard error: {type(error).__name__}: {error}"
            self._send(500, html.escape(message).encode("utf-8"), "text/plain; charset=utf-8")
            return

        if path in {"/", "/index.html"}:
            self._send(200, render(payload).encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/summary":
            body = json.dumps(payload, indent=2, default=str).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        elif path == "/healthz":
            self._send(200, b"ok\n", "text/plain; charset=utf-8")
        else:
            self._send(404, b"not found\n", "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write(f"{self.address_string()} {fmt % args}\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local dataset and reward dashboard.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4112)
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--limit", type=int, default=3, help="dataset rows probed per family")
    args = parser.parse_args(argv)

    Handler.data_root = Path(args.data).resolve()
    Handler.limit = args.limit
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"dashboard on http://{args.host}:{args.port} (data: {Handler.data_root})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
