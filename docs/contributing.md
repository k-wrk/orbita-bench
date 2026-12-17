---
hide:
  - navigation
---

# Contribute

A benchmark between frameworks is only as fair as the weakest implementation in it. The ones here were written by the
people who write Orbita, and a person who maintains one of the other frameworks will see things we do not.

## If you maintain or know one of the stacks

Open an issue or a pull request on [k-wrk/orbita-bench](https://github.com/k-wrk/orbita-bench) when something is not the
way your framework is meant to be run in production:

- a server, worker or pool setting that is far from what you would use with **1 vCPU and 2 GB**;
- a faster, still standard, way to read the rows, render the template or serialize the JSON;
- a version that is out of date.

Keep the rules: the same SQL work, no query cache in the TechEmpower-style scenarios, the same answers. The smoke test
(`python3 k6/smoke.py <stack>`) tells you whether an implementation still answers what the rules ask. We re-measure the
stack and publish the new numbers with the change that caused them.

## Add a scenario

A scenario is a script in `k6/` and an entry in `k6/run_all.py`; every stack needs the endpoint before it counts. Say in
the pull request what it exercises that the others do not.

## Add a release

Measure it on the machine that measured the previous one, with the same settings (`BENCH_LABEL=vX.Y.Z`), commit
`results/vX.Y.Z/`, and the site is rebuilt from it by `scripts/build_docs.py`. If the machine changed, say so in the
description: the page shows it, and a change against the previous release is only drawn when both were measured on the
same host.
