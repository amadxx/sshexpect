import asyncio
import re

import asyncssh
import pexpect
import pytest
from conftest import BURST_LINES

import sshexpect


@pytest.fixture
async def spawn(asyncssh_connection):
    children = []

    async def _spawn(command, **kw):
        child = await sshexpect.spawn(asyncssh_connection, command, **kw)
        child.timeout = 5
        children.append(child)
        return child

    yield _spawn

    for child in children:
        child.ssh_proc.close()
        await child.ssh_proc.wait_closed()


async def test_round_trip(spawn):
    child = await spawn("echo")
    assert isinstance(child, sshexpect.SSHClientProcessExpect)
    await child.expect("ready> ")
    assert child.sendline("hello") == len("hello\n")
    await child.expect(r"got:(\w+)")
    assert child.match.group(1) == "hello"


async def test_non_ascii(spawn):
    child = await spawn("echo")
    await child.expect("ready> ")
    assert child.sendline("привіт") == len("привіт\n".encode())
    await child.expect("got:привіт")


async def test_send_bytes_in_text_mode(spawn):
    child = await spawn("echo")
    await child.expect("ready> ")
    assert child.send(b"hello\n") == 6
    await child.expect("got:hello")


async def test_bytes_mode(spawn):
    child = await spawn("echo", encoding=None)
    await child.expect(b"ready> ")
    assert child.sendline(b"hello") == len(b"hello\n")
    await child.expect(b"got:hello")


async def test_expect_exact(spawn):
    child = await spawn("echo")
    assert await child.expect_exact(["nope", "ready> "]) == 1
    child.sendline("a.b")
    await child.expect_exact("got:a.b")


async def test_expect_list(spawn):
    child = await spawn("echo")
    assert await child.expect_list([re.compile("nope"), re.compile("ready> ")]) == 1


async def test_expect_keeps_event_loop_running(spawn):
    child = await spawn("hold")
    await child.expect("holding")
    ticks = 0

    async def tick():
        nonlocal ticks
        while True:
            ticks += 1
            await asyncio.sleep(0.01)

    ticker = asyncio.create_task(tick())
    with pytest.raises(pexpect.TIMEOUT):
        await child.expect_exact("never", timeout=0.3)
    ticker.cancel()
    assert ticks > 5


async def test_eof_after_exit(spawn):
    child = await spawn("echo")
    await child.expect("ready> ")
    child.sendline("quit")
    await child.expect(pexpect.EOF)
    assert "bye" in child.before


async def test_large_output_is_complete(spawn):
    child = await spawn("burst")
    await child.expect("END")
    assert child.before.count("line ") == BURST_LINES


@pytest.mark.parametrize("force", [False, True])
async def test_terminate_gives_eof(spawn, force):
    child = await spawn("hold")
    await child.expect("holding")
    child.terminate(force=force)
    await child.expect(pexpect.EOF)


async def test_failed_spawn_closes_pipe(asyncssh_connection, pipes):
    asyncssh_connection.close()
    await asyncssh_connection.wait_closed()
    with pytest.raises(asyncssh.Error):
        await sshexpect.spawn(asyncssh_connection, "echo")
    assert pipes() == []
