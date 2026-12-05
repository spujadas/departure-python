import logging
import os

import click
import pytest
from click.testing import CliRunner

from departure.cli import server
from departure.commons import config, log

CONFIG = """
[tfl]
app_key = "file-tfl"

[board]
server = "192.0.2.1"
port = 50052

[web]
static_webroot = "dist"
reload = true

[unknown]
key = "x"
"""


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "departure.toml"
    path.write_text(CONFIG, encoding="utf-8")
    monkeypatch.setenv("DEPARTURE_CONFIG", str(path))
    for setting in config.SETTINGS.values():
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.setattr(config, "_file_cache", {})
    return path


def test_file_values_and_defaults(config_file):
    assert config.get("tfl.app_key") == "file-tfl"
    assert config.get("board.server") == "192.0.2.1"
    assert config.get("board.port") == "50052"  # strings, like environment variables
    assert config.get("web.reload") is True
    assert config.get("web.static_webroot") == str(config_file.parent / "dist")
    assert config.get("ns.api_key") is None
    assert config.get("flights.nominatim_url") == "https://nominatim.openstreetmap.org"


def test_environment_overrides_file(config_file, monkeypatch):
    monkeypatch.setenv("TFL_APP_KEY", "env-tfl")
    monkeypatch.setenv("UVICORN_RELOAD", "0")
    monkeypatch.setenv("DEPARTURE_BOARD_SERVER", "")  # empty: not set
    assert config.get("tfl.app_key") == "env-tfl"
    assert config.get("web.reload") is False
    assert config.get("board.server") == "192.0.2.1"


def test_options_override_environment(config_file, monkeypatch):
    monkeypatch.setenv("TFL_APP_KEY", "env-tfl")
    seen = {}

    @click.command()
    @config.options(config.WEB)
    def command(**kwargs):
        config.apply_options(kwargs)
        assert not kwargs
        seen["key"] = config.get("tfl.app_key")
        seen["reload"] = config.get("web.reload")
        seen["port"] = config.get("board.port")

    result = CliRunner().invoke(
        command, ["--tfl-app-key", "cli-tfl", "--no-web-reload"]
    )
    assert result.exit_code == 0, result.output
    assert seen == {"key": "cli-tfl", "reload": False, "port": "50052"}
    assert os.environ["TFL_APP_KEY"] == "cli-tfl"  # reaches subprocesses


def test_config_option(config_file, tmp_path, monkeypatch):
    other = tmp_path / "other.toml"
    other.write_text('[ns]\napi_key = "other-ns"\n', encoding="utf-8")
    seen = {}

    @click.command()
    @config.options(config.DEPARTURE)
    def command(**kwargs):
        config.apply_options(kwargs)
        seen["ns"] = config.get("ns.api_key")
        seen["tfl"] = config.get("tfl.app_key")

    result = CliRunner().invoke(command, ["--config", str(other)])
    assert result.exit_code == 0, result.output
    assert seen == {"ns": "other-ns", "tfl": None}


def test_require(config_file):
    assert config.require("tfl.app_key") == "file-tfl"
    with pytest.raises(ValueError, match="NS_API_KEY"):
        config.require("ns.api_key", ValueError)


def test_missing_config_file(monkeypatch, tmp_path):
    monkeypatch.setenv("DEPARTURE_CONFIG", str(tmp_path / "missing.toml"))
    with pytest.raises(config.ConfigException):
        config.get("tfl.app_key")


def test_wrong_type(config_file):
    config_file.write_text('[web]\nreload = "yes"\n', encoding="utf-8")
    with pytest.raises(config.ConfigException, match="web.reload"):
        config.get("web.reload")


def test_server_early_options():
    argv = ["--config=a.toml", "--server-sdl2-dll-path", "dlls", "sdl", "--config", "b"]
    assert server.early_options(argv) == {
        "--config": "a.toml",
        "--server-sdl2-dll-path": "dlls",
    }


def test_log_level(config_file, monkeypatch):
    logger = logging.getLogger("departure")
    monkeypatch.setattr(logger, "level", logger.level)  # restored after the test

    log.init_logging()
    assert logger.level == logging.INFO  # default

    config_file.write_text('[log]\nlevel = "warning"\n', encoding="utf-8")
    monkeypatch.setattr(config, "_file_cache", {})
    log.init_logging()
    assert logger.level == logging.WARNING

    monkeypatch.setenv("DEPARTURE_LOG_LEVEL", "debug")
    log.init_logging()
    assert logger.level == logging.DEBUG
    assert len([h for h in logger.handlers if h is log._console_handler]) == 1

    monkeypatch.setenv("DEPARTURE_LOG_LEVEL", "loud")  # unknown: default
    log.init_logging()
    assert logger.level == logging.INFO


def test_log_level_option(config_file):
    seen = {}

    @click.command()
    @config.options(config.DEPARTURE)
    def command(**kwargs):
        config.apply_options(kwargs)
        seen["level"] = config.get("log.level")

    result = CliRunner().invoke(command, ["--log-level", "error"])
    assert result.exit_code == 0, result.output
    assert seen == {"level": "ERROR"}
    result = CliRunner().invoke(command, ["--log-level", "loud"])
    assert result.exit_code != 0


def test_log_level_in_file(config_file):
    config_file.write_text('[log]\nlevel = "loud"\n', encoding="utf-8")
    with pytest.raises(config.ConfigException, match="log.level"):
        config.get("log.level")


def test_debug_output_only_if_logged():
    logger = logging.getLogger("departure.test")
    calls = []
    logger.setLevel(logging.INFO)
    log.log_function_stdout_to_debug(logger, calls.append, 1)
    assert not calls
    logger.setLevel(logging.DEBUG)
    log.log_function_stdout_to_debug(logger, calls.append, 1)
    assert calls == [1]
