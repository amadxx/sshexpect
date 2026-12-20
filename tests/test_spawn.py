import pytest

import sshexpect


def test_unsupported_connection():
    with pytest.raises(ValueError, match="Unsupported connection type"):
        sshexpect.spawn(object(), "echo")
