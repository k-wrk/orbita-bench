# Comparison with other stacks

Orbita against seven other stacks under the same limits (1 vCPU, 2 GB RAM, the same SQLite database). **This is an earlier measurement**: it was taken before results were kept per release, so the Orbita version and the machine were not recorded. Read it for the order of magnitude, not as a result of the current release (see [by release](versions/index.md)).

| Stack | Baseline | DB read | DB write | SSR | Cache hit | Saturation | Cold start | Peak RAM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| orbita | 19,271 | 6,778 | 10,866 | 5,724 | 13,339 | 7,373 | 106 ms | 67.4 MiB |
| laravel-fpm | 286 | 247 | 220 | 194 | 247 | 239 | 1,473 ms | 132.9 MiB |
| laravel-octane | 1,048 | 842 | 691 | 508 | 1,021 | 866 | 1,037 ms | 178.0 MiB |
| rails | 1,534 | 1,088 | 978 | 915 | 1,549 | 1,173 | 1,249 ms | 256.6 MiB |
| django | 2,804 | 1,805 | 2,160 | 608 | 2,310 | 1,217 | 511 ms | 109.2 MiB |
| symfony | 4,406 | 3,211 | 4,230 | 2,823 | 4,372 | 2,897 | 680 ms | 75.0 MiB |
| springboot | 4,495 | 3,649 | 3,658 | 1,468 | 8,620 | 4,344 | 4,470 ms | 277.2 MiB |
| go | 19,287 | 5,174 | 10,755 | 1,546 | 15,155 | 4,087 | 109 ms | 53.9 MiB |

Requests per second unless a unit is shown.
