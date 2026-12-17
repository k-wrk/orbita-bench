---
hide:
  - navigation
---

# Trend by release

<div class="bench-chart"><h4>Requests per second by release</h4><div class="legend"><span><i class="s0"></i>Baseline</span><span><i class="s1"></i>DB read</span><span><i class="s2"></i>DB write</span><span><i class="s3"></i>SSR</span><span><i class="s4"></i>Cache hit</span></div><svg viewBox="0 0 760 260" role="img"><line class="grid" x1="56" y1="222.0" x2="740" y2="222.0"/><text class="val" x="48" y="226.0" text-anchor="end">0</text><line class="grid" x1="56" y1="170.0" x2="740" y2="170.0"/><text class="val" x="48" y="174.0" text-anchor="end">2,406</text><line class="grid" x1="56" y1="118.0" x2="740" y2="118.0"/><text class="val" x="48" y="122.0" text-anchor="end">4,812</text><line class="grid" x1="56" y1="66.0" x2="740" y2="66.0"/><text class="val" x="48" y="70.0" text-anchor="end">7,218</text><line class="grid" x1="56" y1="14.0" x2="740" y2="14.0"/><text class="val" x="48" y="18.0" text-anchor="end">9,625</text><text class="lbl" x="398.0" y="248" text-anchor="middle">v0.9.19</text><circle class="s0" cx="398.0" cy="32.9" r="4"/><circle class="s1" cx="398.0" cy="132.9" r="4"/><circle class="s2" cx="398.0" cy="107.8" r="4"/><circle class="s3" cx="398.0" cy="156.3" r="4"/><circle class="s4" cx="398.0" cy="63.8" r="4"/></svg></div>

<p class="bench-note">Only releases measured on the same machine are comparable: see each release page.</p>

Orbita alone, one row per release, newest first. The percentage is the change from the row below when both were measured on the same machine.

| Release | Baseline | DB read | DB write | SSR | Cache hit | Saturation (500 users) | Cold start | Peak RAM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [v0.9.19](v0.9.19.md) | 8,750 | 4,125 | 5,283 | 3,041 | 7,320 | 4,193 | 53 ms | 64.6 MiB |

Requests per second unless a unit is shown.
