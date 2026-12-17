#!/usr/bin/env python3
"""
Generates a Swiss Design (International Typographic Style) 16:9 PowerPoint deck
combining all 8 stacks and all 8 stress-test scenarios from benchmarks/results/summary.json.

Run with:
  uv run --with python-pptx python3 benchmarks/k6/generate_ppt_swiss.py
"""
import json
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "results" / "summary.json"
OUT_PATH = ROOT / "results" / "orbita-benchmark-swiss.pptx"

# Swiss International Typographic Style Palette
C_BG = RGBColor(0xF7, 0xF7, 0xF5)       # Crisp Swiss warm paper off-white
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INK = RGBColor(0x11, 0x11, 0x11)      # Jet black
C_DARK = RGBColor(0x2B, 0x2B, 0x2B)     # Charcoal
C_MUTED = RGBColor(0x6B, 0x6B, 0x68)    # Swiss neutral gray
C_RULE = RGBColor(0xD8, 0xD8, 0xD2)     # Structural hairline
C_BAR_BG = RGBColor(0xE9, 0xE9, 0xE4)   # Bar track
C_BAR = RGBColor(0x3A, 0x3A, 0x38)      # Competitor bar (monochrome charcoal)
C_BAR_LIGHT = RGBColor(0x88, 0x88, 0x84)
C_RED = RGBColor(0xE6, 0x33, 0x12)      # Swiss Signal Vermilion (Orbita highlight)

FONT = "Helvetica Neue"

STACK_LABELS = {
    "orbita": "Orbita (ob)",
    "go": "Go 1.24",
    "springboot": "Spring Boot 3",
    "symfony": "Symfony 7.4",
    "django": "Django 5",
    "rails": "Rails 8 (YJIT)",
    "laravel-octane": "Laravel Octane",
    "laravel-fpm": "Laravel FPM",
}

STACK_SPECS = [
    ("Orbita (ob)", "Rust + Tokio + Luau VM", "Single process (async)", "ob:cache (in-mem)", ".html compiled"),
    ("Go 1.24", "Compiled native binary", "Goroutines (net/http)", "sync.RWMutex map", "html/template"),
    ("Spring Boot 3", "OpenJDK 21 + Tomcat", "Virtual Threads", "In-memory TTL", "Thymeleaf (cached)"),
    ("Symfony 7.4", "PHP 8.4 + OPcache JIT", "FrankenPHP (2 workers)", "FilesystemAdapter", "Twig (cached)"),
    ("Django 5", "Python 3.13 + Gunicorn", "2 workers × 4 threads", "LocMemCache", "Django cached loader"),
    ("Rails 8 (YJIT)", "Ruby 3.4 + YJIT + Puma", "2 workers × 5 threads", "MemoryStore", "ERB"),
    ("Laravel Octane", "PHP 8.4 + OPcache JIT", "FrankenPHP (2 workers)", "File Cache", "Blade (cached)"),
    ("Laravel FPM", "PHP 8.4-FPM + Nginx", "16 static FPM workers", "File Cache", "Blade (cached)"),
]

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
TOTAL_SLIDES = 12


def fmt(n: float, dec: int = 1) -> str:
    if n >= 1000:
        return f"{n:,.0f}".replace(",", ".")
    if dec == 0:
        return f"{n:.0f}"
    return f"{n:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def set_bg(slide, color: RGBColor):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fill_color, line_color=None, line_pt=0):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color and line_pt > 0:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def add_text(slide, x, y, w, h, text, size=12, bold=False, color=C_INK, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = str(text)
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_header(slide, slide_num: int, kicker: str, title: str, subtitle: str = ""):
    set_bg(slide, C_BG)
    # Top red accent bar (left) + hairline across top
    add_rect(slide, Inches(0.65), Inches(0.45), Inches(0.55), Inches(0.06), C_RED)
    add_rect(slide, Inches(1.30), Inches(0.475), Inches(11.38), Inches(0.012), C_RULE)

    # Kicker & slide index
    add_text(slide, Inches(0.65), Inches(0.58), Inches(9.5), Inches(0.28), kicker.upper(), size=9, bold=True, color=C_MUTED)
    add_text(
        slide, Inches(11.3), Inches(0.58), Inches(1.38), Inches(0.28),
        f"{slide_num:02d} / {TOTAL_SLIDES:02d}", size=9, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT,
    )

    # Main title
    add_text(slide, Inches(0.65), Inches(0.86), Inches(12.0), Inches(0.58), title, size=26, bold=True, color=C_INK)
    if subtitle:
        add_text(slide, Inches(0.65), Inches(1.44), Inches(12.0), Inches(0.32), subtitle, size=11, bold=False, color=C_MUTED)

    # Bottom hairline footer
    add_rect(slide, Inches(0.65), Inches(6.98), Inches(12.03), Inches(0.012), C_RULE)
    add_text(
        slide, Inches(0.65), Inches(7.06), Inches(8.5), Inches(0.25),
        "ORBITA STRESS TEST BENCHMARK  ·  DIGITALOCEAN DROPLET $12 (1 vCPU · 2 GB RAM · SQLITE WAL)",
        size=8, bold=False, color=C_MUTED,
    )
    add_text(
        slide, Inches(9.5), Inches(7.06), Inches(3.18), Inches(0.25),
        "VERMELHO = ORBITA (ob)",
        size=8, bold=True, color=C_RED, align=PP_ALIGN.RIGHT,
    )


def draw_swiss_bar_chart(
    slide, x, y, w, h, items, unit: str, higher_is_better: bool = True,
    label_w_in: float = 1.95, val_w_in: float = 1.35, bar_h_in: float = 0.28,
    sub_labels: dict | None = None
):
    """
    items: list of (stack_key, value)
    Draws precision Swiss horizontal bar chart directly as flat vector shapes.
    """
    n = len(items)
    if n == 0:
        return
    max_val = max(v for _, v in items) or 1.0
    row_h = h / n
    bar_x = x + Inches(label_w_in)
    bar_max_w = w - Inches(label_w_in + val_w_in + 0.12)
    val_x = bar_x + bar_max_w + Inches(0.12)

    for idx, (key, val) in enumerate(items):
        ry = y + idx * row_h
        is_orbita = (key == "orbita")
        label = STACK_LABELS[key]

        # Subtle row divider
        if idx > 0:
            add_rect(slide, x, ry - Inches(0.03), w, Inches(0.008), C_RULE)

        # Stack label
        add_text(
            slide, x, ry + (row_h - Inches(bar_h_in)) / 2 - Inches(0.02),
            Inches(label_w_in - 0.1), Inches(0.28),
            label, size=11, bold=is_orbita, color=C_RED if is_orbita else C_INK,
            align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE,
        )

        # Track
        by = ry + (row_h - Inches(bar_h_in)) / 2
        add_rect(slide, bar_x, by, bar_max_w, Inches(bar_h_in), C_BAR_BG)

        # Filled bar
        bw = max(Inches(0.06), bar_max_w * (val / max_val))
        add_rect(slide, bar_x, by, bw, Inches(bar_h_in), C_RED if is_orbita else C_BAR)

        # Value text
        val_txt = f"{fmt(val, 1 if val < 100 else 0)} {unit}"
        if sub_labels and key in sub_labels:
            val_txt = f"{val_txt}  ({sub_labels[key]})"
        add_text(
            slide, val_x, by - Inches(0.02), Inches(val_w_in), Inches(bar_h_in + 0.04),
            val_txt, size=10.5, bold=is_orbita, color=C_RED if is_orbita else C_DARK,
            align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE,
        )


def parse_size_mb(size_str: str) -> float:
    s = str(size_str).strip().upper()
    if s.endswith("GB"):
        return float(s[:-2]) * 1024.0
    if s.endswith("MB"):
        return float(s[:-2])
    return 0.0


def build_deck(data: dict):
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    all_keys = ["orbita", "go", "springboot", "symfony", "django", "rails", "laravel-octane", "laravel-fpm"]

    # =========================================================================
    # SLIDE 01 — COVER (Swiss Poster, Jet Black + Signal Red Block)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_INK)
    # Bold Swiss geometric red block on left
    add_rect(s1, Inches(0.65), Inches(0.65), Inches(0.28), Inches(6.20), C_RED)
    # Horizontal structural rules
    add_rect(s1, Inches(1.25), Inches(0.65), Inches(11.43), Inches(0.015), C_DARK)
    add_rect(s1, Inches(1.25), Inches(5.40), Inches(11.43), Inches(0.015), C_DARK)

    add_text(s1, Inches(1.25), Inches(0.85), Inches(8.0), Inches(0.35),
             "RELATÓRIO COMPARATIVO DE STRESS TEST", size=11, bold=True, color=C_RED)
    add_text(s1, Inches(10.5), Inches(0.85), Inches(2.18), Inches(0.35),
             "01 / 12", size=11, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT)

    add_text(s1, Inches(1.25), Inches(1.65), Inches(11.2), Inches(1.2),
             "ORBITA (ob)", size=64, bold=True, color=C_WHITE)
    add_text(s1, Inches(1.25), Inches(2.85), Inches(11.2), Inches(0.95),
             "vs 7 Stacks de Produção", size=42, bold=False, color=RGBColor(0xD4, 0xD4, 0xCE))
    add_text(s1, Inches(1.25), Inches(3.95), Inches(10.5), Inches(0.8),
             "Go 1.24  ·  Spring Boot 3  ·  Symfony 7.4  ·  Django 5  ·  Rails 8  ·  Laravel Octane  ·  Laravel FPM",
             size=14, bold=False, color=C_MUTED)

    # Bottom metadata grid (3 columns)
    meta = [
        ("AMBIENTE SIMULADO", "Droplet DigitalOcean $12/mês\n1,0 vCPU · 2 GB RAM · Sem Swap"),
        ("BANCO DE DADOS", "SQLite WAL (idêntico em todas)\n1.000 usuários · 50.000 posts"),
        ("COBERTURA", "8 Cenários · 8 Stacks · k6\n0,0% de erro em todas as rodadas"),
    ]
    for i, (k, v) in enumerate(meta):
        mx = Inches(1.25 + i * 3.85)
        add_text(s1, mx, Inches(5.65), Inches(3.6), Inches(0.25), k, size=9, bold=True, color=C_RED)
        add_text(s1, mx, Inches(5.95), Inches(3.6), Inches(0.75), v, size=11, bold=False, color=C_WHITE)

    # =========================================================================
    # SLIDE 02 — EXECUTIVE SUMMARY (4 Massive Swiss KPIs)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, 2, "Resumo Executivo", "Eficiência extrema em 1 vCPU e 2 GB de RAM",
               "Números consolidados do Orbita (Rust + Tokio + Luau VM) frente às 7 stacks mais usadas do mercado.")

    kpis = [
        ("34 ms", "COLD START", "3,2x mais rápido que Go (109 ms)\n131x mais rápido que Spring Boot (4.470 ms)"),
        ("18,4 MiB", "PICO DE RAM (500 VUs)", "2,9x menor que Go (53,9 MiB)\n15x menor que Spring Boot (277,2 MiB)"),
        ("7.387 RPS", "BASELINE (PING + AUTH)", "7,0x Laravel Octane · 25,8x Laravel FPM\n4,8x Rails 8 · 2,6x Django · 1,7x Symfony"),
        ("0,0%", "TAXA DE ERRO", "Zero timeouts, zero 5xx e zero OOM\nem 8 cenários até 500 VUs simultâneos"),
    ]
    for i, (big, label, desc) in enumerate(kpis):
        col = i % 2
        row = i // 2
        kx = Inches(0.65 + col * 6.15)
        ky = Inches(2.05 + row * 2.35)
        add_rect(s2, kx, ky, Inches(5.88), Inches(2.10), C_WHITE, C_RULE, 0.75)
        add_rect(s2, kx, ky, Inches(0.10), Inches(2.10), C_RED if i < 3 else C_INK)
        add_text(s2, kx + Inches(0.28), ky + Inches(0.18), Inches(5.4), Inches(0.25), label, size=9.5, bold=True, color=C_MUTED)
        add_text(s2, kx + Inches(0.28), ky + Inches(0.45), Inches(5.4), Inches(0.82), big, size=42, bold=True, color=C_RED if i < 3 else C_INK)
        add_text(s2, kx + Inches(0.28), ky + Inches(1.36), Inches(5.4), Inches(0.62), desc, size=10.5, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 03 — METODOLOGIA & STACKS
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, 3, "Metodologia & Justiça do Benchmark", "Isolamento rígido e configuração de produção",
               "Cada container rodou isoladamente com --cpus=1.0 --memory=2g --memory-swap=2g e k6 executando fora do container.")

    # Left column: Test rules
    lx = Inches(0.65)
    add_rect(s3, lx, Inches(1.95), Inches(3.65), Inches(4.75), C_INK)
    add_text(s3, lx + Inches(0.25), Inches(2.18), Inches(3.15), Inches(0.3), "REGRAS DO AMBIENTE", size=10, bold=True, color=C_RED)
    rules = [
        ("Hardware Simulado", "1,0 vCPU · 2 GB RAM · Sem swap\n(DigitalOcean Basic Droplet $12/mês)"),
        ("Banco SQLite WAL", "Cópia limpa por container.\nPRAGMA journal_mode=WAL,\nsynchronous=NORMAL, busy_timeout=5000."),
        ("Volume de Dados", "1.000 usuários + 50.000 posts\ncom índices em (tag, id DESC)."),
        ("Otimização Justa", "Todas as stacks em modo produção\n(OPcache JIT, YJIT, Virtual Threads,\nrotas compiladas e views em cache)."),
    ]
    ry = Inches(2.60)
    for rt, rd in rules:
        add_text(s3, lx + Inches(0.25), ry, Inches(3.15), Inches(0.22), rt.upper(), size=8.5, bold=True, color=C_WHITE)
        add_text(s3, lx + Inches(0.25), ry + Inches(0.22), Inches(3.15), Inches(0.70), rd, size=9.5, bold=False, color=RGBColor(0xCC, 0xCC, 0xC6))
        ry += Inches(0.98)

    # Right column: 8-stack specification table
    tx = Inches(4.55)
    tw = Inches(8.13)
    table_shape = s3.shapes.add_table(9, 5, tx, Inches(1.95), tw, Inches(4.75))
    tbl = table_shape.table
    col_widths = [Inches(1.55), Inches(1.95), Inches(1.75), Inches(1.48), Inches(1.40)]
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = cw

    headers = ["STACK", "RUNTIME", "CONCORRÊNCIA", "CACHE", "SSR ENGINE"]
    for ci, htxt in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INK
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(8.5)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for ri, row_vals in enumerate(STACK_SPECS, start=1):
        is_ob = (ri == 1)
        for ci, val in enumerate(row_vals):
            cell = tbl.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = C_WHITE if ri % 2 == 1 else C_BG
            p = cell.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(9)
            r.font.bold = is_ob and ci == 0
            r.font.color.rgb = C_RED if (is_ob and ci == 0) else C_INK

    # =========================================================================
    # SLIDE 04 — OS 8 CENÁRIOS DE STRESS (2x4 Swiss Grid)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, 4, "Desenho Experimental", "Os 8 cenários de stress executados",
               "Cobertura ponta a ponta: overhead HTTP, leitura/escrita SQLite, SSR HTML, cache, CPU e saturação sob 500 VUs.")

    sc_cards = [
        ("01", "Baseline (Ping + Auth)", "GET /api/ping + /api/users/:id", "50 VUs · Mede teto bruto de RPS, roteamento dinâmico, header X-Api-Key e lookup por PK."),
        ("02", "DB Read (Paginação + JOIN)", "GET /api/posts?page&limit=20&tag", "50 VUs · INNER JOIN entre 50k posts e 1k usuários com filtro indexado e ordenação."),
        ("03", "DB Write (INSERT Concorrente)", "POST /api/orders", "50 VUs · Validação de JSON + INSERT concorrente no SQLite WAL testando contenção de locks."),
        ("04", "SSR HTML (50 itens)", "GET /ssr?limit=50", "50 VUs · Query + renderização de tabela HTML completa com escaping contra XSS."),
        ("05", "Cache Hit vs Cache Miss", "GET /api/stats (?nocache=1)", "50 VUs · Agregação GROUP BY em 50k linhas com cache nativo vs full-scan SQLite (controle)."),
        ("06", "CPU-Bound (JSON + SHA-256)", "POST /api/hash (~100 KB)", "30 VUs · Parse de payload JSON de 100 KB + 100 hashes SHA-256 encadeados em 1 vCPU."),
        ("07", "Saturação (500 VUs) + Soak", "Mix realista de 5 endpoints", "Ramp-up 50→500 VUs + soak sustentado em 150 VUs. Avalia tail latency p95 e memory leaks."),
        ("08", "Footprint Operacional", "Docker stats + Cold Start", "Tamanho da imagem Docker, tempo até primeiro 200 OK, RAM idle e pico sob 500 VUs."),
    ]
    for i, (num, title, ep, desc) in enumerate(sc_cards):
        col = i % 4
        row = i // 4
        cx = Inches(0.65 + col * 3.06)
        cy = Inches(1.95 + row * 2.42)
        add_rect(s4, cx, cy, Inches(2.86), Inches(2.20), C_WHITE, C_RULE, 0.75)
        add_rect(s4, cx, cy, Inches(2.86), Inches(0.06), C_RED if i in (0, 3, 6, 7) else C_INK)
        add_text(s4, cx + Inches(0.16), cy + Inches(0.16), Inches(0.5), Inches(0.32), num, size=18, bold=True, color=C_RED)
        add_text(s4, cx + Inches(0.16), cy + Inches(0.52), Inches(2.54), Inches(0.35), title, size=10.5, bold=True, color=C_INK)
        add_text(s4, cx + Inches(0.16), cy + Inches(0.88), Inches(2.54), Inches(0.28), ep, size=8, bold=True, color=C_MUTED)
        add_text(s4, cx + Inches(0.16), cy + Inches(1.20), Inches(2.54), Inches(0.90), desc, size=8.8, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 05 — CENÁRIO 1: BASELINE
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, 5, "Cenário 1 · Overhead do Runtime", "Baseline: Roteamento, Auth Header & PK Lookup",
               "50 VUs · GET /api/ping + GET /api/users/:id (maior RPS é melhor). Orbita fica em 2º lugar geral, atrás apenas do Go compilado.")

    items_1 = sorted([(k, data[k]["scenarios"]["1_baseline"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_1 = {k: f"p50 {fmt(data[k]['scenarios']['1_baseline']['p50_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s5, Inches(0.65), Inches(1.98), Inches(8.6), Inches(4.70), items_1, "RPS", sub_labels=subs_1, val_w_in=2.15)

    # Right analytical callout rail
    rx = Inches(9.55)
    add_rect(s5, rx, Inches(1.98), Inches(3.13), Inches(4.70), C_WHITE, C_RULE, 0.75)
    add_rect(s5, rx, Inches(1.98), Inches(3.13), Inches(0.08), C_RED)
    add_text(s5, rx + Inches(0.22), Inches(2.20), Inches(2.7), Inches(0.3), "LEITURA DOS DADOS", size=9.5, bold=True, color=C_RED)
    add_text(s5, rx + Inches(0.22), Inches(2.58), Inches(2.7), Inches(0.75), "7.387 RPS", size=30, bold=True, color=C_INK)
    add_text(s5, rx + Inches(0.22), Inches(3.25), Inches(2.7), Inches(3.2),
             "• 1,64x Spring Boot 3 (4.495)\n"
             "• 1,68x Symfony 7.4 (4.406)\n"
             "• 2,63x Django 5 (2.804)\n"
             "• 4,82x Rails 8 YJIT (1.534)\n"
             "• 7,05x Laravel Octane (1.048)\n"
             "• 25,8x Laravel FPM (286)\n\n"
             "Latência p95 do Orbita foi de apenas 9,5 ms em 50 VUs.",
             size=10, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 06 — CENÁRIOS 2 & 3: DB READ VS DB WRITE
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, 6, "Cenários 2 & 3 · SQLite WAL sob Concorrência", "Leitura Paginada (JOIN 50k) vs Escrita Concorrente (INSERT)",
               "50 VUs · Todas as stacks com WAL + busy_timeout=5000 e 0,0% de erros de lock (SQLITE_BUSY).")

    # Left: DB Read
    add_text(s6, Inches(0.65), Inches(1.92), Inches(5.8), Inches(0.3), "CENÁRIO 2 — DB READ (PAGINAÇÃO + JOIN)", size=10, bold=True, color=C_INK)
    items_2 = sorted([(k, data[k]["scenarios"]["2_db_read"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s6, Inches(0.65), Inches(2.26), Inches(5.75), Inches(4.45), items_2, "RPS", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    # Vertical hairline divider
    add_rect(s6, Inches(6.65), Inches(1.95), Inches(0.012), Inches(4.78), C_RULE)

    # Right: DB Write
    add_text(s6, Inches(6.90), Inches(1.92), Inches(5.8), Inches(0.3), "CENÁRIO 3 — DB WRITE (VALIDAÇÃO + INSERT)", size=10, bold=True, color=C_INK)
    items_3 = sorted([(k, data[k]["scenarios"]["3_db_write"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s6, Inches(6.90), Inches(2.26), Inches(5.78), Inches(4.45), items_3, "RPS", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    # =========================================================================
    # SLIDE 07 — CENÁRIO 4: SSR HTML
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, 7, "Cenário 4 · Fullstack Server-Side Rendering", "Renderização HTML Dinâmica (50 itens + XSS Escaping)",
               "50 VUs · GET /ssr?limit=50. Templates .html compilados do Orbita superam Go, Spring Boot, Rails, Django e Laravel.")

    items_4 = sorted([(k, data[k]["scenarios"]["4_ssr"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_4 = {k: f"p95 {fmt(data[k]['scenarios']['4_ssr']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s7, Inches(0.65), Inches(1.98), Inches(8.6), Inches(4.70), items_4, "RPS", sub_labels=subs_4, val_w_in=2.15)

    add_rect(s7, rx, Inches(1.98), Inches(3.13), Inches(4.70), C_WHITE, C_RULE, 0.75)
    add_rect(s7, rx, Inches(1.98), Inches(3.13), Inches(0.08), C_RED)
    add_text(s7, rx + Inches(0.22), Inches(2.20), Inches(2.7), Inches(0.3), "DESTAQUE SSR", size=9.5, bold=True, color=C_RED)
    add_text(s7, rx + Inches(0.22), Inches(2.58), Inches(2.7), Inches(0.75), "1.604 RPS", size=30, bold=True, color=C_INK)
    add_text(s7, rx + Inches(0.22), Inches(3.25), Inches(2.7), Inches(3.2),
             "Orbita superou Go (1.546 RPS) e Spring Boot Thymeleaf (1.468 RPS), com latência p95 de 37,5 ms (vs 93,9 ms no Go e 84,5 ms no Spring Boot).\n\n"
             "Symfony + Twig compilado em PHP liderou (2.823 RPS). Frente a Laravel Octane (508) e Django (608), Orbita foi 3,2x e 2,6x mais rápido.",
             size=10, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 08 — CENÁRIO 5: CACHE HIT VS CACHE MISS
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, 8, "Cenário 5 · Cache Nativo vs Full Scan SQLite", "Cache Hit (5a) & Controle de Justiça Cache Miss (5b)",
               "50 VUs · Agregação GROUP BY em 50.000 linhas com cache local (sem Redis) vs execução direta no banco.")

    add_text(s8, Inches(0.65), Inches(1.92), Inches(5.8), Inches(0.3), "5a — CACHE HIT (TTL 60s, RPS)", size=10, bold=True, color=C_INK)
    items_5a = sorted([(k, data[k]["scenarios"]["5a_cache_hit"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s8, Inches(0.65), Inches(2.26), Inches(5.75), Inches(4.45), items_5a, "RPS", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    add_rect(s8, Inches(6.65), Inches(1.95), Inches(0.012), Inches(4.78), C_RULE)

    add_text(s8, Inches(6.90), Inches(1.92), Inches(5.8), Inches(0.3), "5b — CACHE MISS (FULL SCAN SQLITE, RPS)", size=10, bold=True, color=C_INK)
    items_5b = sorted([(k, data[k]["scenarios"]["5b_cache_miss"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s8, Inches(6.90), Inches(2.26), Inches(5.78), Inches(4.45), items_5b, "RPS", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    # =========================================================================
    # SLIDE 09 — CENÁRIO 6: CPU-BOUND (100KB JSON + SHA-256)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, 9, "Cenário 6 · Contenção de 1 vCPU", "CPU-Bound: Parse de JSON 100 KB + 100x SHA-256",
               "30 VUs · POST /api/hash. Revela custo de desserialização JSON e hashing criptográfico sob 1 único núcleo.")

    items_6 = sorted([(k, data[k]["scenarios"]["6_cpu_crypto"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_6 = {k: f"p95 {fmt(data[k]['scenarios']['6_cpu_crypto']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s9, Inches(0.65), Inches(1.98), Inches(8.6), Inches(4.70), items_6, "RPS", sub_labels=subs_6, val_w_in=2.15)

    add_rect(s9, rx, Inches(1.98), Inches(3.13), Inches(4.70), C_WHITE, C_RULE, 0.75)
    add_rect(s9, rx, Inches(1.98), Inches(3.13), Inches(0.08), C_RED)
    add_text(s9, rx + Inches(0.22), Inches(2.20), Inches(2.7), Inches(0.3), "ANÁLISE DE CPU", size=9.5, bold=True, color=C_RED)
    add_text(s9, rx + Inches(0.22), Inches(2.58), Inches(2.7), Inches(0.75), "860 RPS", size=30, bold=True, color=C_INK)
    add_text(s9, rx + Inches(0.22), Inches(3.25), Inches(2.7), Inches(3.2),
             "• Java 21 (JIT C2 + intrinsics SHA-256 ARMv8) lidera com 2.128 RPS.\n"
             "• Python/Django (C hashlib + json em C) faz 1.375 RPS.\n"
             "• Orbita (860 RPS, p95 40,0 ms) chega próximo do Go (981 RPS, p95 96,3 ms) com latência de cauda 2,4x mais estável.\n"
             "• Supera Symfony (596), Rails (544), Octane (188) e FPM (105).",
             size=9.8, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 10 — CENÁRIO 7: SATURAÇÃO 500 VUs + SOAK
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, 10, "Cenário 7 · Teste de Estresse Realista (Mix de 5 Rotas)", "Saturação até 500 VUs + Soak Test Contínuo",
               "Ramp-up 50→150→300→500 VUs + soak em 150 VUs. Esquerda: RPS (maior é melhor). Direita: p95 ms (menor é melhor).")

    add_text(s10, Inches(0.65), Inches(1.92), Inches(5.8), Inches(0.3), "THROUGHPUT SUSTENTADO (RPS — MAIOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_7r = sorted([(k, data[k]["scenarios"]["7_saturation_soak"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s10, Inches(0.65), Inches(2.26), Inches(5.75), Inches(4.45), items_7r, "RPS", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    add_rect(s10, Inches(6.65), Inches(1.95), Inches(0.012), Inches(4.78), C_RULE)

    add_text(s10, Inches(6.90), Inches(1.92), Inches(5.8), Inches(0.3), "TAIL LATENCY p95 (ms — MENOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_7l = sorted([(k, data[k]["scenarios"]["7_saturation_soak"]["p95_ms"]) for k in all_keys], key=lambda x: x[1])
    draw_swiss_bar_chart(s10, Inches(6.90), Inches(2.26), Inches(5.78), Inches(4.45), items_7l, "ms", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    # =========================================================================
    # SLIDE 11 — CENÁRIO 8: FOOTPRINT OPERACIONAL (RAM & COLD START)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, 11, "Cenário 8 · Eficiência de Infraestrutura", "Footprint Operacional: Pico de RAM & Cold Start",
               "Num Droplet de $12 (2 GB RAM), sobrar memória significa mais page cache do SO para o SQLite e menor risco de OOM.")

    add_text(s11, Inches(0.65), Inches(1.92), Inches(5.8), Inches(0.3), "PICO DE RAM SOB 500 VUs (MiB — MENOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_ram = sorted([(k, data[k]["footprint"]["peak_mem_mib"]) for k in all_keys], key=lambda x: x[1])
    draw_swiss_bar_chart(s11, Inches(0.65), Inches(2.26), Inches(5.75), Inches(4.45), items_ram, "MiB", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    add_rect(s11, Inches(6.65), Inches(1.95), Inches(0.012), Inches(4.78), C_RULE)

    add_text(s11, Inches(6.90), Inches(1.92), Inches(5.8), Inches(0.3), "COLD START ATÉ 200 OK (ms — MENOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_boot = sorted([(k, data[k]["footprint"]["cold_start_ms"]) for k in all_keys], key=lambda x: x[1])
    draw_swiss_bar_chart(s11, Inches(6.90), Inches(2.26), Inches(5.78), Inches(4.45), items_boot, "ms", label_w_in=1.55, val_w_in=1.05, bar_h_in=0.24)

    # =========================================================================
    # SLIDE 12 — MATRIZ COMPLETA & CONCLUSÕES
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, 12, "Síntese & Veredito", "Matriz Completa de Resultados (8 Stacks × 8 Cenários)",
               "Todos os números coletados em ambiente idêntico (1 vCPU, 2 GB RAM, SQLite WAL, 0% de erro).")

    # Master summary table
    t12_shape = s12.shapes.add_table(9, 9, Inches(0.65), Inches(1.90), Inches(12.03), Inches(3.25))
    t12 = t12_shape.table
    w12 = [Inches(1.68), Inches(1.22), Inches(1.18), Inches(1.22), Inches(1.18), Inches(1.22), Inches(1.55), Inches(1.38), Inches(1.40)]
    for ci, cw in enumerate(w12):
        t12.columns[ci].width = cw

    h12 = ["STACK", "BASELINE", "DB READ", "DB WRITE", "SSR HTML", "CACHE HIT", "500 VUs (p95)", "COLD START", "PICO RAM"]
    for ci, htxt in enumerate(h12):
        cell = t12.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INK
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(8)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for ri, k in enumerate(all_keys, start=1):
        is_ob = (k == "orbita")
        sc = data[k]["scenarios"]
        fp = data[k]["footprint"]
        vals = [
            STACK_LABELS[k],
            fmt(sc["1_baseline"]["rps"], 0),
            fmt(sc["2_db_read"]["rps"], 0),
            fmt(sc["3_db_write"]["rps"], 0),
            fmt(sc["4_ssr"]["rps"], 0),
            fmt(sc["5a_cache_hit"]["rps"], 0),
            f"{fmt(sc['7_saturation_soak']['rps'], 0)} ({fmt(sc['7_saturation_soak']['p95_ms'], 0)}ms)",
            f"{fmt(fp['cold_start_ms'], 0)} ms",
            f"{fmt(fp['peak_mem_mib'], 1)} MiB",
        ]
        for ci, val in enumerate(vals):
            cell = t12.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0xFD, 0xEC, 0xE8) if is_ob else (C_WHITE if ri % 2 == 1 else C_BG)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(8.8)
            r.font.bold = is_ob
            r.font.color.rgb = C_RED if is_ob else C_INK

    # Bottom 3 Swiss editorial conclusions
    conclusions = [
        ("01 · DOMÍNIO SOBRE FRAMEWORKS DINÂMICOS",
         "Orbita entrega 2,4x a 25,8x mais RPS que Django, Rails 8 e Laravel (Octane/FPM), com latência p95 muito menor e sem precisar de Redis ou Nginx."),
        ("02 · COMPETITIVO CONTRA GO & JAVA 21",
         "Go e Spring Boot lideram em throughput puro compilado/JIT, mas o Orbita vence ambos em SSR HTML (1.604 RPS) e entrega p95 melhor que Go em 500 VUs."),
        ("03 · CAMPEÃO ABSOLUTO EM FOOTPRINT",
         "34 ms de boot e 18,4 MiB de RAM no pico (3x menos que Go, 4x menos que Symfony, 15x menos que Spring Boot) — ideal para servidores enxutos de $12."),
    ]
    for i, (ct, cd) in enumerate(conclusions):
        cx = Inches(0.65 + i * 4.10)
        cy = Inches(5.38)
        add_rect(s12, cx, cy, Inches(3.83), Inches(0.05), C_RED if i == 2 else C_INK)
        add_text(s12, cx, cy + Inches(0.12), Inches(3.83), Inches(0.28), ct, size=9, bold=True, color=C_RED if i == 2 else C_INK)
        add_text(s12, cx, cy + Inches(0.42), Inches(3.83), Inches(1.05), cd, size=9.2, bold=False, color=C_DARK)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    print(f"[OK] Generated Swiss Design PPTX: {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    summary = json.loads(SUMMARY_PATH.read_text())
    build_deck(summary)
