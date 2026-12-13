# Contract

**Status:** v0 draft. Fields and behavior marked *planned* are not implemented yet.

This document defines the interface between the receiver (C++) and the test harness (Python). Both sides are written against it. If the code and this document disagree, one of them has a bug.

## 1. Design goal

Every datagram that reaches the receiver is either parsed or counted with a reason, and the receive path never waits on downstream work.

**Non-goals:**
- Zero packet loss. UDP is lossy by design. The goal is that loss is detected and counted, not prevented.
- A complete MAVLink implementation.
- Flight qualification or certification.
- Throughput records.

## 2. Terminology

| Term | Meaning |
|---|---|
| Producer | The receiver thread. It writes packets into the ring and advances `tail`. |
| Consumer | The worker thread. It reads packets from the ring and advances `head`. |
| Slot | One fixed-size entry in the ring, reused after the consumer advances `head`. |
| Bucket | A counter for one place a packet can end up. |

## 3. Packet lifecycle

```
datagram arrives at the socket
 ├─ ring full?  yes → counted in ring_full_drops
 └─ no → worker takes it from the ring
          ├─ parse fails → counted in rejects[reason]
          └─ parse succeeds → counted in parsed
```

## 4. Invocation

Two ways to start the receiver:

> Defaults to port 9000
```
./receiver
```
> Custom port (must be an integer between 1–65535)
```
./receiver --port <port_number>
```

| Flag | Required | Description |
|---|---|---|
| `--port` | no | UDP port to bind, 1–65535. Default:9000 |

## 5. Streams

- **stdout:** exactly one line, the stats JSON in §6, written once at shutdown. Nothing else.
- **stderr:** logs, warnings, and usage messages.

## 6. Output: stats

Written to stdout on clean shutdown as a single JSON object on one line.

| Field | Type | Status | Meaning |
|---|---|---|---|
| `received` | integer | v0 | Datagrams returned by `recvfrom` |
| `ring_full_drops` | integer | planned | Received datagrams dropped because the ring was full |
| `parsed` | integer | planned | Datagrams parsed successfully |
| `rejects` | object | planned | Count per reject reason, for example `bad_crc` or `short_frame` |

Example, v0:

```json
{"received": 10000}
```

### Invariants

When all fields are implemented, these hold for every run:

```
received = ring_full_drops + parsed + sum(rejects)
```

Packets that never reached the receiver (lost on the link or dropped by the kernel) cannot be counted by it. The harness computes them as `sent - received`, using the sender's own count.

## 7. Shutdown

On `SIGINT` or `SIGTERM` the receiver stops reading from the socket, prints the stats line, and exits with code 0.

*Planned:* the worker drains the ring before the stats are printed, so the counters are final.

## 8. Exit codes

| Code | Meaning |
|---|---|
| 0 | Clean shutdown after `SIGINT` or `SIGTERM`. Stats were printed. |
| 1 | Runtime failure, for example the port could not be bound. No stats guaranteed. |
| 2 | Invalid command-line arguments: an unrecognized flag, or --port given without a valid value (no value, non-numeric, or outside 1-65535). |

## 9. Change log

| Date | Change |
|---|---|
| 2026-12-08 | Initial draft: `received` only |
| 2026-12-10 | --port now defaults to 9000. |