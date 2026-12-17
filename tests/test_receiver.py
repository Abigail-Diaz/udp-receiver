import json
import signal
import subprocess
import threading
import time
import pytest

from harness.runner import RECEIVER_BIN, free_port, send, start_receiver, stop

@pytest.fixture
def receiver():
    """Start a receiver on a free port, and always stop it afterwards."""
    port = free_port()
    proc = start_receiver(port)
    yield port, proc
    if proc.poll() is None:
        proc.kill()
        proc.wait()

def test_happy_path(receiver):
    port, proc = receiver
    sent = send(port, count=1000, rate=1000)
    code, out, err = stop(proc, signal.SIGTERM)

    assert sent == 1000
    assert code == 0
    assert json.loads(out) == {"received": 1000}

BAD_ARGS = [
    ["--port", "abc"],
    ["--port", "0"],
    ["--port", "65536"],
    ["--port"],
    ["--prot", "9000"],
    ["--port=9000"],
    ["--port", "9101", "extra"],
    ["--port", "9101", "--port", "9102"],
]

@pytest.mark.parametrize("args", BAD_ARGS)
def test_bad_arguments_exit_2(args):
    result = subprocess.run(
        [RECEIVER_BIN, *args], capture_output=True, text=True, timeout=5
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr != ""

def test_idle_sigint(receiver):
    _, proc = receiver
    code, out, _ = stop(proc, signal.SIGINT)
    assert code == 0
    assert json.loads(out) == {"received": 0}


def test_under_load_sigint(receiver):
    port, proc = receiver
    sent_box = {}
    err_box = {}

    def run_sender():
        try:
            sent_box["sent"] = send(port, count=500_000, rate=0, settle=0.0)
        except Exception as exc:
            err_box["err"] = exc

    sender_thread = threading.Thread(target=run_sender)
    sender_thread.start()

    # Let the sender get moving before interrupting the receiver
    time.sleep(0.05)
    code, out, _ = stop(proc, signal.SIGINT)

    sender_thread.join(timeout=10)
    assert not sender_thread.is_alive()
    assert "err" not in err_box, f"sender failed: {err_box.get('err')}"

    payload = json.loads(out)
    assert code == 0
    assert set(payload.keys()) == {"received"}
    assert isinstance(payload["received"], int)
    assert 0 <= payload["received"] <= sent_box["sent"]