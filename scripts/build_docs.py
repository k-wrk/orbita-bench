#!/usr/bin/env python3
"""Writes the pages of the site from the measurements.

Reads results/<tag>/summary.json and meta.json (one folder per Orbita release, written by k6/run_all.py) and the
older results/summary.json (the comparison with other stacks, measured before results were kept per release).
Writes docs/versions/<tag>.md, docs/versions/index.md, docs/comparison.md and the version entries of the `nav` in
zensical.toml. The pages are generated: change the numbers by measuring again, and the text here.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"

SCENARIOS = [
    ("1_baseline", "Baseline (ping and user lookup)"),
    ("2_db_read", "Database read (paginated join)"),
    ("3_db_write", "Database write (validated insert)"),
    ("4_ssr", "SSR HTML (50 rows)"),
    ("5a_cache_hit", "Cache hit"),
    ("5b_cache_miss", "Cache miss (aggregate query)"),
    ("6_cpu_crypto", "CPU (100 KB JSON and SHA-256)"),
    ("7_saturation_soak", "Saturation to 500 users, then soak"),
]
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


def meta_table(meta):
    if not meta:
        return "_No `meta.json`: the machine and the tool versions were not recorded for this measurement._\n"
    rows = [
        ("Date", meta.get("date")),
        ("Orbita", meta.get("orbita")),
        ("Load generator", meta.get("k6")),
        ("Docker", meta.get("docker")),
        ("CPUs / memory of the Docker VM", f"{meta.get('docker_cpus')} / {int(meta.get('docker_memory_bytes') or 0) / 2**30:.1f} GiB"),
        ("Host", meta.get("host")),
        ("Limits per stack", meta.get("limits")),
        ("Scenario / soak duration", f"{meta.get('bench_duration')} / {meta.get('soak_duration')}"),
    ]
    out = ["| | |", "| :--- | :--- |"]
    out += [f"| {k} | {v} |" for k, v in rows if v]
    return "\n".join(out) + "\n"


def stack_table(stack):
    out = [
        "| Scenario | Requests/s | p50 | p95 | p99 | Errors | Peak RAM |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for sid, label in SCENARIOS:
        s = stack.get("scenarios", {}).get(sid)
        if not s or "rps" not in s:
            continue
        out.append(
            f"| {label} | {num(s['rps'])} | {num(s['p50_ms'], 1)} ms | {num(s['p95_ms'], 1)} ms | "
            f"{num(s['p99_ms'], 1)} ms | {s['err_pct']}% | {num(s['peak_mem_mib'], 1)} MiB |"
        )
    return "\n".join(out) + "\n"


def footprint(stack):
    f = stack.get("footprint", {})
    return (
        f"- Image: **{f.get('image_size', '?')}**\n"
        f"- Cold start to the first `200 OK`: **{num(f.get('cold_start_ms', 0))} ms**\n"
        f"- Idle RAM: **{num(f.get('idle_mem_mib', 0), 1)} MiB**; peak under load: **{num(f.get('peak_mem_mib', 0), 1)} MiB**\n"
    )


def version_page(tag):
    summary = load(RESULTS / tag / "summary.json")
    meta = load(RESULTS / tag / "meta.json")
    text = [f"# Orbita {tag}\n", "## Measured on\n", meta_table(meta)]
    for name, stack in summary.items():
        text += [f"## {name}\n", footprint(stack), "", stack_table(stack)]
    text.append(
        "\nThe numbers belong to the machine in the table above. Compare releases measured on the same machine; "
        "the raw k6 exports are in `results/" + tag + "/` of the repository.\n"
    )
    return "\n".join(text)


def pct(now, before):
    if not before:
        return ""
    d = (now - before) / before * 100
    return f" ({d:+.0f}%)"


def versions_index(tags):
    out = [
        "# Orbita by release\n",
        "Orbita alone, one row per release, newest first. The percentage is the change from the row below "
        "when both were measured on the same machine.\n",
        "| Release | Baseline | DB read | DB write | SSR | Cache hit | Saturation (500 users) | Cold start | Peak RAM |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    data = {t: load(RESULTS / t / "summary.json").get("orbita", {}) for t in tags}
    machines = {t: (load(RESULTS / t / "meta.json").get("host"), load(RESULTS / t / "meta.json").get("docker_cpus")) for t in tags}
    for i, t in enumerate(tags):
        o = data[t]
        sc = o.get("scenarios", {})
        prev = data[tags[i + 1]].get("scenarios", {}) if i + 1 < len(tags) and machines[t] == machines[tags[i + 1]] else {}

        def cell(sid):
            if sid not in sc:
                return "–"
            return num(sc[sid]["rps"]) + pct(sc[sid]["rps"], prev.get(sid, {}).get("rps"))

        f = o.get("footprint", {})
        out.append(
            f"| [{t}]({t}.md) | {cell('1_baseline')} | {cell('2_db_read')} | {cell('3_db_write')} | {cell('4_ssr')} | "
            f"{cell('5a_cache_hit')} | {cell('7_saturation_soak')} | {num(f.get('cold_start_ms', 0))} ms | "
            f"{num(f.get('peak_mem_mib', 0), 1)} MiB |"
        )
    out.append("\nRequests per second unless a unit is shown.\n")
    return "\n".join(out)


def comparison_page():
    summary = load(RESULTS / "summary.json")
    if not summary:
        return "# Comparison with other stacks\n\nNo comparison has been measured yet.\n"
    out = [
        "# Comparison with other stacks\n",
        "Orbita against seven other stacks under the same limits (1 vCPU, 2 GB RAM, the same SQLite database). "
        "**This is an earlier measurement**: it was taken before results were kept per release, so the Orbita "
        "version and the machine were not recorded. Read it for the order of magnitude, not as a result of the "
        "current release (see [by release](versions/index.md)).\n",
        "| Stack | Baseline | DB read | DB write | SSR | Cache hit | Saturation | Cold start | Peak RAM |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, stack in summary.items():
        sc = stack.get("scenarios", {})
        g = lambda sid: num(sc[sid]["rps"]) if sid in sc and "rps" in sc[sid] else "–"
        f = stack.get("footprint", {})
        out.append(
            f"| {name} | {g('1_baseline')} | {g('2_db_read')} | {g('3_db_write')} | {g('4_ssr')} | {g('5a_cache_hit')} | "
            f"{g('7_saturation_soak')} | {num(f.get('cold_start_ms', 0))} ms | {num(f.get('peak_mem_mib', 0), 1)} MiB |"
        )
    out.append("\nRequests per second unless a unit is shown.\n")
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
    (DOCS / "comparison.md").write_text(comparison_page())
    update_nav(tags)
    print(f"wrote {len(tags)} release page(s): {', '.join(tags) or 'none'}")


if __name__ == "__main__":
    sys.exit(main())
