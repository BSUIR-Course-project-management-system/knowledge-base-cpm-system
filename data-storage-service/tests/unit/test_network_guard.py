import socket

import pytest


def test_network_is_blocked() -> None:
    with pytest.raises(AssertionError, match="запрещены"):
        socket.create_connection(("127.0.0.1", 1), timeout=0.01)
