#!/usr/bin/env python3
"""Writes the pages of the site from the measurements.

Reads results/<tag>/summary.json and meta.json (one folder per Orbita release, written by k6/run_all.py).
Writes docs/versions/<tag>.md, docs/versions/index.md and docs/comparison.md, and the version entries of the `nav`
in zensical.toml. The pages are generated: change the numbers by measuring again, and the text here.
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"

TE_SCENARIOS = [
    ("te_plaintext", "Plaintext"),
    ("te_json", "JSON serialization"),
    ("te_db", "Single query"),
    ("te_queries", "20 queries"),
    ("te_fortunes", "Fortunes (HTML)"),
    ("te_updates", "20 updates"),
]
SQLITE_SCENARIOS = [
    ("1_baseline", "Baseline (ping and user lookup)"),
    ("2_db_read", "Database read (paginated join)"),
    ("3_db_write", "Database write (validated insert)"),
    ("4_ssr", "SSR HTML (50 rows)"),
    ("5a_cache_hit", "Cache hit"),
    ("5b_cache_miss", "Cache miss (aggregate query)"),
    ("6_cpu_crypto", "CPU (100 KB JSON and SHA-256)"),
    ("7_saturation_soak", "Saturation to 500 users, then soak"),
]
GROUPS = [
    ("PostgreSQL, TechEmpower-style", TE_SCENARIOS),
    ("SQLite, application scenarios", SQLITE_SCENARIOS),
]
SCENARIOS = TE_SCENARIOS + SQLITE_SCENARIOS

# Pages without siblings hide the empty side menu so the content uses the width.
FM = "---\nhide:\n  - navigation\n---\n\n"
NAV_BEGIN = "    # BEGIN VERSIONS"
NAV_END = "    # END VERSIONS"


def version_key(tag):
    return tuple(int(n) for n in re.findall(r"\d+", tag))


def releases():
    """Tags that have a summary, newest first."""
    tags = [p.parent.name for p in RESULTS.glob("v*/summary.json") if re.fullmatch(r"v\d+\.\d+\.\d+", p.parent.name)]
    return sorted(tags, key=version_key, reverse=True)


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def num(v, digits=0):
    return f"{v:,.{digits}f}"


def spread(s):
    """The relative spread of the rate over the runs: how far to trust the third digit."""
    cv = s.get("rps_cv_pct")
    return "" if cv is None else f" ±{cv:g}%"


def meta_table(meta):
    if not meta:
        return "_No `meta.json`: the machine and the tool versions were not recorded for this measurement._\n"
    runs = ""
    if meta.get("repetitions"):
        runs = f"warm-up {meta.get('warmup')}, then {meta.get('repetitions')} runs of {meta.get('bench_duration')} (median)"
    rows = [
        ("Date", meta.get("date")),
        ("Orbita", meta.get("orbita")),
        ("Orbita source commit", (f"`{meta['orbita_commit']}`" if meta.get("orbita_commit") else None)),
        ("Load generator", meta.get("k6")),
        ("Docker", meta.get("docker")),
        ("CPUs / memory of the Docker VM", f"{meta.get('docker_cpus')} / {int(meta.get('docker_memory_bytes') or 0) / 2**30:.1f} GiB"),
        ("Host", meta.get("host")),
        ("Limits per stack", meta.get("limits")),
        ("PostgreSQL", meta.get("postgres")),
        ("Images measured", ", ".join(f"{k} `{v}`" for k, v in (meta.get("images") or {}).items())),
        ("Each scenario", runs or (f"{meta['bench_duration']}, one run" if meta.get("bench_duration") else None)),
        ("Soak", meta.get("soak_duration")),
    ]
    out = ["| | |", "| :--- | :--- |"]
    out += [f"| {k} | {v} |" for k, v in rows if v]
    return "\n".join(out) + "\n"


def scenario_table(stack, scenarios):
    out = [
        "| Scenario | Requests/s | p50 | p95 | p99 | Errors | Peak RAM |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for sid, label in scenarios:
        s = stack.get("scenarios", {}).get(sid)
        if not s or "rps" not in s:
            continue
        out.append(
            f"| {label} | {num(s['rps'])}{spread(s)} | {num(s['p50_ms'], 1)} ms | {num(s['p95_ms'], 1)} ms | "
            f"{num(s['p99_ms'], 1)} ms | {s['err_pct']}% | {num(s['peak_mem_mib'], 1)} MiB |"
        )
    return "\n".join(out) + "\n" if len(out) > 2 else ""


def footprint(stack):
    f = stack.get("footprint", {})
    return (
        f"- Image: **{f.get('image_size', '?')}**\n"
        f"- Cold start to the first `200 OK`: **{num(f.get('cold_start_ms', 0))} ms**\n"
        f"- Idle RAM: **{num(f.get('idle_mem_mib', 0), 1)} MiB**; peak under load: **{num(f.get('peak_mem_mib', 0), 1)} MiB**\n"
    )


# ---- charts: inline SVG, coloured by CSS classes so they follow the light and dark palette ----

def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;")


def compact(v):
    return f"{v/1000:.1f}k" if v >= 10000 else f"{v:,.0f}"


def chart_box(title, body, legend=None):
    leg = ""
    if legend:
        leg = '<div class="legend">' + "".join(f'<span><i class="s{i}"></i>{esc(n)}</span>' for i, n in legend) + "</div>"
    # One line per element: a blank line would end the HTML block in Markdown.
    return f'<div class="bench-chart"><h4>{esc(title)}</h4>{leg}{body}</div>\n'


def hbars(rows, unit="", log=False):
    """rows: [(label, [(series_index, value)])]: horizontal bars, one group per row."""
    left, right, bar, gap, gpad = 260, 70, 14, 3, 12
    vals = [v for _, bars in rows for _, v in bars if v > 0]
    top = max(vals) if vals else 1
    width = 760
    plot = width - left - right

    def length(v):
        if v <= 0:
            return 0
        if log:
            lo = min(vals)
            span = math.log10(top / lo) or 1
            return plot * (0.04 + 0.96 * math.log10(v / lo) / span)
        return plot * v / top

    y = 6
    out = []
    for label, bars in rows:
        h = len(bars) * (bar + gap) - gap
        out.append(f'<text class="lbl" x="{left - 10}" y="{y + h / 2 + 4:.0f}" text-anchor="end">{esc(label)}</text>')
        for k, (si, v) in enumerate(bars):
            yy = y + k * (bar + gap)
            w = max(length(v), 1.5)
            out.append(f'<rect class="s{si}" x="{left}" y="{yy}" width="{w:.1f}" height="{bar}" rx="3"/>')
            out.append(f'<text class="val" x="{left + w + 6:.1f}" y="{yy + bar - 3}">{compact(v)}{unit}</text>')
        y += h + gpad
    out.append(f'<line class="grid" x1="{left}" y1="0" x2="{left}" y2="{y}"/>')
    return f'<svg viewBox="0 0 {width} {y}" role="img">' + "".join(out) + "</svg>"


def throughput_chart(stack, scenarios, title):
    rows = []
    for sid, label in scenarios:
        s = stack.get("scenarios", {}).get(sid)
        if s and "rps" in s:
            rows.append((label, [(0, s["rps"])]))
    return chart_box(f"{title}: requests per second (higher is better)", hbars(rows)) if rows else ""


def latency_chart(stack, scenarios, title):
    rows = []
    for sid, label in scenarios:
        s = stack.get("scenarios", {}).get(sid)
        if s and "p50_ms" in s:
            rows.append((label, [(0, s["p50_ms"]), (1, s["p95_ms"])]))
    if not rows:
        return ""
    return chart_box(f"{title}: latency in ms (lower is better; log scale)", hbars(rows, " ms", log=True), [(0, "p50"), (1, "p95")])


def version_page(tag):
    summary = load(RESULTS / tag / "summary.json")
    meta = load(RESULTS / tag / "meta.json")
    stack = summary.get("orbita", {})
    text = [f"# Orbita {tag}\n", "## Measured on\n", meta_table(meta), "## Footprint\n", footprint(stack)]
    for title, scenarios in GROUPS:
        table = scenario_table(stack, scenarios)
        if not table:
            continue
        text += [f"## {title}\n", throughput_chart(stack, scenarios, title), latency_chart(stack, scenarios, title), table]
    text.append(
        "\nThe number after ± is the spread of the requests per second over the runs (standard deviation as a share of "
        "the mean): a difference smaller than it is noise. Compare releases measured on the same machine only. The raw k6 "
        "exports of every run are in `results/" + tag + "/`. See [how it is measured](../method.md) and "
        "[the other stacks](../comparison.md).\n"
    )
    return "\n".join(text)


def versions_index(tags):
    out = ["# Releases\n", "Each release has its own measurement, with the machine it ran on.\n", "| Release | Measured | Orbita |", "| :--- | :--- | :--- |"]
    for t in tags:
        m = load(RESULTS / t / "meta.json")
        out.append(f"| [{t}]({t}.md) | {(m.get('date') or '')[:10]} | {m.get('orbita', '')} |")
    return "\n".join(out) + "\n"


def with_reused(tag):
    """The summary of a release, plus the stacks it reuses from an earlier release (`reused.json`), kept by name."""
    summary = dict(load(RESULTS / tag / "summary.json"))
    reused = load(RESULTS / tag / "reused.json")
    marks = {}
    for name in reused.get("stacks", []):
        old = load(RESULTS / reused["from"] / "summary.json").get(name)
        if old and name not in summary:
            summary[name] = old
            marks[name] = name
    return summary, reused


def comparison_tables(summary):
    """The scenario tables, charts and footprint of one measurement, as lines of Markdown (headings one level down)."""
    names = list(summary)
    out = []
    for title, scenarios in GROUPS:
        out.append(f"### {title}\n")
        head = "| Stack | " + " | ".join(label for _, label in scenarios) + " |"
        out += [head, "| :--- | " + " | ".join("---:" for _ in scenarios) + " |"]
        order = sorted(names, key=lambda n: -(summary[n].get("scenarios", {}).get(scenarios[0][0], {}).get("rps", 0)))
        for n in order:
            sc = summary[n].get("scenarios", {})
            cells = [(num(sc[sid]["rps"]) + spread(sc[sid])) if sid in sc and "rps" in sc[sid] else "–" for sid, _ in scenarios]
            out.append(f"| {n} | " + " | ".join(cells) + " |")
        out.append("\nRequests per second, median of the runs, with the spread over the runs.\n")
        for sid, label in scenarios:
            bars = [(i, summary[n]["scenarios"][sid]["rps"]) for i, n in enumerate(names) if sid in summary[n].get("scenarios", {}) and "rps" in summary[n]["scenarios"][sid]]
            bars.sort(key=lambda b: -b[1])
            if bars:
                out.append(chart_box(f"{label}: requests per second", hbars([(names[i].removesuffix(" †"), [(i % 10, v)]) for i, v in bars])))
    out += [
        "### Footprint\n",
        "| Stack | Image | Cold start | Idle RAM | Peak RAM |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for n in names:
        f = summary[n].get("footprint", {})
        out.append(f"| {n} | {f.get('image_size', '?')} | {num(f.get('cold_start_ms', 0))} ms | {num(f.get('idle_mem_mib', 0), 1)} MiB | {num(f.get('peak_mem_mib', 0), 1)} MiB |")
    out.append("")
    return out


def comparison_page(tags):
    """The newest release that was measured with more than one stack, with 1 vCPU and, when it exists, 4 vCPU."""
    for tag in tags:
        summary, reused = with_reused(tag)
        if len(summary) > 1:
            break
    else:
        return FM + "# Comparison with other stacks\n\nNo comparison has been measured yet.\n"
    meta = load(RESULTS / tag / "meta.json")
    names = list(summary)
    out = [
        FM + "# Comparison with other stacks\n",
        f"Orbita {tag} against {len([n for n in names if not n.startswith('orbita')])} other stacks, run on one machine and under the same limits. "
        "Read [how it is measured](method.md) before quoting a number: what the scenarios are, what was tuned, and what "
        "this setup cannot tell you.\n",
        "## Measured on\n",
        meta_table(meta),
    ]
    if "orbita-batch" in names:
        out.append(
            "`orbita` is the default setup, written like the other stacks (one statement after the other). "
            "`orbita-batch` is the same image and app with the statements of a request sent to PostgreSQL in one round trip "
            "(`db:batch`); it only differs in `/te/queries` and `/te/updates`. Read the first as the comparison and the second "
            "as what the feature buys.\n"
        )
    if reused:
        out.append(
            f"Not measured again for this release: {', '.join(reused.get('stacks', []))}. Their numbers in the one vCPU tables are those of {reused['from']} (measured {reused.get('date', 'earlier')}), "
            "because the stack and its configuration did not change. The machine and its heat were not the same on both days, "
            "so keep close results apart.\n"
        )
    out += ["## One vCPU\n", "Every stack limited to one vCPU and 2 GB of memory; PostgreSQL has 2 CPUs.\n"] + comparison_tables(summary)
    four = RESULTS / f"{tag}-4cpu"
    if (four / "summary.json").exists():
        meta4 = load(four / "meta.json")
        out += [
            "## Four vCPU\n",
            "Every stack limited to four vCPUs and 2 GB of memory, with one worker per vCPU (Orbita `workers`, Rails and Django "
            "workers, FrankenPHP workers, Node `cluster` processes, Bun processes with `reusePort`, 32 PHP-FPM children and 4 nginx "
            "workers, Go and the JVM use every CPU they are given). The PostgreSQL pools are divided so the total stays what it was. "
            "PostgreSQL has 4 CPUs. Do not mix a number from this table with one from the one-vCPU table.\n",
            meta_table(meta4),
        ] + comparison_tables(load(four / "summary.json"))
    return "\n".join(out)


WS_NOT_MEASURED = {
    "laravel-fpm": "PHP-FPM keeps no connection between requests; a WebSocket needs a separate server (Reverb, Swoole).",
    "laravel-octane": "Octane's own server has no WebSocket endpoint; it needs Reverb or Swoole, a different server.",
    "symfony": "Symfony has no WebSocket server of its own; it needs Mercure or Ratchet beside it.",
    "rails": "Action Cable speaks its own protocol on top of WebSockets, not the plain endpoint every stack answers here.",
    "django": "Django answers WebSockets through Channels on an ASGI server, a different server and a message broker.",
}


def websockets_page(tags):
    """docs/websockets.md from the newest release that has results/<tag>/ws.json."""
    tag = next((t for t in tags if (RESULTS / t / "ws.json").exists()), None)
    head = ["---", "hide:", "  - navigation", "---", "", "# WebSockets", ""]
    if tag is None:
        return "\n".join(head + ["No WebSocket run yet."]) + "\n"
    ws = load(RESULTS / tag / "ws.json")
    meta = load(RESULTS / tag / "meta.json")
    order = [n for n in ("orbita", "go", "bun", "node", "springboot") if n in ws]
    out = head + [
        f"Orbita {tag} against the stacks that have a plain WebSocket endpoint, on one machine, each in a container with "
        f"{meta.get('cpus', 1)} vCPU, 2 GB and one worker. Read [how it is measured](method.md#websockets) first.",
        "",
        "The same three endpoints on every stack: `/ws/echo` answers each message with the same message, `/ws/sub` joins "
        "the subscribers, and `POST /ws/publish` sends its body to every subscriber. The client is `wsbench/`, written in Go "
        "with the standard library, on the host.",
        "",
        "## Idle connections",
        "",
        "Connections opened and kept for 25 seconds without a message. Memory is the container's, taken while they are open, "
        "minus what it used before.",
        "",
    ]
    def marginal(name):
        a, b = ws[name].get("idle_1000", {}), ws[name].get("idle_5000", {})
        if not a.get("mem_with_connections_mib") or not b.get("mem_with_connections_mib"):
            return None
        return (b["mem_with_connections_mib"] - a["mem_with_connections_mib"]) * 1024 / 4000

    for n in (1000, 5000):
        key = f"idle_{n}"
        extra = " Per connection, from 1,000 to 5,000 |" if n == 5000 else ""
        out += [f"### {n:,} connections", "", "| Stack | Opened | Still open after 25 s | Memory with them |" + extra, "| :--- | ---: | ---: | ---: |" + (" ---: |" if n == 5000 else "")]
        for name in order:
            r = ws[name].get(key, {})
            row = f"| {name} | {r.get('opened', '–')} | {r.get('alive_after_hold', '–')} | {num(r.get('mem_with_connections_mib', 0), 1)} MiB |"
            if n == 5000:
                m = marginal(name)
                row += f" {num(m, 1)} KiB |" if m is not None else " – |"
            out.append(row)
        out.append("")
    out += ["The memory per connection is what the container gained between 1,000 and 5,000 open connections, divided by 4,000: "
            "a measurement against the idle container alone moves with the runtime's own warm-up (Bun's first reading was lower with "
            "the connections open than before).", ""]
    out += ["## Echo", "", "64 connections, each sends a 64-byte message and waits for it to come back, for 15 seconds.", "",
            "| Stack | Messages per second | p50 | p95 | p99 |", "| :--- | ---: | ---: | ---: | ---: |"]
    rows = sorted(order, key=lambda n: -ws[n].get("echo", {}).get("msg_per_s", 0))
    for name in rows:
        r = ws[name].get("echo", {})
        out.append(f"| {name} | {num(r.get('msg_per_s', 0))} ±{num(r.get('spread_pct', 0), 1)}% | {num(r.get('p50_ms', 0), 2)} ms | {num(r.get('p95_ms', 0), 2)} ms | {num(r.get('p99_ms', 0), 2)} ms |")
    out += ["", chart_box("Echo: messages per second", hbars([(n, [(i % 10, ws[n].get("echo", {}).get("msg_per_s", 0))]) for i, n in enumerate(rows)]))]
    out += ["## Fan-out", "",
            "Subscribers connect, then 100 messages are published over HTTP, 50 ms apart. The time is from the publish to "
            "the arrival at each subscriber, counted on the client's clock.", ""]
    for n in (100, 1000):
        key = f"fanout_{n}"
        out += [f"### {n:,} subscribers", "", "| Stack | Delivered | p50 | p99 | Slowest |", "| :--- | ---: | ---: | ---: | ---: |"]
        for name in order:
            r = ws[name].get(key, {})
            out.append(f"| {name} | {num(r.get('delivered_pct', 0), 1)}% | {num(r.get('p50_ms', 0), 1)} ms | {num(r.get('p99_ms', 0), 1)} ms | {num(r.get('max_ms', 0), 1)} ms |")
        out.append("")
    out += ["## Connection rate", "", "5,000 connections opened and closed, 16 at a time.", "",
            "| Stack | Per second | Failed |", "| :--- | ---: | ---: |"]
    for name in sorted(order, key=lambda n: -ws[n].get("connect", {}).get("per_s", 0)):
        r = ws[name].get("connect", {})
        out.append(f"| {name} | {num(r.get('per_s', 0))} | {r.get('failed', '–')} |")
    out += ["", "## Not measured", ""]
    for name, why in WS_NOT_MEASURED.items():
        out.append(f"- **{name}**: {why}")
    out += ["", "A stack that needs another server for WebSockets would measure that server, not the framework, so it is left "
            "out instead of being given a number that cannot be compared.", ""]
    wk = RESULTS / tag / "ws_workers.json"
    if wk.exists():
        w = load(wk)
        out += ["## Several workers", "",
                "Each Orbita worker is a process with its own channels. With four workers in a four vCPU container, "
                f"{w['subscribers']} subscribers and {w['published']} published messages, {min(w['runs']):.0f}% to {max(w['runs']):.0f}% of the messages "
                "arrived in two runs, with no error: the ones sent to subscribers of the worker that handled the publish. Orbita runs the fan-out above "
                "with one worker for that reason; the other stacks run one process too, so the comparison is the same.", ""]
    return "\n".join(out) + "\n"


def update_nav(tags):
    path = ROOT / "zensical.toml"
    text = path.read_text()
    entries = ["    { \"All releases\" = \"versions/index.md\" },"] + [
        f"    {{ \"{t}\" = \"versions/{t}.md\" }}," for t in tags
    ]
    block = NAV_BEGIN + "\n" + "\n".join(entries) + "\n" + NAV_END
    new = re.sub(re.escape(NAV_BEGIN) + r".*?" + re.escape(NAV_END), lambda _: block, text, flags=re.S)
    path.write_text(new)


def main():
    tags = releases()
    (DOCS / "versions").mkdir(parents=True, exist_ok=True)
    for old in (DOCS / "versions").glob("*.md"):
        old.unlink()
    for t in tags:
        (DOCS / "versions" / f"{t}.md").write_text(version_page(t))
    (DOCS / "versions" / "index.md").write_text(versions_index(tags))
    (DOCS / "comparison.md").write_text(comparison_page(tags))
    (DOCS / "websockets.md").write_text(websockets_page(tags))
    update_nav(tags)
    print(f"wrote {len(tags)} release page(s): {', '.join(tags) or 'none'}")


if __name__ == "__main__":
    sys.exit(main())
