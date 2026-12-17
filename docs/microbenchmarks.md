---
hide:
  - navigation
---

# Microbenchmarks

`rust/` holds Criterion benchmarks of the pieces the runtime is built from, without starting `ob`: building a 50-item page
in the Luau VM, encoding JSON from Lua, and preparing a cached SQLite statement.

```bash
cd rust && cargo bench
```

Criterion keeps its own history in `rust/target/criterion/`, which is not committed; copy the figures you want to keep
into the notes of the release. They measure one piece in a loop, so they say nothing about requests per second: the
[results by release](versions/index.md) do.
