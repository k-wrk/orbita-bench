#!/usr/bin/env python3
"""
Generates an executive-friendly Swiss Design (International Typographic Style)
16:9 PowerPoint deck tailored for PMs, POs, and non-technical stakeholders,
with detailed, jargon-free scenario explanations and business impact analysis.

Run with:
  uv run --with python-pptx python3 k6/generate_ppt_executivo.py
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
OUT_PATH = ROOT / "results" / "orbita-benchmark-executivo-swiss.pptx"

# Swiss International Typographic Style Palette
C_BG = RGBColor(0xF7, 0xF7, 0xF5)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INK = RGBColor(0x11, 0x11, 0x11)
C_DARK = RGBColor(0x2B, 0x2B, 0x2B)
C_MUTED = RGBColor(0x6B, 0x6B, 0x68)
C_RULE = RGBColor(0xD8, 0xD8, 0xD2)
C_BAR_BG = RGBColor(0xE9, 0xE9, 0xE4)
C_BAR = RGBColor(0x3A, 0x3A, 0x38)
C_RED = RGBColor(0xE6, 0x33, 0x12)
C_RED_TINT = RGBColor(0xFD, 0xEC, 0xE8)

FONT = "Helvetica Neue"

STACK_LABELS = {
    "orbita": "Orbita (ob)",
    "go": "Go 1.24",
    "springboot": "Spring Boot 3",
    "symfony": "Symfony 7.4",
    "django": "Django 5",
    "rails": "Rails 8",
    "laravel-octane": "Laravel Octane",
    "laravel-fpm": "Laravel FPM",
}

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
TOTAL_SLIDES = 15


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
    add_rect(slide, Inches(0.65), Inches(0.45), Inches(0.55), Inches(0.06), C_RED)
    add_rect(slide, Inches(1.30), Inches(0.475), Inches(11.38), Inches(0.012), C_RULE)

    add_text(slide, Inches(0.65), Inches(0.58), Inches(9.5), Inches(0.28), kicker.upper(), size=9, bold=True, color=C_MUTED)
    add_text(
        slide, Inches(11.3), Inches(0.58), Inches(1.38), Inches(0.28),
        f"{slide_num:02d} / {TOTAL_SLIDES:02d}", size=9, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT,
    )

    add_text(slide, Inches(0.65), Inches(0.86), Inches(12.0), Inches(0.56), title, size=25, bold=True, color=C_INK)
    if subtitle:
        add_text(slide, Inches(0.65), Inches(1.42), Inches(12.0), Inches(0.32), subtitle, size=11, bold=False, color=C_MUTED)

    add_rect(slide, Inches(0.65), Inches(6.98), Inches(12.03), Inches(0.012), C_RULE)
    add_text(
        slide, Inches(0.65), Inches(7.06), Inches(8.8), Inches(0.25),
        "ESTUDO EXECUTIVO DE PERFORMANCE  ·  SERVIDOR DE US$ 12/MÊS (1 vCPU · 2 GB RAM)  ·  8 TECNOLOGIAS",
        size=8, bold=False, color=C_MUTED,
    )
    add_text(
        slide, Inches(9.6), Inches(7.06), Inches(3.08), Inches(0.25),
        "VERMELHO = ORBITA",
        size=8, bold=True, color=C_RED, align=PP_ALIGN.RIGHT,
    )


def draw_swiss_bar_chart(
    slide, x, y, w, h, items, unit: str,
    label_w_in: float = 1.75, val_w_in: float = 1.65, bar_h_in: float = 0.27,
    sub_labels: dict | None = None
):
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

        if idx > 0:
            add_rect(slide, x, ry - Inches(0.025), w, Inches(0.008), C_RULE)

        add_text(
            slide, x, ry + (row_h - Inches(bar_h_in)) / 2 - Inches(0.02),
            Inches(label_w_in - 0.10), Inches(0.28),
            label, size=10.5, bold=is_orbita, color=C_RED if is_orbita else C_INK,
            align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE,
        )

        by = ry + (row_h - Inches(bar_h_in)) / 2
        add_rect(slide, bar_x, by, bar_max_w, Inches(bar_h_in), C_BAR_BG)

        bw = max(Inches(0.06), bar_max_w * (val / max_val))
        add_rect(slide, bar_x, by, bw, Inches(bar_h_in), C_RED if is_orbita else C_BAR)

        val_txt = f"{fmt(val, 1 if val < 100 else 0)} {unit}"
        if sub_labels and key in sub_labels:
            val_txt = f"{val_txt}  ({sub_labels[key]})"
        add_text(
            slide, val_x, by - Inches(0.02), Inches(val_w_in), Inches(bar_h_in + 0.04),
            val_txt, size=10, bold=is_orbita, color=C_RED if is_orbita else C_DARK,
            align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE,
        )


def add_business_context_panel(slide, x, y, w, h, what_simulates: str, how_it_works: str, business_impact: str, highlight_kpi: str, highlight_sub: str):
    """
    Right-hand Swiss editorial card explaining a scenario in plain business language
    for PMs, POs, and stakeholders.
    """
    add_rect(slide, x, y, w, h, C_WHITE, C_RULE, 0.75)
    add_rect(slide, x, y, w, Inches(0.08), C_RED)

    pad = Inches(0.22)
    inner_w = w - Inches(0.44)

    # Highlight KPI at top
    add_text(slide, x + pad, y + Inches(0.20), inner_w, Inches(0.55), highlight_kpi, size=26, bold=True, color=C_RED)
    add_text(slide, x + pad, y + Inches(0.74), inner_w, Inches(0.32), highlight_sub, size=9, bold=True, color=C_MUTED)
    add_rect(slide, x + pad, y + Inches(1.12), inner_w, Inches(0.012), C_RULE)

    # 1. O que simula no produto
    add_text(slide, x + pad, y + Inches(1.24), inner_w, Inches(0.22), "O QUE SIMULA NO PRODUTO", size=8.5, bold=True, color=C_INK)
    add_text(slide, x + pad, y + Inches(1.48), inner_w, Inches(0.88), what_simulates, size=9.5, bold=False, color=C_DARK)

    # 2. Como o teste funciona
    add_text(slide, x + pad, y + Inches(2.42), inner_w, Inches(0.22), "COMO O TESTE FUNCIONA", size=8.5, bold=True, color=C_INK)
    add_text(slide, x + pad, y + Inches(2.66), inner_w, Inches(0.88), how_it_works, size=9.5, bold=False, color=C_DARK)

    # 3. Impacto para o negócio
    add_rect(slide, x + pad, y + Inches(3.62), inner_w, Inches(0.012), C_RULE)
    add_text(slide, x + pad, y + Inches(3.74), inner_w, Inches(0.22), "IMPACTO PARA O NEGÓCIO", size=8.5, bold=True, color=C_RED)
    add_text(slide, x + pad, y + Inches(3.98), inner_w, Inches(0.82), business_impact, size=9.5, bold=False, color=C_INK)


def build_executive_deck(data: dict):
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    all_keys = ["orbita", "go", "springboot", "symfony", "django", "rails", "laravel-octane", "laravel-fpm"]

    # =========================================================================
    # SLIDE 01 — COVER (Swiss Poster)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_INK)
    add_rect(s1, Inches(0.65), Inches(0.65), Inches(0.28), Inches(6.20), C_RED)
    add_rect(s1, Inches(1.25), Inches(0.65), Inches(11.43), Inches(0.015), C_DARK)
    add_rect(s1, Inches(1.25), Inches(5.35), Inches(11.43), Inches(0.015), C_DARK)

    add_text(s1, Inches(1.25), Inches(0.85), Inches(8.5), Inches(0.32),
             "ESTUDO EXECUTIVO DE PERFORMANCE & CUSTO DE INFRAESTRUTURA", size=10.5, bold=True, color=C_RED)
    add_text(s1, Inches(10.5), Inches(0.85), Inches(2.18), Inches(0.32),
             f"01 / {TOTAL_SLIDES:02d}", size=10.5, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT)

    add_text(s1, Inches(1.25), Inches(1.62), Inches(11.2), Inches(1.15),
             "ORBITA EM PRODUÇÃO", size=58, bold=True, color=C_WHITE)
    add_text(s1, Inches(1.25), Inches(2.78), Inches(11.2), Inches(0.90),
             "Quanto entrega um servidor de US$ 12/mês?", size=34, bold=False, color=RGBColor(0xD4, 0xD4, 0xCE))
    add_text(s1, Inches(1.25), Inches(3.82), Inches(10.8), Inches(0.95),
             "Comparativo prático e sem jargão entre o Orbita e as 7 tecnologias web mais usadas no mercado:\n"
             "Go · Spring Boot (Java) · Symfony (PHP) · Django (Python) · Ruby on Rails · Laravel (Octane & FPM)",
             size=13.5, bold=False, color=C_MUTED)

    meta = [
        ("PÚBLICO-ALVO", "PMs, POs e Stakeholders\nFoco em experiência, risco e custo"),
        ("MÁQUINA TESTADA", "Servidor básico de US$ 12/mês\n1 núcleo de CPU · 2 GB de memória"),
        ("RESULTADO GERAL", "Líder em 6 de 8 cenários\n0,0% de falhas sob carga extrema"),
    ]
    for i, (k, v) in enumerate(meta):
        mx = Inches(1.25 + i * 3.85)
        add_text(s1, mx, Inches(5.60), Inches(3.6), Inches(0.25), k, size=9, bold=True, color=C_RED)
        add_text(s1, mx, Inches(5.90), Inches(3.6), Inches(0.75), v, size=11, bold=False, color=C_WHITE)

    # =========================================================================
    # SLIDE 02 — RESUMO PARA LIDERANÇA (4 KPIs de Negócio)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, 2, "Resumo Executivo", "O que os números significam para o produto e o orçamento",
               "Mesmo rodando em uma máquina de entrada de US$ 12/mês, o Orbita entregou performance de nível corporativo.")

    kpis = [
        ("7.373 req/s", "CAPACIDADE EM PICO (BLACK FRIDAY)",
         "Em simulação de pico misto (500 robôs sem pausa), o Orbita atendeu 1,8x mais acessos que Go, 1,7x mais que Java e 8,5x mais que Laravel Octane."),
        ("78 ms", "TEMPO DE RESPOSTA NO PICO (p95)",
         "Abaixo de 100 ms o cérebro humano percebe a tela como instantânea. 95% dos clientes receberam resposta em menos de 0,08 segundo mesmo sob estresse."),
        ("US$ 12/mês", "EFICIÊNCIA POR DÓLAR",
         "Capacidade equivalente à de dezenas de milhares de usuários reais ativos simultaneamente em 1 único servidor básico, sem precisar de Redis ou cluster."),
        ("0,0% falhas", "ESTABILIDADE & CONFIABILIDADE",
         "Zero erros de servidor, zero quedas por falta de memória e zero travamentos em banco de dados durante toda a bateria de 8 testes."),
    ]
    for i, (big, label, desc) in enumerate(kpis):
        col = i % 2
        row = i // 2
        kx = Inches(0.65 + col * 6.15)
        ky = Inches(2.02 + row * 2.38)
        add_rect(s2, kx, ky, Inches(5.88), Inches(2.14), C_WHITE, C_RULE, 0.75)
        add_rect(s2, kx, ky, Inches(0.10), Inches(2.14), C_RED if i < 3 else C_INK)
        add_text(s2, kx + Inches(0.28), ky + Inches(0.18), Inches(5.4), Inches(0.24), label, size=9, bold=True, color=C_MUTED)
        add_text(s2, kx + Inches(0.28), ky + Inches(0.46), Inches(5.4), Inches(0.74), big, size=38, bold=True, color=C_RED if i < 3 else C_INK)
        add_text(s2, kx + Inches(0.28), ky + Inches(1.26), Inches(5.4), Inches(0.76), desc, size=10, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 03 — GLOSSÁRIO VISUAL (SEM JARGÃO TÉCNICO)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, 3, "Guia Rápido de Leitura", "Como interpretar as métricas sem precisar ser técnico",
               "Cinco conceitos simples que explicam todos os gráficos desta apresentação.")

    glossary = [
        ("RPS", "Requisições por Segundo", "MAIOR É MELHOR",
         "É como a vazão dos caixas de um supermercado: quantos pedidos ou telas o servidor consegue atender a cada segundo. Mais RPS = mais clientes simultâneos na mesma máquina."),
        ("p95 (ms)", "Tempo de Resposta (95%)", "MENOR É MELHOR",
         "Tempo máximo que 95% dos usuários esperam (em milissegundos). Ignora a média otimista e mostra a experiência real de quem pega fila. Abaixo de 100 ms parece instantâneo."),
        ("VUs", "Usuários Virtuais (Robôs)", "INTENSIDADE DA CARGA",
         "Robôs disparando cliques sem parar, sem pausa para ler a tela. Por isso, 500 VUs equivalem a dezenas de milhares de pessoas reais navegando no produto ao mesmo tempo."),
        ("Cold Start", "Tempo de Inicialização", "MENOR É MELHOR",
         "Quanto tempo a aplicação leva para ficar no ar após um deploy, reinício ou aumento automático de servidores. Quanto menor, menos risco de indisponibilidade."),
        ("RAM (MiB)", "Consumo de Memória", "MENOR É MELHOR",
         "Quanto dos 2.048 MiB (2 GB) da máquina cada tecnologia ocupa. Consumir pouca memória deixa folga para o banco de dados e evita que o servidor caia em picos inesperados."),
    ]
    for i, (code, name, dir_txt, expl) in enumerate(glossary):
        gx = Inches(0.65 + i * 2.45)
        gy = Inches(2.00)
        add_rect(s3, gx, gy, Inches(2.26), Inches(4.70), C_WHITE, C_RULE, 0.75)
        add_rect(s3, gx, gy, Inches(2.26), Inches(0.08), C_RED if i < 2 else C_INK)
        add_text(s3, gx + Inches(0.16), gy + Inches(0.22), Inches(1.94), Inches(0.45), code, size=22, bold=True, color=C_RED if i < 2 else C_INK)
        add_text(s3, gx + Inches(0.16), gy + Inches(0.72), Inches(1.94), Inches(0.42), name, size=10.5, bold=True, color=C_INK)
        add_rect(s3, gx + Inches(0.16), gy + Inches(1.22), Inches(1.94), Inches(0.26), C_RED_TINT if i < 2 else C_BG)
        add_text(s3, gx + Inches(0.16), gy + Inches(1.25), Inches(1.94), Inches(0.22), dir_txt, size=7.8, bold=True, color=C_RED if i < 2 else C_DARK, align=PP_ALIGN.CENTER)
        add_text(s3, gx + Inches(0.16), gy + Inches(1.64), Inches(1.94), Inches(2.85), expl, size=9.6, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 04 — METODOLOGIA (MESMA PISTA, MESMO COMBUSTÍVEL)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, 4, "Transparência & Justiça do Teste", "A mesma pista, o mesmo motor: como garantimos um teste justo",
               "Nenhuma tecnologia teve vantagem artificial — todas foram configuradas seguindo as melhores práticas de produção.")

    pillars = [
        ("01", "ISOLAMENTO TOTAL",
         "Apenas 1 tecnologia rodou por vez, trancada em um container limitado exatamente a 1 vCPU e 2 GB de RAM (sem memória extra em disco). O gerador de carga rodou por fora."),
        ("02", "MESMO BANCO DE DADOS",
         "Todas receberam uma cópia limpa e idêntica do mesmo banco de dados (SQLite em modo WAL) contendo 1.000 usuários e 50.000 artigos/registros com índices."),
        ("03", "CONFIGURAÇÃO DE PRODUÇÃO",
         "Laravel (FPM e Octane), Symfony, Rails, Django, Spring Boot e Go rodaram com compiladores JIT, caches de rota/visão e threads otimizadas — nunca em modo de desenvolvimento."),
    ]
    for i, (num, title, desc) in enumerate(pillars):
        px = Inches(0.65 + i * 4.10)
        py = Inches(1.98)
        add_rect(s4, px, py, Inches(3.83), Inches(2.25), C_WHITE, C_RULE, 0.75)
        add_rect(s4, px, py, Inches(3.83), Inches(0.06), C_RED if i == 0 else C_INK)
        add_text(s4, px + Inches(0.20), py + Inches(0.18), Inches(0.6), Inches(0.35), num, size=20, bold=True, color=C_RED)
        add_text(s4, px + Inches(0.20), py + Inches(0.58), Inches(3.43), Inches(0.30), title, size=11, bold=True, color=C_INK)
        add_text(s4, px + Inches(0.20), py + Inches(0.92), Inches(3.43), Inches(1.20), desc, size=9.8, bold=False, color=C_DARK)

    # Bottom strip: The 8 technologies tested
    add_rect(s4, Inches(0.65), Inches(4.52), Inches(12.03), Inches(2.20), C_INK)
    add_text(s4, Inches(0.90), Inches(4.72), Inches(11.5), Inches(0.28),
             "AS 8 TECNOLOGIAS AVALIADAS NESTE ESTUDO", size=9.5, bold=True, color=C_RED)

    tech_grid = [
        ("Orbita (ob)", "Nossa plataforma: motor Rust + Lua compilada + banco e cache integrados"),
        ("Go 1.24", "Referência de mercado em alta performance compilada (Google)"),
        ("Spring Boot 3", "Padrão corporativo em Java 21 com Virtual Threads"),
        ("Symfony 7.4", "Framework PHP corporativo rodando em servidor moderno FrankenPHP"),
        ("Django 5", "Principal framework web em Python com Gunicorn"),
        ("Rails 8", "Framework Ruby tradicional com compilador YJIT ativado"),
        ("Laravel Octane", "Laravel em modo de alta velocidade (memória persistente FrankenPHP)"),
        ("Laravel FPM", "Laravel na arquitetura tradicional (Nginx + PHP-FPM)"),
    ]
    for i, (tn, td) in enumerate(tech_grid):
        col = i % 4
        row = i // 4
        tx = Inches(0.90 + col * 2.95)
        ty = Inches(5.12 + row * 0.76)
        add_text(s4, tx, ty, Inches(2.75), Inches(0.22), tn, size=10, bold=True, color=C_RED if i == 0 else C_WHITE)
        add_text(s4, tx, ty + Inches(0.22), Inches(2.75), Inches(0.48), td, size=8.3, bold=False, color=RGBColor(0xC8, 0xC8, 0xC2))

    # =========================================================================
    # SLIDE 05 — CENÁRIO 1: BASELINE (ACESSO RÁPIDO & LOGIN)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, 5, "Cenário 1 de 8 · Velocidade Base", "Acesso Rápido, Autenticação e Consulta de Perfil",
               "Mede a velocidade mínima da tecnologia antes de qualquer regra complexa de negócio (50 usuários virtuais simultâneos).")

    items_1 = sorted([(k, data[k]["scenarios"]["1_baseline"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_1 = {k: f"p95 {fmt(data[k]['scenarios']['1_baseline']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s5, Inches(0.65), Inches(1.98), Inches(7.75), Inches(4.75), items_1, "RPS", sub_labels=subs_1, val_w_in=2.10)

    add_business_context_panel(
        s5, Inches(8.65), Inches(1.98), Inches(4.03), Inches(4.75),
        what_simulates="Um cliente abrindo o aplicativo: o sistema verifica se o servidor está ativo, valida a chave de acesso (autenticação) e busca os dados básicos do usuário.",
        how_it_works="50 robôs disparam continuamente verificações de saúde (/api/ping) e buscas de perfil por ID (/api/users/:id) com validação de credencial no cabeçalho.",
        business_impact="Orbita empata tecnicamente com Go (19,3 mil req/s) e é 18x mais rápido que Laravel Octane e 67x que Laravel FPM — resposta em apenas 3,9 ms.",
        highlight_kpi="19.271 RPS",
        highlight_sub="Empate técnico com Go · 18x Laravel Octane",
    )

    # =========================================================================
    # SLIDE 06 — CENÁRIO 2: DB READ (BUSCA E LISTAGEM DE CATÁLOGO)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, 6, "Cenário 2 de 8 · Leitura de Dados", "Navegação em Catálogo / Feed com 50.000 Registros",
               "Simula listagens paginadas com filtro por categoria e cruzamento de autor no banco de dados (50 VUs).")

    items_2 = sorted([(k, data[k]["scenarios"]["2_db_read"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_2 = {k: f"p95 {fmt(data[k]['scenarios']['2_db_read']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s6, Inches(0.65), Inches(1.98), Inches(7.75), Inches(4.75), items_2, "RPS", sub_labels=subs_2, val_w_in=2.10)

    add_business_context_panel(
        s6, Inches(8.65), Inches(1.98), Inches(4.03), Inches(4.75),
        what_simulates="Usuários navegando por uma vitrine de e-commerce, timeline de notícias ou listagem de chamados filtrando por categoria e avançando páginas.",
        how_it_works="50 robôs consultam uma base de 50.000 registros cruzando duas tabelas (posts + autores), ordenando pelos mais recentes e trazendo 20 itens por página.",
        business_impact="Orbita assume o 1º lugar geral (+31% acima de Go e +86% acima de Java), mantendo p95 em 9,1 ms — navegação fluida sem precisar de cache externo.",
        highlight_kpi="6.778 RPS (#1)",
        highlight_sub="+31% sobre Go · 8x Laravel Octane",
    )

    # =========================================================================
    # SLIDE 07 — CENÁRIO 3: DB WRITE (CHECKOUT / CRIAÇÃO DE PEDIDOS)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, 7, "Cenário 3 de 8 · Gravação Concorrente", "Criação de Pedidos, Cadastros e Checkout Simultâneo",
               "Mede a capacidade de receber formulários, validar regras e salvar novos registros no banco sob pressão (50 VUs).")

    items_3 = sorted([(k, data[k]["scenarios"]["3_db_write"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_3 = {k: f"p95 {fmt(data[k]['scenarios']['3_db_write']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s7, Inches(0.65), Inches(1.98), Inches(7.75), Inches(4.75), items_3, "RPS", sub_labels=subs_3, val_w_in=2.10)

    add_business_context_panel(
        s7, Inches(8.65), Inches(1.98), Inches(4.03), Inches(4.75),
        what_simulates="Momentos críticos de conversão: dezenas de clientes criando pedidos, enviando formulários ou registrando eventos exatamente no mesmo segundo.",
        how_it_works="50 robôs enviam pedidos em JSON; o servidor valida campos obrigatórios e valores, grava no banco de dados com segurança transacional e devolve o número do pedido.",
        business_impact="1º lugar geral (10.866 pedidos/segundo) com 0,0% de erros ou bloqueios — garante que nenhuma venda seja perdida por travamento de banco em picos.",
        highlight_kpi="10.866 RPS (#1)",
        highlight_sub="0% erros de gravação · 15,7x Laravel Octane",
    )

    # =========================================================================
    # SLIDE 08 — CENÁRIO 4: SSR HTML (ABERTURA DE PÁGINAS COMPLETAS)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, 8, "Cenário 4 de 8 · Experiência Web & SEO", "Renderização de Páginas HTML Completas no Servidor (SSR)",
               "Mede quão rápido o sistema monta uma página visual completa com 50 itens prontos para o navegador e buscadores.")

    items_4 = sorted([(k, data[k]["scenarios"]["4_ssr"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_4 = {k: f"p95 {fmt(data[k]['scenarios']['4_ssr']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s8, Inches(0.65), Inches(1.98), Inches(7.75), Inches(4.75), items_4, "RPS", sub_labels=subs_4, val_w_in=2.10)

    add_business_context_panel(
        s8, Inches(8.65), Inches(1.98), Inches(4.03), Inches(4.75),
        what_simulates="Abrir uma página web completa (como um portal, painel administrativo ou página de produto otimizada para SEO no Google) já preenchida com 50 registros.",
        how_it_works="Para cada acesso, o servidor busca 50 registros no banco, aplica o layout visual, protege contra ataques de código malicioso (XSS) e devolve o HTML pronto.",
        business_impact="Vitória esmagadora: 5.724 páginas/s — 2x mais rápido que Symfony, 3,7x que Go, 3,9x que Java e 11x que Laravel Octane, com p95 abaixo de 10 ms.",
        highlight_kpi="5.724 RPS (#1)",
        highlight_sub="3,7x Go · 2,0x Symfony · 11,3x Octane",
    )

    # =========================================================================
    # SLIDE 09 — CENÁRIO 5: CACHE HIT VS CACHE MISS
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, 9, "Cenário 5 de 8 · Inteligência de Cache", "Dashboards e Relatórios: Com Cache (5a) vs Sem Cache (5b)",
               "Simula um painel analítico que soma e calcula médias sobre 50.000 registros — com memória rápida integrada vs recálculo total.")

    # Top explanation banner for non-technical readers
    add_rect(s9, Inches(0.65), Inches(1.88), Inches(12.03), Inches(0.76), C_WHITE, C_RULE, 0.75)
    add_rect(s9, Inches(0.65), Inches(1.88), Inches(0.08), Inches(0.76), C_RED)
    add_text(
        s9, Inches(0.88), Inches(1.96), Inches(11.6), Inches(0.60),
        "O QUE SIMULA: Um dashboard executivo acessado por centenas de gestores ao mesmo tempo. Na esquerda (5a), o resultado fica guardado por 60 segundos na memória do próprio servidor (sem pagar por Redis). Na direita (5b), forçamos o recálculo de 50.000 linhas do zero em todo acesso.",
        size=9.5, bold=False, color=C_DARK,
    )

    add_text(s9, Inches(0.65), Inches(2.80), Inches(5.8), Inches(0.28), "5a — COM CACHE ATIVO (RPS · MAIOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_5a = sorted([(k, data[k]["scenarios"]["5a_cache_hit"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s9, Inches(0.65), Inches(3.12), Inches(5.75), Inches(3.65), items_5a, "RPS", label_w_in=1.50, val_w_in=1.05, bar_h_in=0.21)

    add_rect(s9, Inches(6.65), Inches(2.82), Inches(0.012), Inches(3.95), C_RULE)

    add_text(s9, Inches(6.90), Inches(2.80), Inches(5.8), Inches(0.28), "5b — SEM CACHE / RECÁLCULO TOTAL (RPS)", size=9.5, bold=True, color=C_INK)
    items_5b = sorted([(k, data[k]["scenarios"]["5b_cache_miss"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s9, Inches(6.90), Inches(3.12), Inches(5.78), Inches(3.65), items_5b, "RPS", label_w_in=1.50, val_w_in=1.05, bar_h_in=0.21)

    # =========================================================================
    # SLIDE 10 — CENÁRIO 6: CPU-BOUND (PROCESSAMENTO PESADO & SEGURANÇA)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, 10, "Cenário 6 de 8 · Processamento Pesado", "Importação de Dados Grandes & Criptografia (1 vCPU)",
               "Mede como o sistema lida com cálculos intensivos (arquivos grandes + assinaturas criptográficas) com apenas 1 núcleo.")

    items_6 = sorted([(k, data[k]["scenarios"]["6_cpu_crypto"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    subs_6 = {k: f"p95 {fmt(data[k]['scenarios']['6_cpu_crypto']['p95_ms'])} ms" for k in all_keys}
    draw_swiss_bar_chart(s10, Inches(0.65), Inches(1.98), Inches(7.75), Inches(4.75), items_6, "RPS", sub_labels=subs_6, val_w_in=2.10)

    add_business_context_panel(
        s10, Inches(8.65), Inches(1.98), Inches(4.03), Inches(4.75),
        what_simulates="Processamento de integrações pesadas: receber lotes grandes de dados (ex: notas fiscais, webhooks ou planilhas de 100 KB) e gerar assinaturas de segurança.",
        how_it_works="30 robôs enviam pacotes de ~100 KB em JSON; o servidor lê os 100 registros e executa 100 operações criptográficas SHA-256 encadeadas por requisição.",
        business_impact="Orbita conquista o 2º lugar geral (1.697 req/s, 1,7x acima de Go e 9x acima de Laravel Octane), com o melhor tempo de resposta p95 de todos (19,8 ms).",
        highlight_kpi="1.697 RPS (#2)",
        highlight_sub="Menor p95 do teste (19,8 ms) · 1,7x Go",
    )

    # =========================================================================
    # SLIDE 11 — CENÁRIO 7: SATURAÇÃO 500 VUs ("EFEITO BLACK FRIDAY")
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, 11, "Cenário 7 de 8 · Simulação de Pico Real", "Efeito Black Friday: 500 Robôs Simultâneos + Resistência",
               "O teste mais próximo da vida real: mistura 5 ações diferentes subindo até 500 VUs sem pausa, seguido de carga contínua.")

    add_rect(s11, Inches(0.65), Inches(1.88), Inches(12.03), Inches(0.76), C_WHITE, C_RULE, 0.75)
    add_rect(s11, Inches(0.65), Inches(1.88), Inches(0.08), Inches(0.76), C_RED)
    add_text(
        s11, Inches(0.88), Inches(1.96), Inches(11.6), Inches(0.60),
        "MIX REALISTA: 50% navegação de catálogo · 20% páginas HTML completas · 15% dashboard em cache · 10% perfil autenticado · 5% criação de pedidos. A carga sobe em degraus (50→150→300→500 VUs) e permanece ativa para detectar lentidão progressiva ou vazamento de memória.",
        size=9.3, bold=False, color=C_DARK,
    )

    add_text(s11, Inches(0.65), Inches(2.80), Inches(5.8), Inches(0.28), "VOLUME ATENDIDO NO PICO (RPS · MAIOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_7r = sorted([(k, data[k]["scenarios"]["7_saturation_soak"]["rps"]) for k in all_keys], key=lambda x: x[1], reverse=True)
    draw_swiss_bar_chart(s11, Inches(0.65), Inches(3.12), Inches(5.75), Inches(3.65), items_7r, "RPS", label_w_in=1.50, val_w_in=1.05, bar_h_in=0.21)

    add_rect(s11, Inches(6.65), Inches(2.82), Inches(0.012), Inches(3.95), C_RULE)

    add_text(s11, Inches(6.90), Inches(2.80), Inches(5.8), Inches(0.28), "TEMPO DE RESPOSTA p95 NO PICO (ms · MENOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_7l = sorted([(k, data[k]["scenarios"]["7_saturation_soak"]["p95_ms"]) for k in all_keys], key=lambda x: x[1])
    draw_swiss_bar_chart(s11, Inches(6.90), Inches(3.12), Inches(5.78), Inches(3.65), items_7l, "ms", label_w_in=1.50, val_w_in=1.05, bar_h_in=0.21)

    # =========================================================================
    # SLIDE 12 — CENÁRIO 8: FOOTPRINT OPERACIONAL (MEMÓRIA & BOOT)
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, 12, "Cenário 8 de 8 · Custo & Agilidade Operacional", "Consumo de Memória no Pico & Velocidade de Inicialização",
               "Quanto menos memória o sistema consome e mais rápido ele sobe, menor a conta da nuvem e mais seguros são os deploys.")

    add_rect(s12, Inches(0.65), Inches(1.88), Inches(12.03), Inches(0.76), C_WHITE, C_RULE, 0.75)
    add_rect(s12, Inches(0.65), Inches(1.88), Inches(0.08), Inches(0.76), C_RED)
    add_text(
        s12, Inches(0.88), Inches(1.96), Inches(11.6), Inches(0.60),
        "POR QUE IMPORTA PARA O NEGÓCIO: Em um servidor de 2 GB (2.048 MiB), o Orbita usa apenas 3,3% da memória mesmo no pico extremo (67 MiB), deixando 96% livres para crescimento e banco de dados. Além disso, reinicia em 0,1 segundo (42x mais rápido que Java).",
        size=9.4, bold=False, color=C_DARK,
    )

    add_text(s12, Inches(0.65), Inches(2.80), Inches(5.8), Inches(0.28), "PICO DE MEMÓRIA SOB 500 VUs (MiB · MENOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_ram = sorted([(k, data[k]["footprint"]["peak_mem_mib"]) for k in all_keys], key=lambda x: x[1])
    draw_swiss_bar_chart(s12, Inches(0.65), Inches(3.12), Inches(5.75), Inches(3.65), items_ram, "MiB", label_w_in=1.50, val_w_in=1.05, bar_h_in=0.21)

    add_rect(s12, Inches(6.65), Inches(2.82), Inches(0.012), Inches(3.95), C_RULE)

    add_text(s12, Inches(6.90), Inches(2.80), Inches(5.8), Inches(0.28), "COLD START ATÉ RESPONDER (ms · MENOR É MELHOR)", size=9.5, bold=True, color=C_INK)
    items_boot = sorted([(k, data[k]["footprint"]["cold_start_ms"]) for k in all_keys], key=lambda x: x[1])
    draw_swiss_bar_chart(s12, Inches(6.90), Inches(3.12), Inches(5.78), Inches(3.65), items_boot, "ms", label_w_in=1.50, val_w_in=1.05, bar_h_in=0.21)

    # =========================================================================
    # SLIDE 13 — IMPACTO NO NEGÓCIO & EFICIÊNCIA POR DÓLAR (ROI)
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header(s13, 13, "Visão de Produto & Finanças", "Eficiência por Dólar: quantos servidores seriam necessários?",
               "Comparando a capacidade entregue no Cenário 7 (tráfego realista em pico) para atingir o mesmo volume de 1 servidor Orbita.")

    orb_sat = data["orbita"]["scenarios"]["7_saturation_soak"]["rps"]
    equiv_items = []
    for k in all_keys:
        rps = data[k]["scenarios"]["7_saturation_soak"]["rps"]
        servers_needed = orb_sat / rps
        equiv_items.append((k, servers_needed))
    equiv_items.sort(key=lambda x: x[1])

    add_text(s13, Inches(0.65), Inches(1.94), Inches(7.7), Inches(0.28),
             "SERVIDORES DE US$ 12 NECESSÁRIOS PARA IGUALAR 1 SERVIDOR ORBITA (MENOR É MELHOR)", size=9.2, bold=True, color=C_INK)
    subs_eq = {k: f"US$ {fmt(v * 12, 0)}/mês" for k, v in equiv_items}
    draw_swiss_bar_chart(s13, Inches(0.65), Inches(2.28), Inches(7.75), Inches(4.45), equiv_items, "srv", sub_labels=subs_eq, val_w_in=2.15)

    # Right business ROI card
    rx = Inches(8.65)
    add_rect(s13, rx, Inches(1.96), Inches(4.03), Inches(4.77), C_INK)
    add_rect(s13, rx, Inches(1.96), Inches(4.03), Inches(0.08), C_RED)
    add_text(s13, rx + Inches(0.24), Inches(2.20), Inches(3.55), Inches(0.28), "GANHOS ESTRATÉGICOS", size=9.5, bold=True, color=C_RED)

    roi_points = [
        ("Menor custo de nuvem",
         "Para entregar a mesma capacidade de pico de 1 servidor Orbita (US$ 12), seriam necessários ~2 servidores Go/Java, ~6 Django/Rails, ~8,5 Laravel Octane ou ~31 Laravel FPM."),
        ("Arquitetura mais simples",
         "Banco de dados, cache em memória e motor de páginas já vêm integrados no Orbita — menos serviços para manter, monitorar e pagar (sem Redis ou proxy extra)."),
        ("Experiência do cliente superior",
         "Tempo de resposta abaixo de 80 ms mesmo sob 500 robôs simultâneos protege taxa de conversão e SEO durante campanhas e lançamentos."),
    ]
    ry = Inches(2.60)
    for rt, rd in roi_points:
        add_text(s13, rx + Inches(0.24), ry, Inches(3.55), Inches(0.24), rt, size=10.5, bold=True, color=C_WHITE)
        add_text(s13, rx + Inches(0.24), ry + Inches(0.26), Inches(3.55), Inches(1.02), rd, size=9.2, bold=False, color=RGBColor(0xCC, 0xCC, 0xC6))
        ry += Inches(1.36)

    # =========================================================================
    # SLIDE 14 — MATRIZ EXECUTIVA & VEREDITO
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    add_header(s14, 14, "Decisão Estratégica", "Matriz Consolidada & Mensagens-Chave",
               "Visão única de todos os 8 cenários em servidor de US$ 12/mês (0,0% de erros em todas as stacks).")

    t14_shape = s14.shapes.add_table(9, 9, Inches(0.65), Inches(1.90), Inches(12.03), Inches(3.22))
    t14 = t14_shape.table
    w14 = [Inches(1.65), Inches(1.22), Inches(1.18), Inches(1.22), Inches(1.18), Inches(1.22), Inches(1.62), Inches(1.34), Inches(1.40)]
    for ci, cw in enumerate(w14):
        t14.columns[ci].width = cw

    h14 = ["TECNOLOGIA", "ACESSO BASE", "BUSCA 50k", "CHECKOUT", "PÁGINA SSR", "CACHE", "PICO 500 VUs (p95)", "BOOT", "RAM PICO"]
    for ci, htxt in enumerate(h14):
        cell = t14.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INK
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(7.8)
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
            cell = t14.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = C_RED_TINT if is_ob else (C_WHITE if ri % 2 == 1 else C_BG)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(8.6)
            r.font.bold = is_ob
            r.font.color.rgb = C_RED if is_ob else C_INK

    verdicts = [
        ("01 · VELOCIDADE DE LÍDER",
         "Orbita venceu ou empatou com Go e Spring Boot na maioria dos testes e liderou com folga em páginas web (SSR) e tráfego real em pico (7.373 req/s)."),
        ("02 · FOLGA PARA CRESCER",
         "Com apenas 67 MiB de RAM no pico e 78 ms de resposta sob 500 robôs, o produto absorve picos de marketing sem precisar correr para escalar servidores."),
        ("03 · PRONTO PARA ESCALA ENXUTA",
         "Entrega produtividade de framework fullstack moderno com custo operacional mínimo — ideal para times enxutos que precisam de velocidade e previsibilidade."),
    ]
    for i, (vt, vd) in enumerate(verdicts):
        vx = Inches(0.65 + i * 4.10)
        vy = Inches(5.36)
        add_rect(s14, vx, vy, Inches(3.83), Inches(0.05), C_RED if i == 0 else C_INK)
        add_text(s14, vx, vy + Inches(0.12), Inches(3.83), Inches(0.28), vt, size=9.2, bold=True, color=C_RED if i == 0 else C_INK)
        add_text(s14, vx, vy + Inches(0.42), Inches(3.83), Inches(1.05), vd, size=9.2, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 15 — CAPACIDADE REAL DE USUÁRIOS HUMANOS (1 DROPLET DE $12)
    # =========================================================================
    s15 = prs.slides.add_slide(blank)
    add_header(
        s15, 15, "Capacidade Prática · Lei de Little",
        "Quantos usuários humanos 1 servidor de US$ 12 aguenta?",
        "Teste de ponto de ruptura (taxa fixa de 1.000 a 9.000 RPS): teto sustentável em 7.000 RPS com p95 de 18,7 ms e 0% de erro."
    )

    # Left column: Measured SLA curve table (1k -> 9k RPS)
    add_text(s15, Inches(0.65), Inches(1.92), Inches(5.7), Inches(0.28),
             "CURVA REAL DE SLA MEDIDA NO ORBITA (1 vCPU · 2 GB RAM)", size=9.2, bold=True, color=C_INK)

    sla_rows = [
        ("1.000 RPS", "999,5", "1,6 ms", "0%", "Folga total"),
        ("2.000 RPS", "2.000,0", "2,4 ms", "0%", "Folga total"),
        ("4.000 RPS", "3.999,7", "2,1 ms", "0%", "Folga total"),
        ("6.000 RPS", "5.999,7", "4,5 ms", "0%", "SLA Ouro (<5 ms)"),
        ("7.000 RPS", "6.999,6", "18,7 ms", "0%", "Teto SLA (<20 ms)"),
        ("8.000 RPS", "7.148,3", "251,0 ms", "0%", "Saturado (1 vCPU)"),
        ("9.000 RPS", "7.348,5", "244,4 ms", "0%", "Saturado (fila)"),
    ]
    tsla_shape = s15.shapes.add_table(8, 5, Inches(0.65), Inches(2.26), Inches(5.75), Inches(3.35))
    tsla = tsla_shape.table
    for ci, cw in enumerate([Inches(1.12), Inches(1.02), Inches(0.96), Inches(0.68), Inches(1.97)]):
        tsla.columns[ci].width = cw

    for ci, htxt in enumerate(["ALVO", "ENTREGUE", "p95", "ERRO", "STATUS"]):
        cell = tsla.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INK
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci in (0, 4) else PP_ALIGN.RIGHT
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(8)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for ri, row_vals in enumerate(sla_rows, start=1):
        is_knee = (ri == 5)
        is_sat = (ri >= 6)
        for ci, val in enumerate(row_vals):
            cell = tsla.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = C_RED_TINT if is_knee else (C_WHITE if ri % 2 == 1 else C_BG)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci in (0, 4) else PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(8.8)
            r.font.bold = is_knee
            r.font.color.rgb = C_RED if is_knee else (C_MUTED if is_sat else C_INK)

    # Bottom-left caveat note (transparent engineering note for stakeholders)
    add_rect(s15, Inches(0.65), Inches(5.76), Inches(5.75), Inches(1.00), C_WHITE, C_RULE, 0.75)
    add_rect(s15, Inches(0.65), Inches(5.76), Inches(0.08), Inches(1.00), C_INK)
    add_text(
        s15, Inches(0.86), Inches(5.84), Inches(5.40), Inches(0.86),
        "PREMISSA TRANSPARENTE: Valores consideram 1 chamada ao servidor por clique (com imagens/CSS/JS em CDN). Se cada tela fizer 3 chamadas paralelas de API, divida por 3 (ainda assim ~25k–35k humanos simultâneos em SaaS numa máquina de US$ 12).",
        size=8.6, bold=False, color=C_DARK,
    )

    # Right column: 3 Human Capacity Profile Cards + 1M Scaling Strip
    rx = Inches(6.70)
    rw = Inches(5.98)
    add_text(s15, rx, Inches(1.92), rw, Inches(0.28),
             "USUÁRIOS HUMANOS SIMULTÂNEOS POR PERFIL (HUMANOS = RPS × INTERVALO)", size=9.2, bold=True, color=C_INK)

    profiles = [
        ("E-COMMERCE / APP FRENÉTICO", "1 clique a cada 5 segundos (checkout, live, leilão)",
         "25.000", "35.000", False),
        ("SAAS / CATÁLOGO / APP TÍPICO", "1 clique a cada 15 segundos (navegação padrão)",
         "75.000", "105.000", True),
        ("PORTAL / BLOG / LEITURA", "1 clique a cada 30 segundos (consumo de conteúdo)",
         "150.000", "210.000", False),
    ]
    for i, (ptitle, psub, safe_n, max_n, highlight) in enumerate(profiles):
        py = Inches(2.26 + i * 1.15)
        add_rect(s15, rx, py, rw, Inches(1.02), C_WHITE, C_RED if highlight else C_RULE, 1.2 if highlight else 0.75)
        add_rect(s15, rx, py, Inches(0.10), Inches(1.02), C_RED if highlight else C_INK)
        add_text(s15, rx + Inches(0.22), py + Inches(0.14), Inches(3.2), Inches(0.24), ptitle, size=9.5, bold=True, color=C_RED if highlight else C_INK)
        add_text(s15, rx + Inches(0.22), py + Inches(0.42), Inches(3.2), Inches(0.48), psub, size=8.5, bold=False, color=C_MUTED)

        # Safe (5k RPS)
        add_text(s15, rx + Inches(3.45), py + Inches(0.12), Inches(1.18), Inches(0.20), "SEGURO (5k RPS)", size=7.2, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT)
        add_text(s15, rx + Inches(3.45), py + Inches(0.36), Inches(1.18), Inches(0.42), safe_n, size=18, bold=True, color=C_INK, align=PP_ALIGN.RIGHT)

        # Max SLA (7k RPS)
        add_text(s15, rx + Inches(4.70), py + Inches(0.12), Inches(1.14), Inches(0.20), "TETO <20ms", size=7.2, bold=True, color=C_RED, align=PP_ALIGN.RIGHT)
        add_text(s15, rx + Inches(4.70), py + Inches(0.36), Inches(1.14), Inches(0.42), max_n, size=18, bold=True, color=C_RED, align=PP_ALIGN.RIGHT)

    # Bottom-right: Scaling to 1,000,000 concurrent humans
    add_rect(s15, rx, Inches(5.76), rw, Inches(1.00), C_INK)
    add_rect(s15, rx, Inches(5.76), Inches(0.10), Inches(1.00), C_RED)
    add_text(s15, rx + Inches(0.24), Inches(5.86), rw - Inches(0.40), Inches(0.24),
             "E PARA 1.000.000 DE HUMANOS SIMULTÂNEOS?", size=9.2, bold=True, color=C_RED)
    add_text(
        s15, rx + Inches(0.24), Inches(6.12), rw - Inches(0.40), Inches(0.58),
        "Em um SaaS típico (~66.000 RPS), bastam ~10 a 14 servidores Orbita de US$ 12 (ou 2 servidores de 8 vCPUs) atrás de um Load Balancer — escalando de forma linear e previsível.",
        size=9.0, bold=False, color=C_WHITE,
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    print(f"[OK] Generated Executive Swiss Design PPTX: {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    summary = json.loads(SUMMARY_PATH.read_text())
    build_executive_deck(summary)
