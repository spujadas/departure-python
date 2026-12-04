import os
import tempfile


def pytest_configure(config):  # pylint: disable=unused-argument
    """Tests don't read the user's configuration file: empty one instead."""
    handle, path = tempfile.mkstemp(suffix=".toml")
    os.close(handle)
    os.environ["DEPARTURE_CONFIG"] = path
