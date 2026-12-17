#!/usr/bin/env python3
"""
Generates a 12-slide Swiss Design (International Typographic Style) 16:9
technical presentation covering the DX inspirations behind Orbita (ob),
using Signal Emerald Green as the accent color.

Run with:
  uv run --with python-pptx python3 k6/generate_ppt_dx_green.py
"""
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "results" / "orbita-dx-inspiracoes-swiss.pptx"

# Swiss International Typographic Style — Green Accent Edition
C_BG = RGBColor(0xF7, 0xF7, 0xF5)         # Crisp warm Swiss paper
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INK = RGBColor(0x11, 0x11, 0x11)        # Jet black
C_DARK = RGBColor(0x2B, 0x2B, 0x2B)       # Charcoal
C_CODE_BG = RGBColor(0x16, 0x18, 0x17)    # Deep dark code surface
C_CODE_FG = RGBColor(0xE6, 0xED, 0xE9)    # Crisp code text
C_MUTED = RGBColor(0x66, 0x6B, 0x68)      # Swiss neutral gray
C_RULE = RGBColor(0xD6, 0xDC, 0xD8)       # Structural hairline
C_GREEN = RGBColor(0x04, 0x8A, 0x55)      # Swiss Signal Emerald Green
C_GREEN_BRIGHT = RGBColor(0x10, 0xB9, 0x81)
C_GREEN_TINT = RGBColor(0xE6, 0xF5, 0xEE) # Soft mint surface

FONT = "Helvetica Neue"
MONO = "Menlo"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
TOTAL_SLIDES = 12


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


def add_text(slide, x, y, w, h, text, size=12, bold=False, color=C_INK, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, font_name=FONT):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = str(text)
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_header(slide, slide_num: int, kicker: str, title: str, subtitle: str = ""):
    set_bg(slide, C_BG)
    add_rect(slide, Inches(0.65), Inches(0.45), Inches(0.55), Inches(0.06), C_GREEN)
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
        "ORBITA (ob)  ·  ARQUITETURA DE DEVELOPER EXPERIENCE (DX)  ·  ENGENHARIA & INSPIRAÇÕES",
        size=8, bold=False, color=C_MUTED,
    )
    add_text(
        slide, Inches(9.6), Inches(7.06), Inches(3.08), Inches(0.25),
        "RUST + TOKIO + LUAU VM",
        size=8, bold=True, color=C_GREEN, align=PP_ALIGN.RIGHT,
    )


def add_code_block(slide, x, y, w, h, label: str, code: str):
    add_rect(slide, x, y, w, h, C_CODE_BG)
    add_rect(slide, x, y, w, Inches(0.05), C_GREEN)
    add_text(slide, x + Inches(0.20), y + Inches(0.14), w - Inches(0.40), Inches(0.22),
             label.upper(), size=8, bold=True, color=C_GREEN_BRIGHT, font_name=FONT)
    add_text(slide, x + Inches(0.20), y + Inches(0.42), w - Inches(0.40), h - Inches(0.54),
             code, size=9.2, bold=False, color=C_CODE_FG, font_name=MONO)


def add_feature_card(slide, x, y, w, h, tag: str, title: str, body: str, accent: bool = False):
    add_rect(slide, x, y, w, h, C_WHITE, C_GREEN if accent else C_RULE, 1.0 if accent else 0.75)
    add_rect(slide, x, y, Inches(0.09), h, C_GREEN if accent else C_INK)
    add_text(slide, x + Inches(0.22), y + Inches(0.16), w - Inches(0.38), Inches(0.22),
             tag.upper(), size=8.2, bold=True, color=C_GREEN if accent else C_MUTED)
    add_text(slide, x + Inches(0.22), y + Inches(0.40), w - Inches(0.38), Inches(0.32),
             title, size=12, bold=True, color=C_INK)
    add_text(slide, x + Inches(0.22), y + Inches(0.76), w - Inches(0.38), h - Inches(0.88),
             body, size=9.5, bold=False, color=C_DARK)


def build_deck():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 01 — COVER (Swiss Poster, Jet Black + Signal Green)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_INK)
    add_rect(s1, Inches(0.65), Inches(0.65), Inches(0.28), Inches(6.20), C_GREEN)
    add_rect(s1, Inches(1.25), Inches(0.65), Inches(11.43), Inches(0.015), C_DARK)
    add_rect(s1, Inches(1.25), Inches(5.35), Inches(11.43), Inches(0.015), C_DARK)

    add_text(s1, Inches(1.25), Inches(0.85), Inches(8.8), Inches(0.32),
             "APRESENTAÇÃO TÉCNICA · DESIGN DE DEVELOPER EXPERIENCE (DX)", size=10.5, bold=True, color=C_GREEN_BRIGHT)
    add_text(s1, Inches(10.5), Inches(0.85), Inches(2.18), Inches(0.32),
             f"01 / {TOTAL_SLIDES:02d}", size=10.5, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT)

    add_text(s1, Inches(1.25), Inches(1.62), Inches(11.2), Inches(1.15),
             "ORBITA (ob) — DX", size=58, bold=True, color=C_WHITE)
    add_text(s1, Inches(1.25), Inches(2.78), Inches(11.2), Inches(0.90),
             "O melhor de 10 ecossistemas em 1 binário", size=34, bold=False, color=RGBColor(0xD4, 0xDC, 0xD8))
    add_text(s1, Inches(1.25), Inches(3.84), Inches(10.8), Inches(0.90),
             "Bun · Deno · Go · Django · Kotlin Exposed · Laravel · Angular 17+ · Vue · Rails · Symfony · Solid · Gleam\n"
             "Como combinamos ergonomia moderna de produção com performance nativa em Rust + Luau VM.",
             size=13.5, bold=False, color=C_MUTED)

    meta = [
        ("FILOSOFIA", "Zero boilerplate, zero cola externa\nBaterias inclusas em Rust"),
        ("CAMADAS", "CLI · Segurança · DB · Router\nTemplates · Cache · Islands JS"),
        ("RESULTADO", "Produtividade de meta-framework\ncom 19k RPS em 1 vCPU"),
    ]
    for i, (k, v) in enumerate(meta):
        mx = Inches(1.25 + i * 3.85)
        add_text(s1, mx, Inches(5.60), Inches(3.6), Inches(0.25), k, size=9, bold=True, color=C_GREEN_BRIGHT)
        add_text(s1, mx, Inches(5.90), Inches(3.6), Inches(0.75), v, size=11, bold=False, color=C_WHITE)

    # =========================================================================
    # SLIDE 02 — MAPA DE DNA (10 INSPIRAÇÕES)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, 2, "Mapa de Inspirações", "A arquitetura de DX do Orbita: quem inspirou o quê",
               "Em vez de reinventar conceitos, adotamos os padrões mais maduros e ergonômicos de cada ecossistema.")

    dna = [
        ("BUN", "Toolkit All-in-One", "1 CLI: run, test, repl, eval, watch + Live Reload e build --compile."),
        ("DENO", "Segurança & Pacotes", "Permissões --allow-* por padrão, imports GitHub + ob.lock SHA-256."),
        ("GO", "Binário Único & Embed", "Executável self-contained + //go:embed nativo via [embed] e ob:embed."),
        ("DJANGO", "Apps Modulares & CRUD", "Apps isolados (src/apps/*) + shortcuts CRUD em 1 linha."),
        ("KOTLIN EXPOSED", "Schema & SQL DSL", "Tabelas declarativas tipadas + Fluent SQL DSL parametrizado."),
        ("LARAVEL", "Fluent ctx & Cache", "ctx:validate('required|email'), ctx:flash(), cache.remember()."),
        ("ANGULAR 17+ / VUE", "Templates .html", "Separação .tyl/.html/.css, @if, @for/@empty, :attr, @click e <slot />."),
        ("RAILS", "Generators & Convenção", "ob g app / route / component / migration + convenção sobre configuração."),
        ("SYMFONY", "AssetMapper & Cache", "{{ asset('app.css') }} com hash automático, ETag e 304 Not Modified."),
        ("VUE PINIA / SOLID / GLEAM", "Reactive Islands JS", "reactive(), signal(), computed() e transpilação --target js."),
    ]
    for i, (src, feat, desc) in enumerate(dna):
        col = i % 5
        row = i // 5
        cx = Inches(0.65 + col * 2.45)
        cy = Inches(1.96 + row * 2.42)
        add_rect(s2, cx, cy, Inches(2.27), Inches(2.20), C_WHITE, C_RULE, 0.75)
        add_rect(s2, cx, cy, Inches(2.27), Inches(0.06), C_GREEN if (i % 2 == 0) else C_INK)
        add_text(s2, cx + Inches(0.14), cy + Inches(0.16), Inches(1.99), Inches(0.24), src, size=8.5, bold=True, color=C_GREEN)
        add_text(s2, cx + Inches(0.14), cy + Inches(0.44), Inches(1.99), Inches(0.36), feat, size=11, bold=True, color=C_INK)
        add_text(s2, cx + Inches(0.14), cy + Inches(0.86), Inches(1.99), Inches(1.22), desc, size=8.8, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 03 — BUN & DENO (CLI, DX & PERMISSÕES)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, 3, "Inspiração: Bun + Deno", "Ferramenta única no terminal & segurança zero-trust",
               "Sem configurar LUA_PATH, LuaRocks, compilador C ou test runner externo — tudo integrado no binário `ob`.")

    add_feature_card(
        s3, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Bun", "All-in-One DX & Live Reload Nativo",
        "• `ob run --watch` monitora .tyl, .html, .css e config.toml com restart limpo.\n"
        "• Injeta `/__orbita/client.js` automaticamente para dar Live Reload no navegador.\n"
        "• `ob test`, `ob repl` e `ob eval` embutidos — boot em milissegundos.",
        accent=True,
    )
    add_feature_card(
        s3, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Inspiração: Deno", "Permissões Granulares & Pacotes Descentralizados",
        "• Zero acesso a disco, rede, env ou subprocesso sem flag explícita (`--allow-net=127.0.0.1:3000`).\n"
        "• Dependências direto do GitHub (`owner/repo@v1.0`) sem registry central.\n"
        "• Cache global content-addressable via hardlinks + verificação SHA-256 em `ob.lock`.",
        accent=False,
    )

    add_code_block(
        s3, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "CLI All-in-One & Permissões estilo Deno",
        "# 1. Rodar em dev com watch + browser live reload\n"
        "$ ob run --watch \\\n"
        "    --allow-net=127.0.0.1:3000 \\\n"
        "    --allow-read=. --allow-write=storage \\\n"
        "    src/main.tyl\n\n"
        "# 2. Test runner, REPL e eval inline\n"
        "$ ob test\n"
        "$ ob eval 'local x: number = 21; print(x * 2)'\n\n"
        "# 3. Pacotes descentralizados (ob.toml)\n"
        "[dependencies]\n"
        "slugify = \"k-wrk/lua-slug@v1.2.0\"\n"
        "$ ob install   # streaming tarball + ob.lock SHA-256",
    )

    # =========================================================================
    # SLIDE 04 — GO (BINÁRIO ÚNICO & //go:embed)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, 4, "Inspiração: Go", "Deploy em binário único + Embedded Assets (`ob:embed`)",
               "Inspirado em `go build` + `//go:embed`: sua app inteira (runtime + Lua + HTML + CSS) vira 1 único executável.")

    add_feature_card(
        s4, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Go Build", "Executável Self-Contained (`ORBITA_BUNDLE_V1`)",
        "• `ob build src/main.tyl --compile` empacota código `.tyl`, `.ob/packages` e assets em `.tar.gz` anexado ao próprio binário `ob`.\n"
        "• Roda direto da memória na máquina de destino — sem instalar Lua, Node ou PHP.\n"
        "• Permissões podem ser gravadas no binário em tempo de compilação.",
        accent=True,
    )
    add_feature_card(
        s4, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Inspiração: 12-Factor + //go:embed", "Separação Build (`ob.toml`) vs Runtime (`config.toml`)",
        "• `ob.toml` controla o build e `[embed] include = [\"public/**\"]`.\n"
        "• `config.toml` + variáveis de ambiente (`HOST`, `PORT`, `ORBITA_DB`) permitem mover o mesmo binário de dev → staging → prod sem recompilar.\n"
        "• `require(\"ob:embed\").read(...)` lê assets direto da memória.",
        accent=False,
    )

    add_code_block(
        s4, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "ob.toml + config.toml + Single-File Build",
        "# ob.toml (Build manifest)\n"
        "[package]\n"
        "name = \"billing-api\"\n"
        "entry = \"src/main.tyl\"\n\n"
        "[embed]\n"
        "include = [\"public/**\", \"src/**/*.html\"]\n\n"
        "# config.toml (Runtime / Deploy)\n"
        "[server]\n"
        "host = \"0.0.0.0\"\n"
        "port = 8080\n\n"
        "[database]\n"
        "path = \"/data/prod.db\"\n\n"
        "# Compilar em 1 executável pronto para produção\n"
        "$ ob build --compile --allow-net --allow-read=/data -o dist/billing\n"
        "$ ./dist/billing   # zero dependências externas",
    )

    # =========================================================================
    # SLIDE 05 — DJANGO & RAILS (MODULARIDADE & SCAFFOLDING)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, 5, "Inspiração: Django + Ruby on Rails", "Arquitetura por Apps Modulares & Geradores CLI",
               "Organização limpa que escala com o time (Django) + produtividade imediata via geradores e ActiveRecord (Rails).")

    add_feature_card(
        s5, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Django Apps", "Domínios Isolados e Montáveis (`app:mount`)",
        "• Cada domínio vive em `src/apps/<nome>/` com suas próprias rotas, modelos e componentes.\n"
        "• Roteamento file-based com layouts aninhados (`_layout.html`, `_404.html`, `[id].tyl`).\n"
        "• Montagem limpa no entrypoint: `app:mount(\"/auth\", \"src/apps/auth/routes\")`.",
        accent=True,
    )
    add_feature_card(
        s5, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Inspiração: Rails CLI & ActiveRecord", "Scaffolding Instantâneo & CRUD em 1 Linha",
        "• `ob init --web` cria toda a estrutura canônica em 1 segundo.\n"
        "• `ob g app`, `ob g route`, `ob g component` e `ob g migration` eliminam boilerplate.\n"
        "• Atalhos diretos no model: `Tasks:create(...)`, `Tasks:find(id)`, `Tasks:toggle(id, \"done\")`, `Tasks:destroy(id)`.",
        accent=False,
    )

    add_code_block(
        s5, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "Scaffolding Rails-style + Estrutura Django-style",
        "$ ob init --web\n"
        "$ ob g app billing\n"
        "$ ob g route billing/invoices/[id]\n"
        "$ ob g component billing/status_badge\n"
        "$ ob g migration create_invoices\n\n"
        "src/\n"
        "├── main.tyl\n"
        "└── apps/\n"
        "    └── billing/\n"
        "        ├── model.tyl\n"
        "        ├── components/status_badge/\n"
        "        │   ├── status_badge.tyl / .html / .css\n"
        "        └── routes/\n"
        "            ├── _layout.tyl / _layout.html\n"
        "            └── invoices/[id].tyl / [id].html",
    )

    # =========================================================================
    # SLIDE 06 — KOTLIN EXPOSED (OB:DB SCHEMA & FLUENT SQL DSL)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, 6, "Inspiração: Kotlin Exposed", "Schema Declarativo, Fluent SQL DSL & Migrations (`ob:db`)",
               "Sem ORM mágico pesado: SQLite embutido em Rust com DSL fluente 100% parametrizada contra SQL Injection.")

    add_feature_card(
        s6, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Kotlin Exposed", "Definição Declarativa + Query Builder Fluente",
        "• Schema legível e tipado diretamente no código (`db.integer():primary_key():auto_increment()`).\n"
        "• Queries encadeáveis com `join`, `where`, `where_or_like`, `order_by`, `limit`.\n"
        "• Zero risco de SQL Injection: todos os valores viram bind parameters no `rusqlite`.",
        accent=True,
    )
    add_feature_card(
        s6, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Transações & Migrations SQL", "Controle Completo do Banco",
        "• `conn:transaction(function() ... end)` faz COMMIT automático ou ROLLBACK em caso de erro.\n"
        "• Migrations sequenciais em `migrations/001_*.sql` controladas via `ob db status` e `ob db migrate`.\n"
        "• Otimizado no runtime com `prepare_cached` + pool de leitores SQLite WAL.",
        accent=False,
    )

    add_code_block(
        s6, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "src/apps/tasks/model.tyl (ob:db)",
        "local db = require(\"ob:db\")\n"
        "local conn = db.default()\n\n"
        "local Tasks = conn:table(\"tasks\", {\n"
        "  id       = db.integer():primary_key():auto_increment(),\n"
        "  title    = db.text():not_null(),\n"
        "  done     = db.boolean():not_null():default(false),\n"
        "  user_id  = db.integer():references(\"users\", \"id\"),\n"
        "})\n\n"
        "-- Fluent SQL DSL + JOIN + paginação\n"
        "local rows = Tasks:select({ \"tasks.id\", \"users.name as author\" })\n"
        "  :join(\"users\", \"tasks.user_id\", \"users.id\")\n"
        "  :where({ done = 0 })\n"
        "  :order_by(\"id\", \"desc\")\n"
        "  :limit(20):all()",
    )

    # =========================================================================
    # SLIDE 07 — LARAVEL (FLUENT CTX, VALIDATION & CACHE.REMEMBER)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, 7, "Inspiração: Laravel", "Contexto Fluente (`ctx`), Validação & `cache.remember`",
               "A ergonomia que tornou o Laravel referência mundial em produtividade — implementada em Rust com metatable zero-alloc.")

    add_feature_card(
        s7, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Laravel Validation & Helpers", "Request/Response sem Boilerplate",
        "• `local data, errs = ctx:validate({ email = \"required|email\", title = \"required|min:3\" })`.\n"
        "• Helpers fluentes: `ctx:json(data, 201)`, `ctx:html(...)`, `ctx:redirect(\"/\", 303)`, `ctx:flash(\"success\", \"Salvo!\")`.\n"
        "• Middlewares nativos de segurança: `router.csrf()`, `router.rate_limit()`, `router.security_headers()`, `router.cors()`.",
        accent=True,
    )
    add_feature_card(
        s7, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Inspiração: Laravel Cache::remember", "Cache de Aplicação Expressivo (`ob:cache`)",
        "• `cache.remember(\"product:\" .. id, 300, function() return Products:find(id) end)`.\n"
        "• Invalidação por chave ou namespace (`cache.delete_prefix(\"tasks:user:\")`).\n"
        "• Thread-safe em memória (RwLock + LRU `max_entries`) — entrega 13.339 RPS sem Redis.",
        accent=False,
    )

    add_code_block(
        s7, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "Rota + Validação + Cache estilo Laravel",
        "local cache = require(\"ob:cache\")\n\n"
        "return {\n"
        "  load = function(ctx)\n"
        "    local stats = cache.remember(\"stats\", 60, function()\n"
        "      return Orders:summary()\n"
        "    end)\n"
        "    return { stats = stats }\n"
        "  end,\n\n"
        "  action = function(ctx)\n"
        "    local data, errs = ctx:validate({\n"
        "      title    = \"required|min:3|max:120\",\n"
        "      priority = \"in:low,medium,high\",\n"
        "    })\n"
        "    if errs then return { errors = errs } end\n"
        "    Tasks:create(data)\n"
        "    ctx:flash(\"success\", \"Task criada!\")\n"
        "    return ctx:redirect(\"/\", 303)\n"
        "  end\n"
        "}",
    )

    # =========================================================================
    # SLIDE 08 — ANGULAR 17+ & VUE (TEMPLATES .HTML PAREADOS)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, 8, "Inspiração: Angular 17+ & Vue", "Templates `.html` Pareados (`.tyl` + `.html` + `.css`)",
               "HTML limpo sem strings concatenadas nem tags wrapper artificiais — compilado para bytecode Luau em memória.")

    add_feature_card(
        s8, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Angular 17+ Control Flow", "Separação de Arquivos + `@if` / `@for ... @empty`",
        "• Pareamento automático pelo nome base: `index.tyl` (lógica) + `index.html` (template) + `index.css` (estilo).\n"
        "• Blocos `@if (...) { } @else { }` e `@for (item in list) { } @empty { }` com expressões Luau nativas.\n"
        "• `{{ expr }}` escapa HTML contra XSS por padrão (com fast-path zero-alloc em Rust).",
        accent=True,
    )
    add_feature_card(
        s8, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Inspiração: Vue Directives & Slots", "Bindings `:attr`, Eventos `@click` & `<slot />`",
        "• `:attr=\"expr\"` omite o atributo se `false`/`nil` e renderiza booleanos (`checked`, `disabled`).\n"
        "• Diretivas `@click` / `@submit.prevent` compilam para `data-ob-on-*`.\n"
        "• Layouts com `<slot />` e componentes reutilizáveis `<TaskCard :task=\"t\" />`.",
        accent=False,
    )

    add_code_block(
        s8, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "src/apps/tasks/routes/index.html",
        "<!-- _layout.html envolve automaticamente via <slot /> -->\n"
        "<h1>{{ heading }}</h1>\n\n"
        "@if (flash and flash.success) {\n"
        "  <div class=\"toast\">{{ flash.success }}</div>\n"
        "}\n\n"
        "<ul class=\"task-list\">\n"
        "  @for (task in tasks) {\n"
        "    <li :class=\"task.done and 'done' or 'open'\">\n"
        "      <TaskCard :task=\"task\" />\n"
        "    </li>\n"
        "  } @empty {\n"
        "    <li>Nenhuma tarefa pendente.</li>\n"
        "  }\n"
        "</ul>\n\n"
        "<button @click=\"toggleModal\">Nova Tarefa</button>",
    )

    # =========================================================================
    # SLIDE 09 — SYMFONY ASSETMAPPER & 3-LAYER CACHING
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, 9, "Inspiração: Symfony AssetMapper", "Arquitetura de Caching em 3 Camadas (Zero Dependências)",
               "Cache de templates, cache HTTP de assets com hash de conteúdo e cache KV de aplicação — tudo em Rust puro.")

    layers = [
        ("CAMADA 1", "Template Bytecode Cache",
         "Cada `.html` é compilado para bytecode Luau 1 única vez na memória (em `--watch` verifica `mtime` automaticamente).\n\nResultado: 5.724 RPS em SSR HTML (3,7x Go · 2,0x Symfony Twig)."),
        ("CAMADA 2 · SYMFONY ASSETMAPPER", "HTTP Asset Caching & `{{ asset() }}`",
         "`{{ asset('styles.css') }}` resolve automaticamente para `/public/styles.css?v=9f3a1c2d`.\n\nGera `ETag` SHA-256, responde `304 Not Modified` e envia `Cache-Control: immutable` em produção."),
        ("CAMADA 3 · LARAVEL STYLE", "Application KV Cache (`ob:cache`)",
         "Store em memória compartilhada entre requisições com `RwLock`, `Arc<Value>`, TTL, LRU (`max_entries`) e invalidação por prefixo.\n\nResultado: 13.339 RPS sem precisar subir Redis."),
    ]
    for i, (tag, title, body) in enumerate(layers):
        lx = Inches(0.65 + i * 4.10)
        ly = Inches(1.98)
        add_rect(s9, lx, ly, Inches(3.83), Inches(3.40), C_WHITE, C_GREEN if i == 1 else C_RULE, 1.0 if i == 1 else 0.75)
        add_rect(s9, lx, ly, Inches(3.83), Inches(0.08), C_GREEN if i != 2 else C_INK)
        add_text(s9, lx + Inches(0.20), ly + Inches(0.22), Inches(3.43), Inches(0.24), tag, size=8.5, bold=True, color=C_GREEN)
        add_text(s9, lx + Inches(0.20), ly + Inches(0.50), Inches(3.43), Inches(0.36), title, size=12, bold=True, color=C_INK)
        add_text(s9, lx + Inches(0.20), ly + Inches(0.96), Inches(3.43), Inches(2.26), body, size=9.6, bold=False, color=C_DARK)

    # Bottom code strip
    add_code_block(
        s9, Inches(0.65), Inches(5.58), Inches(12.03), Inches(1.18),
        "Cache-Busting automático estilo Symfony AssetMapper no _layout.html",
        "<link rel=\"stylesheet\" href=\"{{ asset('styles.css') }}\" />   -->   <link rel=\"stylesheet\" href=\"/public/styles.css?v=9f3a1c2d\" />\n"
        "<script src=\"{{ asset('app.js') }}\"></script>               -->   Cache-Control: public, max-age=31536000, immutable + ETag / 304",
    )

    # =========================================================================
    # SLIDE 10 — VUE/PINIA, SOLID & GLEAM (REACTIVE ISLANDS & --TARGET JS)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, 10, "Inspiração: Vue/Pinia · Solid · Gleam", "Reactive Islands & Compilação para JS (`--target js`)",
               "Interatividade granular no cliente escrevendo a mesma linguagem (TypeLua / LuaX) sem bundler pesado (Webpack/Vite).")

    add_feature_card(
        s10, Inches(0.65), Inches(1.96), Inches(5.85), Inches(2.22),
        "Inspiração: Vue 3 / Pinia & Solid Signals", "Reatividade Direta (Sem `useState` Boilerplate)",
        "• `reactive(obj)` usa Proxy JS: basta mutar `store.prio = \"high\"` para atualizar todos os Islands conectados.\n"
        "• `signal(initial)` e `computed(fn)` (Solid/Angular) com atualizações agrupadas via microtask.\n"
        "• Runtime global leve (`globalThis.__ob_rt`) hidrata múltiplos Islands em 1 chamada.",
        accent=True,
    )
    add_feature_card(
        s10, Inches(0.65), Inches(4.42), Inches(5.85), Inches(2.30),
        "Inspiração: Gleam (JS Target)", "Mesma Linguagem no Servidor e no Browser",
        "• `ob build --target js` transpila `.tyl` e `.luax` direto para ES Modules modernos.\n"
        "• `local Store = require(\"./kanban_store\")` vira `import Store from \"./kanban_store.js\"`.\n"
        "• Sem precisar manter 2 ecossistemas separados (ex: backend + pipeline Node/npm complexo).",
        accent=False,
    )

    add_code_block(
        s10, Inches(6.78), Inches(1.96), Inches(5.90), Inches(4.76),
        "Shared Reactive Store + Island (.tyl -> --target js)",
        "-- kanban_store.tyl (Pinia-style shared store)\n"
        "local state = reactive({\n"
        "  filter = \"all\",\n"
        "  count  = 0,\n"
        "})\n"
        "return state\n\n"
        "-- filter_island.tyl (compila para ES Module)\n"
        "local Store = require(\"./kanban_store\")\n"
        "local doubled = computed(function()\n"
        "  return Store.count * 2\n"
        "end)\n\n"
        "export default function FilterBar()\n"
        "  return <button @click=\"Store.count += 1\">\n"
        "    Itens: {Store.count} (2x: {doubled()})\n"
        "  </button>\n"
        "end",
    )

    # =========================================================================
    # SLIDE 11 — DX SEM SACRIFICAR PERFORMANCE (A PROVA REAL)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, 11, "Engenharia na Prática", "Ergonomia de alto nível sem pagar taxa de performance",
               "Diferente de frameworks tradicionais onde DX custa 10x em CPU/RAM, no Orbita as abstrações rodam em Rust + Luau JIT.")

    proof_kpis = [
        ("19.271 RPS", "BASELINE (PING + AUTH)", "Empata com Go 1.24 (19.287)\n18x Laravel Octane · 4,3x Spring Boot"),
        ("5.724 RPS", "SSR HTML (.html COMPILADO)", "2,0x Symfony Twig · 3,7x Go\n3,9x Spring Boot · 11,3x Laravel Octane"),
        ("7.373 RPS", "SATURAÇÃO 500 VUs (p95 78ms)", "1,8x Go · 1,7x Spring Boot\nTeto SLA: 7.000 RPS com p95 de 18,7 ms"),
        ("67,4 MiB", "PICO DE RAM (106ms BOOT)", "4,1x menor que Spring Boot\n2,6x menor que Laravel Octane"),
    ]
    for i, (big, label, desc) in enumerate(proof_kpis):
        col = i % 2
        row = i // 2
        kx = Inches(0.65 + col * 6.15)
        ky = Inches(2.00 + row * 2.38)
        add_rect(s11, kx, ky, Inches(5.88), Inches(2.14), C_WHITE, C_RULE, 0.75)
        add_rect(s11, kx, ky, Inches(0.10), Inches(2.14), C_GREEN if i < 3 else C_INK)
        add_text(s11, kx + Inches(0.28), ky + Inches(0.18), Inches(5.4), Inches(0.24), label, size=9, bold=True, color=C_MUTED)
        add_text(s11, kx + Inches(0.28), ky + Inches(0.46), Inches(5.4), Inches(0.74), big, size=38, bold=True, color=C_GREEN if i < 3 else C_INK)
        add_text(s11, kx + Inches(0.28), ky + Inches(1.26), Inches(5.4), Inches(0.74), desc, size=10, bold=False, color=C_DARK)

    # =========================================================================
    # SLIDE 12 — SÍNTESE ARQUITETURAL & PRINCÍPIOS DO TIME
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, 12, "Síntese para a Equipe Técnica", "Resumo das Inspirações & Princípios de Evolução",
               "Referência rápida de como cada decisão de DX se traduz em código simples e infraestrutura enxuta.")

    rows_12 = [
        ("CLI & Dev Loop", "Bun", "ob run --watch, ob test, ob repl, ob eval + Live Reload", "Zero tooling externo"),
        ("Segurança & Deps", "Deno", "--allow-* granular, GitHub imports + ob.lock SHA-256", "Zero-trust + reprodutível"),
        ("Build & Deploy", "Go", "ob build --compile + [embed] + config.toml 12-Factor", "1 binário, zero deps"),
        ("Apps & Scaffolding", "Django + Rails", "src/apps/*, ob g app/route/component/migration", "Onboarding rápido"),
        ("Banco de Dados", "Kotlin Exposed", "ob:db schema declarativo + Fluent SQL DSL + WAL pool", "SQL seguro e rápido"),
        ("Web & Cache", "Laravel + Symfony", "ctx:validate, ctx:flash, ob:cache, {{ asset() }} ETag", "Sem Redis / sem boilerplate"),
        ("UI & Interatividade", "Angular/Vue/Solid/Gleam", ".tyl/.html/.css, @if/@for, :attr, reactive(), --target js", "SSR 5,7k RPS + Islands"),
    ]
    t12_shape = s12.shapes.add_table(8, 4, Inches(0.65), Inches(1.92), Inches(12.03), Inches(3.25))
    t12 = t12_shape.table
    for ci, cw in enumerate([Inches(2.15), Inches(2.25), Inches(4.78), Inches(2.85)]):
        t12.columns[ci].width = cw

    for ci, htxt in enumerate(["CAMADA", "INSPIRAÇÃO", "COMO APLICAMOS NO ORBITA", "GANHO DE DX"]):
        cell = t12.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INK
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(8.2)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for ri, rvals in enumerate(rows_12, start=1):
        for ci, val in enumerate(rvals):
            cell = t12.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = C_WHITE if ri % 2 == 1 else C_BG
            p = cell.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(8.8)
            r.font.bold = (ci == 1)
            r.font.color.rgb = C_GREEN if ci == 1 else C_INK

    principles = [
        ("01 · ZERO BOILERPLATE",
         "Se uma tarefa comum (auth, validação, cache, migration, live reload, asset hashing) exige 50 linhas ou 3 pacotes em outras stacks, no Orbita vira primitiva nativa."),
        ("02 · BATERIAS INCLUSAS EM RUST",
         "O desenvolvedor escreve código expressivo e legível em TypeLua/HTML, enquanto HTTP, SQLite, JSON, Crypto e Cache executam em velocidade nativa de Rust."),
        ("03 · PERFORMANCE BY DEFAULT",
         "Não é preciso fazer malabarismo de tuning para escalar: o caminho mais ergonômico (ob:router, .html templates, ob:cache, ob:sqlite) já é o caminho mais rápido."),
    ]
    for i, (pt, pd) in enumerate(principles):
        px = Inches(0.65 + i * 4.10)
        py = Inches(5.38)
        add_rect(s12, px, py, Inches(3.83), Inches(0.05), C_GREEN if i == 0 else C_INK)
        add_text(s12, px, py + Inches(0.12), Inches(3.83), Inches(0.28), pt, size=9.2, bold=True, color=C_GREEN if i == 0 else C_INK)
        add_text(s12, px, py + Inches(0.42), Inches(3.83), Inches(1.05), pd, size=9.1, bold=False, color=C_DARK)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    print(f"[OK] Generated DX Inspirations Swiss PPTX (Green): {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_deck()
