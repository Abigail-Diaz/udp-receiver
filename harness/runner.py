import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

# Set receiver build path from the CLI 
RECEIVER_BIN = os.environ.get("RECEIVER_BIN", "./receiver")
SENDER = "harness/sender.py"

def free_port() -> int:
    """Return a UDP port number that nothing is using right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("0.0.0.0", 0))
        return sock.getsockname()[1]
    
def _drain(stream, lines, on_line=None):
    """Read a stream line by line until it closes, saving each line."""
    for line in stream:
        lines.append(line)
        if on_line is not None:
            on_line(line)
    stream.close()

def start_receiver(port: int, timeout:float = 5.0) -> subprocess.Popen:
    """Start the receiver and return once it has printed the Listening line."""
    proc = subprocess.Popen(
        [RECEIVER_BIN, "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    proc.out_lines = []
    proc.err_lines = []
    ready = threading.Event()

    def on_stderr_line(line):
        if "Listening on port" in line:
            ready.set()

    proc.threads = [
        threading.Thread(target=_drain, args=(proc.stdout, proc.out_lines), daemon=True),
        threading.Thread(target=_drain, args=(proc.stderr, proc.err_lines, on_stderr_line), daemon=True),
    ]
    for t in proc.threads:
        t.start()

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if ready.wait(timeout=0.05):
            return proc
        if proc.poll() is not None:
            break

    if proc.poll() is None:
        proc.kill()
    proc.wait()
    for t in proc.threads:
        t.join(timeout=2)
    raise RuntimeError(
        f"receiver did not start on port {port} (exit code {proc.returncode}). "
        f"stderr: {''.join(proc.err_lines)!r}"
    )


def send(port: int, count: int, rate: float, settle: float = 0.3) -> int:
    """Run the sender and return its sent count."""
    timeout = count / rate + 10 if rate > 0 else 60
    result = subprocess.run(
        [sys.executable, SENDER, "--port", str(port), "--count", str(count), "--rate", str(rate)],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    time.sleep(settle)
    return json.loads(result.stdout)["sent"]


def stop(proc: subprocess.Popen, sig: int = signal.SIGTERM, timeout: float = 5.0):
    """Signal the receiver, wait for it, and return (exit_code, stdout, stderr)."""
    proc.send_signal(sig)
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        raise
    for t in proc.threads:
        t.join(timeout=2)
    return code, "".join(proc.out_lines), "".join(proc.err_lines)


