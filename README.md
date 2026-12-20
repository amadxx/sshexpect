# sshexpect



[![CI](https://github.com/amadxx/sshexpect/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/amadxx/sshexpect/actions/workflows/ci.yml)
[![PyPi Version](https://img.shields.io/pypi/v/sshexpect.svg)](https://pypi.org/project/sshexpect/)
[![PyPI - Downloads](https://img.shields.io/pypi/dm/sshexpect.svg)](https://pypi.org/project/sshexpect/)
[![MIT License](https://img.shields.io/pypi/l/sshexpect.svg)](https://github.com/amadxx/sshexpect/blob/main/LICENSE)

## Overview

This library adapts `pexpect` to work with `asyncssh` and `paramiko`

See [wiki](https://github.com/amadxx/sshexpect/wiki) for more information.

## asyncssh example

```python
import asyncssh
import sshexpect

connection = await asyncssh.connect(...)

child = await sshexpect.spawn(connection, "bash")

await child.expect(...)
print(child.before)
child.sendline(...)

child.terminate()
```

`expect`, `expect_exact` and `expect_list` are coroutines here and must be awaited.

## paramiko example

```python
import paramiko
import sshexpect

connection = paramiko.SSHClient()
connection.connect(...)

child = sshexpect.spawn(connection, "bash")

child.expect(...)
print(child.before)
child.sendline(...)

child.terminate()
```

## End of output

With both libraries, `expect(pexpect.EOF)` matches when the remote command ends.

## Bytes mode

Text is encoded as UTF-8 by default. Pass `encoding=None` to `spawn` to send and match `bytes`.

## Installation

Python 3.11 or newer is required.

```bash
# from pypi, together with the SSH library you use
pip install "sshexpect[asyncssh]"
pip install "sshexpect[paramiko]"

# from sources
pip install git+https://github.com/amadxx/sshexpect.git
```

## Development

```bash
pip install -e . --group dev
ruff check
pytest
```

The tests start their own SSH server, so no setup is needed.

### Releasing

1. Set the new `version` in `pyproject.toml` and describe the changes in `CHANGELOG.md`.
2. When this is on `main`, push a matching tag: `git tag v1.2.3 && git push origin v1.2.3`.

GitHub Actions then runs the tests and publishes the package to PyPI.

## License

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
