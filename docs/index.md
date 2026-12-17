---
hide:
  - navigation
---

# Orbita benchmarks

Load tests of [Orbita](https://github.com/k-wrk/Orbita) (`ob`), repeatable by anyone, with **the numbers kept for every
release**. A result without the machine and the versions it was measured on cannot be compared, so each release folder
carries a `meta.json` next to its numbers and the pages show it.

- [Releases](versions/index.md) and the [trend](trend.md): Orbita alone, release after release, on the same machine.
- [How it is measured](method.md): the scenarios, the limits and how to run them.
- [Comparison with other stacks](comparison.md): Orbita against seven other stacks (an earlier measurement).
- [Microbenchmarks](microbenchmarks.md): the Luau VM and SQLite pieces, in Rust.

These pages are generated from `results/` by `scripts/build_docs.py`: to add a release, measure it
(`BENCH_LABEL=vX.Y.Z`, see the method page), commit `results/vX.Y.Z/`, and the site rebuilds.
