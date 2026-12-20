"""
pexpect.spawn functionality for asyncssh

LICENSE:
    The MIT License (MIT)

    Copyright (c) 2022 Dmytro Pavliuk

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.
"""

import os
import threading
import typing

import pexpect.fdpexpect

HAVE_ASYNCSSH = False
HAVE_PARAMIKO = False


try:
    import asyncssh
    HAVE_ASYNCSSH = True
except ImportError:
    pass

try:
    import paramiko
    HAVE_PARAMIKO = True
except ImportError:
    pass


class SSHClientProcessExpect(pexpect.fdpexpect.fdspawn):
    "Fdspawn-based class for asyncssh process"
    def __init__(self, fd: int, proc: "asyncssh.process.SSHClientProcess", *args, **kwargs) -> None:
        super().__init__(fd, *args, **kwargs)
        self.ssh_proc = proc

    def terminate(self, force=False):
        "Terminate the process"
        if force:
            self.ssh_proc.kill()
        else:
            self.ssh_proc.terminate()

    def send(self, s: "typing.Union[str, bytes]"):
        "Write to stdin, return number of bytes written"

        if self.encoding is None:
            s = self._coerce_send_string(s)
            datalen = len(s)
        elif isinstance(s, (bytes, bytearray)):
            datalen = len(s)
            s = s.decode(self.encoding, self.codec_errors)
        else:
            datalen = len(s.encode(self.encoding, self.codec_errors))

        self.ssh_proc.stdin.write(s)

        return datalen

    def expect(self, *args, **kw):
        "Run fdexpect.expect asynchronously"
        kw["async_"] = True
        return super().expect(*args, **kw)

    # pexpect's expect() passes async_ to expect_list() by position,
    # so these two need the same parameter order as in pexpect

    def expect_list(self, pattern_list, timeout=-1, searchwindowsize=-1, async_=True, **kw):
        "Run fdexpect.expect_list asynchronously"
        return super().expect_list(pattern_list, timeout, searchwindowsize, True, **kw)

    def expect_exact(self, pattern_list, timeout=-1, searchwindowsize=-1, async_=True, **kw):
        "Run fdexpect.expect_exact asynchronously"
        return super().expect_exact(pattern_list, timeout, searchwindowsize, True, **kw)


async def spawn_asyncssh(connection: "asyncssh.SSHClientConnection"
                        , *args, **kw) \
                        -> SSHClientProcessExpect:
    """
        Spawn process using asyncssh :class:`SSHClientConnection`

        It have same arguments as :meth:`create_process` of :class:`SSHClientConnection`

        :returns: :class:`.SSHClientProcessExpect`
    """

    # Prepare pipe to redirect process stdout to fdexpect
    child_fd, stdout_fd = os.pipe()

    # asyncssh closes this file when the process output ends
    stdout = kw["stdout"] = os.fdopen(stdout_fd, "wb", buffering=0)

    # Set default terminal to request PTY
    kw["term_type"] = kw.get("term_type", "vt100")

    # Set default encoding options
    kw["encoding"] = kw.get("encoding", "utf-8")
    kw["errors"] = kw.get("errors", "strict")

    # Spawn remote process
    try:
        proc = await connection.create_process(*args, **kw)
    except BaseException:
        stdout.close()
        os.close(child_fd)
        raise

    # Create fdspawn child
    return SSHClientProcessExpect(child_fd
                                 , proc
                                 , encoding=kw["encoding"]
                                 , codec_errors=kw["errors"]
                                 )


class ParamikoChannelExpect(pexpect.fdpexpect.fdspawn):
    "Fdspawn-based class for paramiko channel"
    def __init__(self, fd: int, proc: "paramiko.Channel", *args, **kwargs) -> None:
        super().__init__(fd, *args, **kwargs)
        self.ssh_proc = proc

    def terminate(self, force=False):
        "Terminate the process"
        self.ssh_proc.close()

    def send(self, s):
        "Write to stdin, return number of bytes written"
        if isinstance(s, str):
            s = s.encode(self.encoding or "utf-8", self.codec_errors)

        # Channel.send() may send only a part of the data
        self.ssh_proc.sendall(s)

        return len(s)


def spawn_paramiko(connection: "paramiko.SSHClient"
                  , command: typing.AnyStr
                  , **kw) \
                    -> ParamikoChannelExpect:
    """Spawn process using paramiko :class:`SSHClient`

        :param str command: a shell command to execute.

        :param int window_size: optional window size for this session.
        :param int max_packet_size: optional max packet size for this session.

        :param str term: the terminal type to emulate
            (for example, ``'vt100'``)
        :param int width: width (in characters) of the terminal screen
        :param int height: height (in characters) of the terminal screen
        :param int width_pixels: width (in pixels) of the terminal screen
        :param int height_pixels: height (in pixels) of the terminal screen


        :returns: `.ParamikoChannelExpect`

        :raises:
            `paramiko.SSHException` -- if the request is rejected or the session ends
            prematurely
    """
    kwkeys = {
        "session": ("window_size", "max_packet_size", "timeout"),
        "pty": ("term", "width", "height", "width_pixels", "height_pixels"),
        "spawn": ("buff_size", "encoding", "errors")
    }

    kwmap = {}

    for kwdest, kwnames in kwkeys.items():
        kwargs = {}
        for name in kwnames:
            if name in kw:
                kwargs[name] = kw[name]
        kwmap[kwdest] = kwargs

    # Open session
    session: "paramiko.Channel" = connection.get_transport().open_session(**kwmap["session"])

    try:
        # Request PTY
        session.get_pty(**kwmap["pty"])

        # Spawn remote process
        session.exec_command(command)
    except BaseException:
        session.close()
        raise

    # Prepare pipe to redirect process stdout to fdexpect
    child_fd, stdout = os.pipe()

    buff_size = kwmap["spawn"].get("buff_size", 2048)

    def redirect():
        "Thread for redirecting stdout from session to pipe"
        try:
            # recv() blocks until there is data, and returns nothing on EOF
            while data := session.recv(buff_size):
                os.write(stdout, data)
        except OSError:
            # The reading end of the pipe is closed, nobody needs the output
            pass
        finally:
            # Closing the pipe is what makes expect() see EOF
            os.close(stdout)

    # Redirect stdout. Thread will finish when the output ends or after terminate() call
    threading.Thread(target=redirect, daemon=True).start()

    return ParamikoChannelExpect(child_fd
                                , session
                                , encoding=kwmap["spawn"].get("encoding", "utf-8")
                                , codec_errors=kwmap["spawn"].get("errors", "strict")
                                )


def spawn(connection: "typing.Union[asyncssh.SSHClientConnection, paramiko.SSHClient]"
         , command, *args, **kw) \
         -> typing.Union[SSHClientProcessExpect, ParamikoChannelExpect]:
    """Spawn SSH process and create pexpect-like object

       :param connection:
            Object which represents SSH connection
            It can be one of following classes:
            - :class:`asyncssh.SSHClientConnection`
            - :class:`paramiko.SSHClient`

        :param str command: a shell command to execute.

        :type connection: `asyncssh.SSHClientConnection` or `paramiko.SSHClient`

        :returns: `SSHClientProcessExpect` or `ParamikoChannelExpect`

    """

    if HAVE_ASYNCSSH and issubclass(type(connection), asyncssh.SSHClientConnection):
        return spawn_asyncssh(connection, command, *args, **kw)

    if HAVE_PARAMIKO and issubclass(type(connection), paramiko.SSHClient):
        return spawn_paramiko(connection, command, *args, **kw)

    raise ValueError("Unsupported connection type")
