"""Shared helpers. All data is synthetic; every test gets its own temporary data directory."""

import contextlib
import json
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from flobrain_mcp.config import Settings

ROOT = Path(__file__).resolve().parent.parent

RW_TOKEN = "test-rw-token"
OTHER_TOKEN = "test-other-token"
RO_TOKEN = "test-ro-token"
TOKENS = f"{RW_TOKEN}=test-user,{OTHER_TOKEN}=second-user,{RO_TOKEN}=test-user:read"


def make_settings(data_dir: Path, **variables: str) -> Settings:
    """Settings from an explicit mapping, so the machine's environment cannot leak into a test."""
    env = {"FLOBRAIN_MCP_DATA_DIR": str(data_dir)}
    env |= {f"FLOBRAIN_MCP_{name}": value for name, value in variables.items()}
    return Settings.from_env(env)


def clean_env(**variables: str) -> dict[str, str]:
    """The process environment without any FLOBRAIN_MCP_* or proxy settings, plus `variables`."""
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith("FLOBRAIN_MCP_") and not name.upper().endswith("_PROXY")
    }
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env |= {f"FLOBRAIN_MCP_{name}": value for name, value in variables.items()}
    return env


def payload(result) -> dict:
    """The structured content of a successful tool call, checked against its text block."""
    assert not result.is_error, result.content[0].text
    assert len(result.content) == 1 and result.content[0].type == "text"
    assert json.loads(result.content[0].text) == result.structured_content
    return result.structured_content


def error_text(result) -> str:
    assert result.is_error, result.structured_content
    return result.content[0].text


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@dataclass
class RunningServer:
    url: str
    port: int
    process: subprocess.Popen
    log_path: Path

    def log(self) -> str:
        return self.log_path.read_text(encoding="utf-8", errors="replace")


@contextlib.contextmanager
def run_server(tmp_path: Path, **variables: str) -> Iterator[RunningServer]:
    """`python -m flobrain_mcp` on a free loopback port, stopped by its own PID afterwards."""
    port = free_port()
    log_path = tmp_path / "server.log"
    env = clean_env(DATA_DIR=str(tmp_path / "data"), HOST="127.0.0.1", PORT=str(port), **variables)
    with log_path.open("wb") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "flobrain_mcp"], cwd=ROOT, env=env, stdout=log, stderr=log
        )
    try:
        deadline = time.monotonic() + 20
        while True:
            if process.poll() is not None:
                pytest.fail(f"server exited with {process.returncode}: {log_path.read_text(errors='replace')}")
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                if time.monotonic() > deadline:
                    pytest.fail("server did not start listening")
                time.sleep(0.05)
        yield RunningServer(f"http://127.0.0.1:{port}/mcp", port, process, log_path)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
