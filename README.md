# UDP Receiver

A direct C++20 UDP receiver with no application-level buffer, paired with a Python sender and `pytest` suite.

## Measured Baseline (macOS, Apple M1)

Single-run observations from v0:

| Run | Sender Rate / Setting | Receiver Hot Path | Result |
|---|---|---|---|
| Python load (`1,000,000` packets) | ~154,000 pkt/s (`6.51 s` wall; `0.70 s` user, `4.81 s` sys) | Bare receive loop, no per-packet print | `0` of `1,000,000` lost |
| Modest test (`1,000` packets) | `--rate 1000` | Bare receive loop | `0` of `1,000` lost |
| Hot-path print (`1,000,000` packets) | `--rate 0` (~154,000 pkt/s) | Per-packet print in the receive loop | `30,890` of `1,000,000` lost (`3.1%`) |

## Commands to Pull the Numbers

**Measure sender rate and user vs. system CPU time**
   ```bash
   time python3 harness/sender.py --port 9000 --count 1000000 --rate 0
   ```

## Build and Test

1.  Build the receiver and sanitizer binary:

```bash
clang++ -std=c++20 -Wall -Wextra -g src/receiver.cpp -o receiver
clang++ -std=c++20 -Wall -Wextra -g -fno-omit-frame-pointer -fsanitize=address,undefined src/receiver.cpp -o receiver_san
```
2. Run the receiver


> default port
```bash
./receiver
```
> custom port (1-65535)
```bash
./receiver --port 9001
```
3. Run the test suite from the root:

```bash
python3 -m pytest -v
RECEIVER_BIN=./receiver_san python3 -m pytest -v
```
4. Stop the receiver
- Use CTRL + C

## Future work (v1)

- C++ sender (src/sender.cpp):
--delay-us / --rcvbuf flags to measure the true drop onset across send rates.
