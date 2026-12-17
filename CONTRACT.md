# Contract

**Status: Current**

This document defines the interface between the receiver (C++) and the test harness (Python). Both sides are written against it. If the code and this document disagree, one of them has a bug.

## 1. Design goal

The receiver reads UDP datagrams directly from the socket into a fixed stack buffer and counts received packets without blocking on downstream processing.

**Non-goals:**
- Zero packet loss. UDP is lossy by design. The goal is that loss is detected and counted, not prevented.
- A complete MAVLink implementation.
- Flight qualification or certification.
- Throughput records.

## 2. Invocation

Two ways to start the receiver:

> Defaults to port 9000
```text
./receiver
```
> Custom port (must be an integer between 1–65535)
```text
./receiver --port <port_number>
```

| Flag | Required | Description |
|---|---|---|
| `--port` | no | UDP port to bind, 1–65535. Default: 9000 |

## 3. Streams

- **stdout:** On clean shutdown, exactly one line containing the stats JSON in §4, written once at exit. Nothing else.
- **stderr:** Status logs, warnings, and usage/error messages.

## 4. Output: stats

Written to `stdout` on clean shutdown as a single JSON object on one line.

| Field | Type | Meaning |
|---|---|---|
| `received` | integer | Datagrams returned by `recvfrom` |

Example:

```json
{"received": 10000}
```

Packets that never reached the receiver (lost on the link or dropped by the kernel) cannot be counted by it. The harness computes them as `sent - received`, using the sender's own count.

## 5. Shutdown

On `SIGINT` or `SIGTERM`, the receiver stops reading from the socket (`SO_RCVTIMEO` unblocks `recvfrom` within 200 ms), prints the stats line to `stdout`, and exits with code `0`.

## 6. Exit codes

| Code | Meaning |
|---|---|
| `0` | Clean shutdown after `SIGINT` or `SIGTERM`. Stats printed to `stdout`. |
| `1` | Runtime failure (for example `sigaction`, `socket`, `setsockopt`, or `bind` failure). No stats guaranteed on `stdout`. |
| `2` | Invalid command-line arguments: wrong argument count, an unrecognized flag, or `--port` given without a valid integer in `1–65535`. |

## 7. Change log

| Date | Change |
|---|---|
| 2026-12-08 | Initial draft: `received` only |
| 2026-12-10 | `--port` now defaults to `9000` |
| 2026-12-17 | Scoped contract strictly to implemented v0 behavior and exit codes |
