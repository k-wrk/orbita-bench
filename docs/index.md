---
title: Orbita benchmarks
hide:
  - navigation
  - toc
---

<div class="orb-hero-split">
  <div class="orb-hero-left">
    <div class="orb-badge">Reproducible • Per release</div>
    <h1>Load tests of <span class="orb-hero-accent">Orbita</span>, with every number explained.</h1>
    <p class="orb-subtitle">
      The same endpoints on eight stacks, under the same limits, on PostgreSQL and SQLite. Each result is kept
      <strong>per Orbita release</strong>, next to the machine, the versions, the number of runs and the spread, so a
      number can be compared, repeated or doubted.
    </p>
    <div class="orb-actions">
      <a class="orb-btn orb-btn-primary" href="versions/">Results by release →</a>
      <a class="orb-btn orb-btn-secondary" href="comparison/">Compare with other stacks</a>
      <a class="orb-btn orb-btn-secondary" href="method/">How it is measured</a>
    </div>
    <div class="orb-hero-meta">
      <span>Warm-up, 3 runs, median</span>
      <span>Answers checked before measuring</span>
      <span>Raw k6 exports kept</span>
    </div>
  </div>

  <div class="orb-hero-code">
    <div class="orb-hero-code-bar">
      <span>Measure a release</span>
      <span>bash</span>
    </div>
    <pre><code>docker build -f orbita-app/Dockerfile \
  --build-arg ORBITA_TAG=v0.9.19 \
  -t bench-orbita:latest .

BENCH_LABEL=v0.9.19 python3 -u k6/run_all.py
python3 scripts/build_docs.py</code></pre>
  </div>
</div>

<div class="orb-grid">
  <a class="orb-card" href="versions/">
    <span class="orb-card-tag">Releases</span>
    <h3>Orbita by release</h3>
    <p>Throughput, latency, memory and cold start of each release, with the machine it was measured on.</p>
  </a>

  <a class="orb-card" href="comparison/">
    <span class="orb-card-tag">Comparison</span>
    <h3>Against seven other stacks</h3>
    <p>Go, Spring Boot, Symfony, Django, Rails and Laravel (FPM and Octane), run together in one session.</p>
  </a>

  <a class="orb-card" href="method/">
    <span class="orb-card-tag">Method</span>
    <h3>What is measured, and what is not</h3>
    <p>The scenarios, the rules they follow, and what this setup cannot tell you.</p>
  </a>

  <a class="orb-card" href="microbenchmarks/">
    <span class="orb-card-tag">Rust</span>
    <h3>Microbenchmarks</h3>
    <p>The Luau VM, JSON encoding and SQLite statements, one piece at a time.</p>
  </a>

  <a class="orb-card" href="contributing/">
    <span class="orb-card-tag">Contribute</span>
    <h3>Fix a stack, add a scenario</h3>
    <p>Maintain one of the implementations? Tell us what is not idiomatic and we measure again.</p>
  </a>
</div>
