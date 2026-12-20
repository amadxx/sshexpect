import threading
import time

import pexpect
import pytest
from conftest import BURST_LINES

import sshexpect


@pytest.fixture
def spawn(paramiko_connection):
    def _spawn(command, **kw):
        child = sshexpect.spawn(paramiko_connection, command, **kw)
        child.timeout = 5
        return child

    return _spawn


def test_round_trip(spawn):
    child = spawn("echo")
    assert isinstance(child, sshexpect.ParamikoChannelExpect)
    child.expect("ready> ")
    assert child.sendline("hello") == len("hello\n")
    child.expect(r"got:(\w+)")
    assert child.match.group(1) == "hello"


def test_non_ascii(spawn):
    child = spawn("echo")
    child.expect_exact("ready> ")
    assert child.sendline("привіт") == len("привіт\n".encode())
    child.expect_exact("got:привіт")


def test_bytes_mode(spawn):
    child = spawn("echo", encoding=None)
    child.expect(b"ready> ")
    assert child.sendline(b"hello") == len(b"hello\n")
    child.expect_exact(b"got:hello")


def test_expect_timeout(spawn):
    child = spawn("hold")
    child.expect("holding")
    with pytest.raises(pexpect.TIMEOUT):
        child.expect("never", timeout=0.2)


def test_eof_after_exit(spawn):
    child = spawn("echo")
    child.expect("ready> ")
    child.sendline("quit")
    child.expect(pexpect.EOF)
    assert "bye" in child.before


def test_large_output_is_complete(spawn):
    child = spawn("burst")
    child.expect("END")
    assert child.before.count("line ") == BURST_LINES


def test_large_send_is_complete(spawn):
    child = spawn("count")
    child.expect("ready> ")
    assert child.sendline("x" * 200_000) == 200_001
    child.expect("length:200000")


def test_terminate_gives_eof(spawn):
    child = spawn("hold")
    child.expect("holding")
    child.terminate()
    child.expect(pexpect.EOF)


def test_idle_child_uses_no_cpu(spawn):
    child = spawn("hold")
    child.expect("holding")
    started = time.process_time()
    time.sleep(1)
    assert time.process_time() - started < 0.5


def test_reader_thread_does_not_block_exit_and_finishes(spawn):
    before = set(threading.enumerate())
    child = spawn("hold")
    (reader,) = set(threading.enumerate()) - before
    assert reader.daemon
    child.terminate()
    reader.join(5)
    assert not reader.is_alive()


def test_closing_child_stops_reader(spawn):
    before = set(threading.enumerate())
    child = spawn("burst")
    (reader,) = set(threading.enumerate()) - before
    child.close()
    reader.join(5)
    assert not reader.is_alive()


def test_failed_spawn_closes_pipe(paramiko_connection, pipes):
    paramiko_connection.get_transport().close()
    with pytest.raises(Exception):  # noqa: B017 - the type is up to paramiko
        sshexpect.spawn(paramiko_connection, "echo")
    assert pipes() == []
