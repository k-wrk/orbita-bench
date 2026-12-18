---
hide:
  - navigation
---

# WebSockets

Orbita v0.9.20 against the stacks that have a plain WebSocket endpoint, on one machine, each in a container with 1 vCPU, 2 GB and one worker. Read [how it is measured](method.md#websockets) first.

The same three endpoints on every stack: `/ws/echo` answers each message with the same message, `/ws/sub` joins the subscribers, and `POST /ws/publish` sends its body to every subscriber. The client is `wsbench/`, written in Go with the standard library, on the host.

## Idle connections

Connections opened and kept for 25 seconds without a message. Memory is the container's, taken while they are open, minus what it used before.

### 1,000 connections

| Stack | Opened | Still open after 25 s | Memory with them |
| :--- | ---: | ---: | ---: |
| orbita | 1000 | 1000 | 19.2 MiB |
| go | 1000 | 1000 | 23.7 MiB |
| bun | 1000 | 1000 | 12.7 MiB |
| node | 1000 | 1000 | 41.1 MiB |
| springboot | 1000 | 1000 | 225.4 MiB |

### 5,000 connections

| Stack | Opened | Still open after 25 s | Memory with them | Per connection, from 1,000 to 5,000 |
| :--- | ---: | ---: | ---: | ---: |
| orbita | 5000 | 5000 | 72.5 MiB | 13.6 KiB |
| go | 5000 | 5000 | 109.5 MiB | 22.0 KiB |
| bun | 5000 | 5000 | 24.9 MiB | 3.1 KiB |
| node | 5000 | 5000 | 63.6 MiB | 5.8 KiB |
| springboot | 5000 | 5000 | 615.1 MiB | 99.8 KiB |

The memory per connection is what the container gained between 1,000 and 5,000 open connections, divided by 4,000: a measurement against the idle container alone moves with the runtime's own warm-up (Bun's first reading was lower with the connections open than before).

## Echo

64 connections, each sends a 64-byte message and waits for it to come back, for 15 seconds.

| Stack | Messages per second | p50 | p95 | p99 |
| :--- | ---: | ---: | ---: | ---: |
| orbita | 41,771 ±4.2% | 1.53 ms | 1.91 ms | 2.34 ms |
| go | 40,264 ±3.1% | 0.56 ms | 1.16 ms | 3.99 ms |
| bun | 39,781 ±1.7% | 1.26 ms | 2.42 ms | 3.15 ms |
| springboot | 30,882 ±9.6% | 1.16 ms | 2.26 ms | 37.67 ms |
| node | 30,765 ±1.7% | 1.97 ms | 3.23 ms | 4.11 ms |

<div class="bench-chart"><h4>Echo: messages per second</h4><svg viewBox="0 0 760 136" role="img"><text class="lbl" x="250" y="17" text-anchor="end">orbita</text><rect class="s0" x="260" y="6" width="430.0" height="14" rx="3"/><text class="val" x="696.0" y="17">41.8k</text><text class="lbl" x="250" y="43" text-anchor="end">go</text><rect class="s1" x="260" y="32" width="414.5" height="14" rx="3"/><text class="val" x="680.5" y="43">40.3k</text><text class="lbl" x="250" y="69" text-anchor="end">bun</text><rect class="s2" x="260" y="58" width="409.5" height="14" rx="3"/><text class="val" x="675.5" y="69">39.8k</text><text class="lbl" x="250" y="95" text-anchor="end">springboot</text><rect class="s3" x="260" y="84" width="317.9" height="14" rx="3"/><text class="val" x="583.9" y="95">30.9k</text><text class="lbl" x="250" y="121" text-anchor="end">node</text><rect class="s4" x="260" y="110" width="316.7" height="14" rx="3"/><text class="val" x="582.7" y="121">30.8k</text><line class="grid" x1="260" y1="0" x2="260" y2="136"/></svg></div>

## Fan-out

Subscribers connect, then 100 messages are published over HTTP, 50 ms apart. The time is from the publish to the arrival at each subscriber, counted on the client's clock.

### 100 subscribers

| Stack | Delivered | p50 | p99 | Slowest |
| :--- | ---: | ---: | ---: | ---: |
| orbita | 100.0% | 5.7 ms | 73.4 ms | 194.8 ms |
| go | 100.0% | 4.6 ms | 13.5 ms | 20.7 ms |
| bun | 100.0% | 4.4 ms | 11.7 ms | 22.0 ms |
| node | 100.0% | 6.3 ms | 15.7 ms | 25.2 ms |
| springboot | 100.0% | 5.6 ms | 15.6 ms | 33.1 ms |

### 1,000 subscribers

| Stack | Delivered | p50 | p99 | Slowest |
| :--- | ---: | ---: | ---: | ---: |
| orbita | 100.0% | 10.9 ms | 25.1 ms | 167.3 ms |
| go | 100.0% | 14.9 ms | 34.2 ms | 57.9 ms |
| bun | 100.0% | 9.8 ms | 33.3 ms | 50.5 ms |
| node | 100.0% | 14.8 ms | 30.7 ms | 47.1 ms |
| springboot | 100.0% | 14.0 ms | 31.6 ms | 42.2 ms |

## Connection rate

5,000 connections opened and closed, 16 at a time.

| Stack | Per second | Failed |
| :--- | ---: | ---: |
| orbita | 7,060 | 0 |
| node | 6,309 | 0 |
| go | 6,239 | 0 |
| bun | 4,926 | 0 |
| springboot | 3,203 | 0 |

## Not measured

- **laravel-fpm**: PHP-FPM keeps no connection between requests; a WebSocket needs a separate server (Reverb, Swoole).
- **laravel-octane**: Octane's own server has no WebSocket endpoint; it needs Reverb or Swoole, a different server.
- **symfony**: Symfony has no WebSocket server of its own; it needs Mercure or Ratchet beside it.
- **rails**: Action Cable speaks its own protocol on top of WebSockets, not the plain endpoint every stack answers here.
- **django**: Django answers WebSockets through Channels on an ASGI server, a different server and a message broker.

A stack that needs another server for WebSockets would measure that server, not the framework, so it is left out instead of being given a number that cannot be compared.

## Several workers

Each Orbita worker is a process with its own channels. With four workers in a four vCPU container, 100 subscribers and 50 published messages, 24% to 33% of the messages arrived in two runs, with no error: the ones sent to subscribers of the worker that handled the publish. Orbita runs the fan-out above with one worker for that reason; the other stacks run one process too, so the comparison is the same.

