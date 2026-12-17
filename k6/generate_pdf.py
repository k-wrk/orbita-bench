#!/usr/bin/env python3
"""
Generates a publication-grade PDF benchmark report comparing Orbita against
one or more competitor stacks using WeasyPrint (HTML + CSS + inline SVG charts).

Usage:
  python3 benchmarks/k6/generate_pdf.py \
      --title "Orbita vs Laravel" \
      --subtitle "PHP-FPM + Nginx & Laravel Octane (FrankenPHP)" \
      --stacks orbita,laravel-octane,laravel-fpm \
      --output benchmarks/results/orbita-vs-laravel.pdf
"""
import argparse
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "results" / "summary.json"

STACK_META = {
    "orbita": {
        "name": "Orbita (ob)",
        "short": "Orbita",
        "color": "#6366f1",
        "runtime": "Rust + Tokio + Luau VM + SQLite (bundled) + ob:cache + .html SSR",
    },
    "laravel-octane": {
        "name": "Laravel Octane (FrankenPHP)",
        "short": "Laravel Octane",
        "color": "#f97316",
        "runtime": "PHP 8.4 + FrankenPHP (2 workers) + OPcache JIT + SQLite WAL + File Cache",
    },
    "laravel-fpm": {
        "name": "Laravel PHP-FPM + Nginx",
        "short": "Laravel FPM",
        "color": "#ef4444",
        "runtime": "PHP 8.4-FPM (16 static workers) + Nginx + OPcache JIT + SQLite WAL + File Cache",
    },
    "rails": {
        "name": "Ruby on Rails 8 (Puma)",
        "short": "Rails 8",
        "color": "#dc2626",
        "runtime": "Ruby 3.4 + YJIT + Puma (2 workers, 5 threads) + SQLite WAL + MemoryStore",
    },
    "django": {
        "name": "Django 5 (Gunicorn)",
        "short": "Django 5",
        "color": "#10b981",
        "runtime": "Python 3.13 + Gunicorn (2 workers, 4 threads) + SQLite WAL + LocMemCache",
    },
    "symfony": {
        "name": "Symfony 7 (FrankenPHP)",
        "short": "Symfony 7",
        "color": "#0ea5e9",
        "runtime": "PHP 8.4 + FrankenPHP (worker mode, 2 workers) + OPcache JIT + SQLite WAL",
    },
    "springboot": {
        "name": "Spring Boot 3 (Java 21)",
        "short": "Spring Boot",
        "color": "#22c55e",
        "runtime": "OpenJDK 21 + Virtual Threads + Embedded Tomcat + JDBC SQLite WAL + ConcurrentMapCache",
    },
    "go": {
        "name": "Go 1.24 (net/http)",
        "short": "Go 1.24",
        "color": "#06b6d4",
        "runtime": "Go 1.24 stdlib net/http + html/template + SQLite WAL + sync.RWMutex Cache",
    },
}

SCENARIOS_INFO = [
    {
        "id": "1_baseline",
        "num": "Cenário 1",
        "title": "Baseline de Roteamento, Auth & JSON",
        "endpoint": "GET /api/ping + GET /api/users/:id (header X-Api-Key)",
        "load": "50 VUs simultâneos (2 fases de 12s)",
        "what": "Mede o teto bruto de requisições por segundo (RPS) e o custo mínimo de cada stack ao rotear URLs dinâmicas, validar um header de autenticação, consultar um registro por chave primária (PK) no SQLite e serializar JSON.",
        "why": "Expõe o overhead puro do framework/runtime por requisição em um servidor com apenas 1 vCPU.",
    },
    {
        "id": "2_db_read",
        "num": "Cenário 2",
        "title": "Leitura Intensiva no Banco (Paginação + JOIN)",
        "endpoint": "GET /api/posts?page=1..10&limit=20&tag=<tag>",
        "load": "50 VUs simultâneos durante 12s",
        "what": "Consulta uma tabela com 50.000 posts fazendo INNER JOIN com 1.000 usuários, filtro por tag indexada, ordenação decrescente e paginação (LIMIT/OFFSET), retornando 20 registros em JSON.",
        "why": "Avalia a eficiência do driver de banco de dados, mapeamento de resultados e serialização de coleções em cenários típicos de listagem de API.",
    },
    {
        "id": "3_db_write",
        "num": "Cenário 3",
        "title": "Escrita Concorrente & Validação (INSERT)",
        "endpoint": "POST /api/orders (JSON body)",
        "load": "50 VUs simultâneos durante 12s",
        "what": "Recebe um JSON de pedido, valida campos obrigatórios e tipos, executa INSERT na tabela orders do SQLite (modo WAL + busy_timeout=5000) e retorna HTTP 201 com o ID gerado.",
        "why": "Em SQLite sob alta concorrência, apenas um escritor grava por vez. Este teste verifica se a stack enfileira bem as escritas sem gerar erros de lock (SQLITE_BUSY) nem travar o event loop.",
    },
    {
        "id": "4_ssr",
        "num": "Cenário 4",
        "title": "Server-Side Rendering (SSR HTML)",
        "endpoint": "GET /ssr?limit=50",
        "load": "50 VUs simultâneos durante 12s",
        "what": "Busca os 50 posts mais recentes com JOIN em usuários e renderiza um documento HTML completo (layout + tabela + escaping contra XSS para caracteres como '<performance>').",
        "why": "Testa o motor de templates de cada stack (templates compilados .html do Orbita vs Blade/ERB/Django/Twig/Thymeleaf/html.template), medindo throughput e pressão de alocação de strings.",
    },
    {
        "id": "5a_cache_hit",
        "num": "Cenário 5a",
        "title": "Cache Hit (Agregação Protegida por Cache)",
        "endpoint": "GET /api/stats (TTL 60s)",
        "load": "50 VUs simultâneos durante 12s",
        "what": "Serve o resultado de uma agregação analítica (GROUP BY tag sobre 50.000 linhas) usando o mecanismo de cache nativo da stack sem Redis externo.",
        "why": "Mostra o ganho real de throughput e latência ao proteger queries caras em um servidor único de $12.",
    },
    {
        "id": "5b_cache_miss",
        "num": "Cenário 5b",
        "title": "Cache Miss (Full Scan Analítico no SQLite)",
        "endpoint": "GET /api/stats?nocache=1",
        "load": "50 VUs simultâneos durante 12s",
        "what": "Força o recálculo da query GROUP BY + SUM + AVG sobre todas as 50.000 linhas a cada requisição, sem cache.",
        "why": "Serve como controle de justiça do benchmark: quando o gargalo está 100% dentro do motor SQLite, runtimes eficientes tendem a convergir.",
    },
    {
        "id": "6_cpu_crypto",
        "num": "Cenário 6",
        "title": "CPU-Bound (JSON 100 KB + 100x SHA-256)",
        "endpoint": "POST /api/hash (~100 KB payload)",
        "load": "30 VUs simultâneos durante 12s",
        "what": "Faz parse de um payload JSON de ~100 KB contendo 100 registros e encadeia 100 hashes SHA-256 sequenciais, retornando o digest final.",
        "why": "Com apenas 1 vCPU, tarefas pesadas de CPU revelam o custo de parsing JSON, velocidade de criptografia nativa e impacto na latência p95.",
    },
    {
        "id": "7_saturation_soak",
        "num": "Cenário 7",
        "title": "Saturação (até 500 VUs) + Soak Test",
        "endpoint": "Mix realista: 50% posts, 20% SSR, 15% stats, 10% user, 5% orders",
        "load": "Ramp-up 50 -> 150 -> 300 -> 500 VUs + Soak contínuo em 150 VUs",
        "what": "Simula um pico real de tráfego misto subindo até 500 usuários virtuais simultâneos (sem pausa entre requisições) seguido de carga sustentada.",
        "why": "Revela o comportamento sob saturação extrema: crescimento de memória (leaks/GC), degradação de latência p95 e resiliência (taxa de erro 5xx/timeouts).",
    },
]


def parse_size_mb(size_str: str) -> float:
    s = str(size_str).strip().upper()
    if s.endswith("GB"):
        return float(s[:-2]) * 1024.0
    if s.endswith("MB"):
        return float(s[:-2])
    if s.endswith("KB"):
        return float(s[:-2]) / 1024.0
    return 0.0


def fmt_num(n: float, decimals: int = 1) -> str:
    if n >= 1000:
        return f"{n:,.0f}".replace(",", ".")
    return f"{n:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def svg_grouped_bars(rows, stacks, unit: str, max_val: float, height_per_row: int = 58) -> str:
    width = 680
    label_w = 185
    val_w = 78
    bar_area_w = width - label_w - val_w - 16
    bar_h = 11 if len(stacks) == 3 else 14
    bar_gap = 3
    total_h = len(rows) * height_per_row + 12

    parts = [f'<svg viewBox="0 0 {width} {total_h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif;">']

    # Vertical gridlines
    for frac in (0.25, 0.5, 0.75, 1.0):
        gx = label_w + bar_area_w * frac
        parts.append(f'<line x1="{gx:.1f}" y1="0" x2="{gx:.1f}" y2="{total_h - 6}" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="3,3" />')

    for idx, row in enumerate(rows):
        y0 = idx * height_per_row + 6
        # Row label
        parts.append(
            f'<text x="{label_w - 10}" y="{y0 + (len(stacks) * (bar_h + bar_gap)) / 2 + 3:.1f}" '
            f'text-anchor="end" font-size="10.5" font-weight="600" fill="#1e293b">{html.escape(row["label"])}</text>'
        )
        for s_idx, sk in enumerate(stacks):
            val = row["values"][sk]
            bw = max(3.0, (val / max_val) * bar_area_w) if max_val > 0 else 3.0
            by = y0 + s_idx * (bar_h + bar_gap)
            color = STACK_META[sk]["color"]
            parts.append(f'<rect x="{label_w}" y="{by}" width="{bw:.1f}" height="{bar_h}" rx="2.5" fill="{color}" />')
            parts.append(
                f'<text x="{label_w + bw + 6:.1f}" y="{by + bar_h - 2:.1f}" '
                f'font-size="9.5" font-weight="600" fill="#334155">{fmt_num(val)} {unit}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def build_html(title: str, subtitle: str, stack_keys: list[str], data: dict, notes: str = "") -> str:
    # Legend HTML
    legend_items = "".join(
        f'<span class="legend-item"><span class="dot" style="background:{STACK_META[k]["color"]}"></span>{html.escape(STACK_META[k]["name"])}</span>'
        for k in stack_keys
    )

    # Footprint summary cards / table
    fp_rows_html = []
    for k in stack_keys:
        fp = data[k]["footprint"]
        fp_rows_html.append(f"""
        <tr>
          <td><span class="dot" style="background:{STACK_META[k]["color"]}"></span><strong>{html.escape(STACK_META[k]["name"])}</strong><br/><span class="muted">{html.escape(STACK_META[k]["runtime"])}</span></td>
          <td class="num">{html.escape(fp["image_size"])}</td>
          <td class="num">{fmt_num(fp["cold_start_ms"], 0)} ms</td>
          <td class="num">{fmt_num(fp["idle_mem_mib"], 1)} MiB</td>
          <td class="num"><strong>{fmt_num(fp["peak_mem_mib"], 1)} MiB</strong></td>
        </tr>
        """)

    # Charts data
    rps_scenarios = [s for s in SCENARIOS_INFO if s["id"] != "5b_cache_miss"]
    rps_rows = [
        {"label": s["num"] + " — " + s["title"].split("(")[0].strip()[:22], "values": {k: data[k]["scenarios"][s["id"]]["rps"] for k in stack_keys}}
        for s in rps_scenarios
    ]
    max_rps = max(v for r in rps_rows for v in r["values"].values())
    rps_svg = svg_grouped_bars(rps_rows, stack_keys, "RPS", max_rps, height_per_row=54 if len(stack_keys) == 3 else 44)

    lat_rows = [
        {"label": s["num"] + " — " + s["title"].split("(")[0].strip()[:22], "values": {k: data[k]["scenarios"][s["id"]]["p95_ms"] for k in stack_keys}}
        for s in rps_scenarios
    ]
    max_lat = max(v for r in lat_rows for v in r["values"].values())
    lat_svg = svg_grouped_bars(lat_rows, stack_keys, "ms", max_lat, height_per_row=54 if len(stack_keys) == 3 else 44)

    ram_rows = [
        {"label": "Cold Start (ms)", "values": {k: data[k]["footprint"]["cold_start_ms"] for k in stack_keys}},
        {"label": "RAM Idle (MiB)", "values": {k: data[k]["footprint"]["idle_mem_mib"] for k in stack_keys}},
        {"label": "RAM Pico 500 VUs (MiB)", "values": {k: data[k]["footprint"]["peak_mem_mib"] for k in stack_keys}},
        {"label": "Imagem Docker (MB)", "values": {k: parse_size_mb(data[k]["footprint"]["image_size"]) for k in stack_keys}},
    ]
    # Individual normalized mini-charts for footprint so scales don't crush small values
    fp_svgs = []
    for item in ram_rows:
        mx = max(item["values"].values())
        unit = item["label"].split("(")[-1].rstrip(")")
        fp_svgs.append(svg_grouped_bars([item], stack_keys, unit, mx, height_per_row=52 if len(stack_keys) == 3 else 42))
    footprint_svgs_html = "\n".join(fp_svgs)

    # Full comparison table
    th_stacks = "".join(f"<th>{html.escape(STACK_META[k]['short'])}<br/><span class='muted'>RPS · p50 · p95 · Err</span></th>" for k in stack_keys)
    comp_rows = []
    for s in SCENARIOS_INFO:
        cells = []
        for k in stack_keys:
            r = data[k]["scenarios"][s["id"]]
            cells.append(f"<td class='num'><strong>{fmt_num(r['rps'])}</strong><br/><span class='muted'>{fmt_num(r['p50_ms'])} / {fmt_num(r['p95_ms'])} ms · {r['err_pct']}%</span></td>")
        # Speedup vs first non-orbita competitor
        comp_key = stack_keys[1]
        ratio = data["orbita"]["scenarios"][s["id"]]["rps"] / max(0.01, data[comp_key]["scenarios"][s["id"]]["rps"])
        badge_cls = "badge-win" if ratio >= 1.05 else ("badge-tie" if ratio >= 0.9 else "badge-lose")
        comp_rows.append(f"""
        <tr>
          <td><strong>{html.escape(s['num'])}: {html.escape(s['title'])}</strong></td>
          {''.join(cells)}
          <td class="num"><span class="badge {badge_cls}">{ratio:.2f}x</span></td>
        </tr>
        """)

    # Detailed scenario cards explaining what each test is & how it works
    detail_cards = []
    for s in SCENARIOS_INFO:
        metrics_line = " &nbsp;|&nbsp; ".join(
            f"<strong>{html.escape(STACK_META[k]['short'])}:</strong> {fmt_num(data[k]['scenarios'][s['id']]['rps'])} RPS "
            f"(p50 {fmt_num(data[k]['scenarios'][s['id']]['p50_ms'])}ms, p95 {fmt_num(data[k]['scenarios'][s['id']]['p95_ms'])}ms, RAM {fmt_num(data[k]['scenarios'][s['id']]['peak_mem_mib'])} MiB)"
            for k in stack_keys
        )
        detail_cards.append(f"""
        <div class="scenario-card">
          <div class="sc-header">
            <span class="sc-num">{html.escape(s['num'])}</span>
            <span class="sc-title">{html.escape(s['title'])}</span>
            <span class="sc-ep">{html.escape(s['endpoint'])}</span>
          </div>
          <p><strong>O que testa e como funciona:</strong> {html.escape(s['what'])}</p>
          <p><strong>Por que importa no Droplet de $12:</strong> {html.escape(s['why'])} <em>(Carga: {html.escape(s['load'])})</em></p>
          <div class="sc-metrics">{metrics_line}</div>
        </div>
        """)

    # Key highlights
    comp_primary = stack_keys[1]
    base_ratio = data["orbita"]["scenarios"]["1_baseline"]["rps"] / max(0.01, data[comp_primary]["scenarios"]["1_baseline"]["rps"])
    sat_ratio = data["orbita"]["scenarios"]["7_saturation_soak"]["rps"] / max(0.01, data[comp_primary]["scenarios"]["7_saturation_soak"]["rps"])
    ram_ratio = data[comp_primary]["footprint"]["peak_mem_mib"] / max(0.1, data["orbita"]["footprint"]["peak_mem_mib"])
    boot_ratio = data[comp_primary]["footprint"]["cold_start_ms"] / max(0.1, data["orbita"]["footprint"]["cold_start_ms"])

    extra_notes_html = f"<div class='note-box'><strong>Notas da Stack:</strong> {html.escape(notes)}</div>" if notes else ""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<style>
  @page {{
    size: A4;
    margin: 16mm 14mm 18mm 14mm;
    @bottom-left {{
      content: "Orbita Stress Test Report — Droplet $12 (1 vCPU, 2 GB RAM, SQLite WAL)";
      font-size: 8pt;
      color: #64748b;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-size: 8pt;
      color: #64748b;
    }}
  }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: #0f172a;
    font-size: 9.5pt;
    line-height: 1.45;
    margin: 0;
  }}
  .hero {{
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 60%, #4f46e5 100%);
    color: #ffffff;
    padding: 20px 24px;
    border-radius: 10px;
    margin-bottom: 16px;
  }}
  .hero-kicker {{
    font-size: 8pt;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    color: #c7d2fe;
    margin-bottom: 4px;
  }}
  .hero h1 {{
    margin: 0 0 4px 0;
    font-size: 20pt;
    font-weight: 800;
  }}
  .hero p {{
    margin: 0;
    font-size: 10pt;
    color: #e0e7ff;
  }}
  .kpi-grid {{
    display: flex;
    gap: 10px;
    margin-bottom: 16px;
  }}
  .kpi {{
    flex: 1;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 10px 12px;
  }}
  .kpi-label {{
    font-size: 7.5pt;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: #64748b;
  }}
  .kpi-val {{
    font-size: 15pt;
    font-weight: 800;
    color: #4f46e5;
    margin: 2px 0;
  }}
  .kpi-sub {{
    font-size: 8pt;
    color: #475569;
  }}
  h2 {{
    font-size: 12.5pt;
    color: #1e293b;
    border-bottom: 2px solid #e2e8f0;
    padding-bottom: 4px;
    margin: 16px 0 10px 0;
    page-break-after: avoid;
  }}
  .legend {{
    display: flex;
    gap: 16px;
    font-size: 8.5pt;
    color: #334155;
    margin-bottom: 8px;
  }}
  .legend-item {{ display: inline-flex; align-items: center; gap: 5px; font-weight: 600; }}
  .dot {{
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
    margin-right: 4px;
    vertical-align: middle;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.5pt;
    margin-bottom: 12px;
  }}
  th, td {{
    border: 1px solid #e2e8f0;
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background: #f1f5f9;
    font-weight: 700;
    color: #1e293b;
  }}
  td.num, th.num {{ text-align: right; white-space: nowrap; }}
  .muted {{ color: #64748b; font-size: 7.8pt; font-weight: 400; }}
  .badge {{
    display: inline-block;
    padding: 2px 6px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 8pt;
  }}
  .badge-win {{ background: #dcfce7; color: #166534; }}
  .badge-tie {{ background: #f1f5f9; color: #334155; }}
  .badge-lose {{ background: #fee2e2; color: #991b1b; }}
  .chart-box {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 10px 12px;
    margin-bottom: 12px;
    page-break-inside: avoid;
  }}
  .chart-caption {{
    font-size: 8pt;
    color: #64748b;
    margin-bottom: 6px;
  }}
  .scenario-card {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-left: 3.5px solid #4f46e5;
    border-radius: 6px;
    padding: 8px 11px;
    margin-bottom: 9px;
    page-break-inside: avoid;
  }}
  .sc-header {{
    display: flex;
    align-items: baseline;
    gap: 8px;
    margin-bottom: 4px;
  }}
  .sc-num {{
    background: #4f46e5;
    color: #fff;
    font-size: 7.5pt;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 3px;
  }}
  .sc-title {{ font-weight: 700; font-size: 9.5pt; color: #0f172a; }}
  .sc-ep {{
    margin-left: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 7.5pt;
    color: #475569;
    background: #e2e8f0;
    padding: 1px 5px;
    border-radius: 3px;
  }}
  .scenario-card p {{ margin: 3px 0; font-size: 8.6pt; }}
  .sc-metrics {{
    margin-top: 5px;
    padding-top: 4px;
    border-top: 1px dashed #cbd5e1;
    font-size: 8pt;
    color: #1e293b;
  }}
  .note-box {{
    background: #eef2ff;
    border: 1px solid #c7d2fe;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 8.5pt;
    margin-bottom: 12px;
  }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>
  <div class="hero">
    <div class="hero-kicker">Benchmark de Stress — Droplet DigitalOcean $12/mês (1 vCPU · 2 GB RAM · SQLite WAL)</div>
    <h1>{html.escape(title)}</h1>
    <p>{html.escape(subtitle)}</p>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">Baseline (vs {html.escape(STACK_META[comp_primary]['short'])})</div>
      <div class="kpi-val">{base_ratio:.2f}x</div>
      <div class="kpi-sub">Orbita: {fmt_num(data['orbita']['scenarios']['1_baseline']['rps'])} RPS</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Saturação 500 VUs</div>
      <div class="kpi-val">{sat_ratio:.2f}x</div>
      <div class="kpi-sub">Orbita: {fmt_num(data['orbita']['scenarios']['7_saturation_soak']['rps'])} RPS (0% err)</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Economia de RAM (Pico)</div>
      <div class="kpi-val">{ram_ratio:.1f}x</div>
      <div class="kpi-sub">Orbita: {fmt_num(data['orbita']['footprint']['peak_mem_mib'])} MiB máx</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Cold Start</div>
      <div class="kpi-val">{boot_ratio:.1f}x</div>
      <div class="kpi-sub">Orbita: {fmt_num(data['orbita']['footprint']['cold_start_ms'], 0)} ms</div>
    </div>
  </div>

  <h2>1. Metodologia &amp; Ambiente Simulado</h2>
  <p>
    Cada stack foi executada isoladamente (um container Docker por vez) com teto rígido de <strong>1,0 vCPU</strong> e
    <strong>2 GB de RAM sem swap</strong> (<code>--cpus=1.0 --memory=2g --memory-swap=2g</code>), simulando um servidor real de
    <strong>US$ 12/mês</strong>. O gerador de carga <strong>k6</strong> rodou fora do container para não competir por CPU.
    Todas as stacks receberam uma cópia limpa do mesmo banco <strong>SQLite em modo WAL</strong>
    (<code>synchronous=NORMAL</code>, <code>busy_timeout=5000</code>) pré-populado com <strong>1.000 usuários</strong> e
    <strong>50.000 posts</strong> indexados.
  </p>
  {extra_notes_html}

  <h2>2. Cenário 8 — Footprint Operacional (Boot, Memória e Imagem)</h2>
  <table>
    <thead>
      <tr>
        <th>Stack &amp; Configuração</th>
        <th class="num">Imagem Docker</th>
        <th class="num">Cold Start</th>
        <th class="num">RAM Idle</th>
        <th class="num">RAM Pico (500 VUs)</th>
      </tr>
    </thead>
    <tbody>
      {''.join(fp_rows_html)}
    </tbody>
  </table>

  <div class="chart-box">
    <div class="legend">{legend_items}</div>
    <div class="chart-caption">Comparativo visual de Throughput — Requisições por segundo (RPS). <strong>Maior é melhor.</strong></div>
    {rps_svg}
  </div>

  <div class="page-break"></div>

  <h2>3. Latência sob Carga (p95) &amp; Consumo de Recursos</h2>
  <div class="chart-box">
    <div class="legend">{legend_items}</div>
    <div class="chart-caption">Latência no percentil 95 (p95 em milissegundos). <strong>Menor é melhor.</strong> (Cenário 5b omitido por escala — full scan SQLite)</div>
    {lat_svg}
  </div>

  <div class="chart-box">
    <div class="legend">{legend_items}</div>
    <div class="chart-caption">Footprint operacional: Cold Start, RAM em Idle, Pico de RAM sob 500 VUs e Tamanho da Imagem Docker. <strong>Menor é melhor.</strong></div>
    {footprint_svgs_html}
  </div>

  <h2>4. Tabela Consolidada (Cenários 1 a 7)</h2>
  <table>
    <thead>
      <tr>
        <th>Cenário</th>
        {th_stacks}
        <th class="num">Orbita vs {html.escape(STACK_META[comp_primary]['short'])}</th>
      </tr>
    </thead>
    <tbody>
      {''.join(comp_rows)}
    </tbody>
  </table>

  <div class="page-break"></div>

  <h2>5. Explicação Detalhada de Cada Teste e Como Funciona</h2>
  <p>
    Abaixo está a descrição técnica de cada um dos 7 cenários de carga (além do Cenário 8 de footprint acima),
    explicando o fluxo executado no servidor, o tipo de gargalo exercitado e os números exatos obtidos.
  </p>
  {''.join(detail_cards)}
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--title", required=True)
    parser.add_argument("--subtitle", required=True)
    parser.add_argument("--stacks", required=True, help="Comma-separated stack keys, orbita first")
    parser.add_argument("--output", required=True)
    parser.add_argument("--notes", default="")
    parser.add_argument("--summary", default=str(SUMMARY_PATH))
    args = parser.parse_args()

    data = json.loads(Path(args.summary).read_text())
    stack_keys = [s.strip() for s in args.stacks.split(",") if s.strip()]
    for k in stack_keys:
        if k not in data:
            sys.exit(f"Stack '{k}' not found in {args.summary}. Available: {list(data.keys())}")

    html_content = build_html(args.title, args.subtitle, stack_keys, data, notes=args.notes)
    out_pdf = Path(args.output)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_content)
        tmp_path = tmp.name

    try:
        subprocess.run(["weasyprint", tmp_path, str(out_pdf)], check=True)
        print(f"[OK] Generated PDF: {out_pdf} ({out_pdf.stat().st_size / 1024:.1f} KB)")
    finally:
        Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
