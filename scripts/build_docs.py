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
    tags = [p.parent.name for p in RESULTS.glob("v*/summary.json")]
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


def comparison_page(tags):
    """The newest release that was measured with more than one stack."""
    for tag in tags:
        summary = load(RESULTS / tag / "summary.json")
        if len(summary) > 1:
            break
    else:
        return FM + "# Comparison with other stacks\n\nNo comparison has been measured yet.\n"
    meta = load(RESULTS / tag / "meta.json")
    names = list(summary)
    out = [
        FM + "# Comparison with other stacks\n",
        f"Orbita {tag} against {len([n for n in names if not n.startswith('orbita')])} other stacks, run together on one machine and under the same limits. "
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
    for title, scenarios in GROUPS:
        out.append(f"## {title}\n")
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
                out.append(chart_box(f"{label}: requests per second", hbars([(names[i], [(i % 10, v)]) for i, v in bars])))
    out += [
        "## Footprint\n",
        "| Stack | Image | Cold start | Idle RAM | Peak RAM |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for n in names:
        f = summary[n].get("footprint", {})
        out.append(f"| {n} | {f.get('image_size', '?')} | {num(f.get('cold_start_ms', 0))} ms | {num(f.get('idle_mem_mib', 0), 1)} MiB | {num(f.get('peak_mem_mib', 0), 1)} MiB |")
    out.append("")
    return "\n".join(out)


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
    update_nav(tags)
    print(f"wrote {len(tags)} release page(s): {', '.join(tags) or 'none'}")


if __name__ == "__main__":
    sys.exit(main())
