# Changelog

## 1.1.0

### Changed

- Python 3.11 or newer and pexpect 4.9 or newer are required.
- asyncssh: `expect_exact` and `expect_list` are now coroutines, like `expect`, and must be awaited.
  Before, they blocked the event loop.

### Added

- Extras `sshexpect[asyncssh]` and `sshexpect[paramiko]`.

### Fixed

- paramiko: output is no longer lost when the command exits.
- paramiko: `expect(pexpect.EOF)` matches when the command ends, instead of timing out.
- paramiko: waiting for output no longer uses a full CPU core.
- paramiko: a running command no longer keeps the Python process from exiting.
- paramiko: `send` sends all data, and returns the number of bytes rather than characters.
- asyncssh: `send` and `sendline` work with `encoding=None`.
- File descriptors are closed when `spawn` fails.

## 1.0.6

- Last release before this changelog was started.
