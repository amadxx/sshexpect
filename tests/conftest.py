"""Fixtures: an in-process SSH server and a client for each supported library."""

import asyncio
import os
import threading

import asyncssh
import paramiko
import pytest

BURST_LINES = 20000
USERNAME = "user"


async def _handle(process):
    """Scripted remote commands, so that tests don't depend on a real shell."""
    out, command = process.stdout, process.command
    try:
        if command == "echo":
            out.write("ready> ")
            async for line in process.stdin:
                line = line.rstrip("\r\n")
                if line == "quit":
                    out.write("bye\r\n")
                    break
                out.write(f"got:{line}\r\nready> ")
        elif command == "count":
            out.write("ready> ")
            line = await process.stdin.readline()
            out.write(f"length:{len(line.rstrip())}\r\n")
        elif command == "burst":
            # One write: many small ones make pexpect rescan its buffer each time
            out.write("".join(f"line {number}\r\n" for number in range(BURST_LINES)) + "END")
        elif command == "hold":
            out.write("holding")
            await process.stdin.read()
        process.exit(0)
    except (asyncssh.SignalReceived, asyncssh.BreakReceived):
        process.exit(143)


class _Server(asyncssh.SSHServer):
    def begin_auth(self, username):
        return False


@pytest.fixture(scope="session")
def ssh_port():
    """Run an SSH server in a background thread and return its port."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()

    async def start():
        return await asyncssh.listen(
            "127.0.0.1",
            0,
            server_factory=_Server,
            server_host_keys=[asyncssh.generate_private_key("ssh-ed25519")],
            process_factory=_handle,
            line_editor=False,
        )

    async def stop():
        server.close()
        await server.wait_closed()

    server = asyncio.run_coroutine_threadsafe(start(), loop).result(10)
    yield server.get_port()
    asyncio.run_coroutine_threadsafe(stop(), loop).result(10)
    loop.call_soon_threadsafe(loop.stop)
    thread.join(10)


@pytest.fixture
async def asyncssh_connection(ssh_port):
    async with asyncssh.connect(
        "127.0.0.1", ssh_port, username=USERNAME, known_hosts=None, config=None, client_keys=None
    ) as connection:
        yield connection


@pytest.fixture
def paramiko_connection(ssh_port):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    # The server accepts any user without authentication
    transport = paramiko.Transport(("127.0.0.1", ssh_port))
    transport.start_client(timeout=10)
    transport.auth_none(USERNAME)
    client._transport = transport
    yield client
    client.close()


@pytest.fixture
def pipes(monkeypatch):
    """Record the pipes opened by sshexpect; returns a function listing the fds still open."""
    opened = []
    real_pipe = os.pipe

    def recording_pipe():
        fds = real_pipe()
        opened.extend((fd, os.fstat(fd).st_ino) for fd in fds)
        return fds

    monkeypatch.setattr(os, "pipe", recording_pipe)

    def still_open():
        result = []
        for fd, inode in opened:
            try:
                if os.fstat(fd).st_ino == inode:
                    result.append(fd)
            except OSError:
                pass
        return result

    return still_open
