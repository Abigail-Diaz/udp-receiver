import json
import signal
import subprocess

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