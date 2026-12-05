"""
Settings of departure, from (highest priority first):

1. command line options (`departure`, `departure-web`, `departure-server`),
2. environment variables,
3. the configuration file (TOML),
4. defaults.

The configuration file is the one given with `--config`, else the one in the
DEPARTURE_CONFIG environment variable, else `departure.toml` in the user's configuration
directory (`%APPDATA%\\departure` on Windows, `$XDG_CONFIG_HOME/departure` or
`~/.config/departure` elsewhere), if it exists. See `departure.toml.template`.

Command line options are applied by copying them to the environment variables, so that
they also reach the processes started by `departure-web --web-reload`, and libraries
that read the environment (PYSDL2_DLL_PATH).
"""

import dataclasses
import logging
import os
import pathlib
import tomllib
from typing import Any, Callable, Optional

import click

logger = logging.getLogger(__name__)

CONFIG_VARIABLE = "DEPARTURE_CONFIG"
CONFIG_FILENAME = "departure.toml"

# commands that a setting is an option of
DEPARTURE = "departure"
WEB = "departure-web"
SERVER = "departure-server"
CLIENTS = (DEPARTURE, WEB)
ALL_COMMANDS = (DEPARTURE, WEB, SERVER)

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


class ConfigException(Exception):
    pass


@dataclasses.dataclass(frozen=True)
class Setting:
    name: str  # dotted: section.key in the file
    env: str
    help: str
    commands: tuple
    default: Any = None
    is_path: bool = False  # relative paths in the file are relative to the file
    is_flag: bool = False
    choices: Optional[tuple] = None  # allowed values, case insensitive

    @property
    def option(self) -> str:
        return "--" + self.name.replace(".", "-").replace("_", "-")


SETTINGS = {
    s.name: s
    for s in (
        Setting("tfl.app_key", "TFL_APP_KEY", "TfL Unified API key.", CLIENTS),
        Setting("national_rail.token", "LDB_TOKEN", "National Rail token.", CLIENTS),
        Setting("ns.api_key", "NS_API_KEY", "NS API key.", CLIENTS),
        Setting("idfm.api_key", "IDFM_API_KEY", "IDFM (PRIM) API key.", CLIENTS),
        Setting(
            "sncf.cache_dir",
            "DEPARTURE_CACHE_DIR",
            "Directory of the SNCF timetable [~/.cache/departure].",
            CLIENTS,
            is_path=True,
        ),
        Setting(
            "flights.location",
            "DEPARTURE_FLIGHTS_LOCATION",
            "Default location of flights.",
            CLIENTS,
        ),
        Setting(
            "flights.nominatim_url",
            "DEPARTURE_NOMINATIM_URL",
            "Nominatim server used to find places.",
            CLIENTS,
            default="https://nominatim.openstreetmap.org",
        ),
        Setting(
            "board.server",
            "DEPARTURE_BOARD_SERVER",
            "Address of the board server.",
            CLIENTS,
            default="127.0.0.1",
        ),
        Setting(
            "board.port",
            "DEPARTURE_BOARD_PORT",
            "Port of the board server.",
            CLIENTS,
            default="50051",
        ),
        Setting(
            "web.static_webroot",
            "DEPARTURE_STATIC_WEBROOT",
            "Front end build to serve.",
            (WEB,),
            is_path=True,
        ),
        Setting(
            "web.reload",
            "UVICORN_RELOAD",
            "Restart when the code changes (development only).",
            (WEB,),
            default=False,
            is_flag=True,
        ),
        Setting(
            "log.level",
            "DEPARTURE_LOG_LEVEL",
            "Logging level: DEBUG (also the departures at each refresh), INFO, WARNING, "
            "ERROR or CRITICAL [INFO].",
            ALL_COMMANDS,
            default="INFO",
            choices=LOG_LEVELS,
        ),
        Setting(
            "server.sdl2_dll_path",
            "PYSDL2_DLL_PATH",
            "Directory of SDL2.dll (SDL2 back ends).",
            (SERVER,),
            is_path=True,
        ),
    )
}

FALSE_STRINGS = ("", "0", "false", "no", "off")

_file_cache: dict = {}


def default_config_path() -> pathlib.Path:
    if os.name == "nt" and os.environ.get("APPDATA"):
        base = pathlib.Path(os.environ["APPDATA"])
    else:
        base = pathlib.Path(
            os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config"
        )
    return base / "departure" / CONFIG_FILENAME


def config_path() -> Optional[pathlib.Path]:
    """Path of the configuration file, None if there isn't one."""
    path = os.environ.get(CONFIG_VARIABLE)
    if path:
        path = pathlib.Path(path).expanduser()
        if not path.is_file():
            raise ConfigException(f"configuration file not found: {path}")
        return path
    path = default_config_path()
    return path if path.is_file() else None


def _flatten(table: dict, prefix: str = "") -> dict:
    values = {}
    for key, value in table.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            values.update(_flatten(value, name + "."))
        else:
            values[name] = value
    return values


def read_file(path: pathlib.Path) -> dict:
    """Settings in a configuration file, by dotted name."""
    try:
        with open(path, "rb") as f:
            values = _flatten(tomllib.load(f))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigException(f"can't read configuration file {path}: {e}") from e

    for name in [n for n in values if n not in SETTINGS]:
        logger.warning("unknown setting %s in %s", name, path)
        del values[name]

    for name, value in values.items():
        setting = SETTINGS[name]
        if setting.is_flag:
            if not isinstance(value, bool):
                raise ConfigException(f"{name} in {path} must be true or false")
        elif isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise ConfigException(f"{name} in {path} must be a string or a number")
        else:
            value = str(value)
            if setting.choices and value and value.upper() not in setting.choices:
                raise ConfigException(
                    f"{name} in {path} must be one of {', '.join(setting.choices)}"
                )
            if setting.is_path and value:
                value = str(path.parent / pathlib.Path(value).expanduser())
        values[name] = value
    return values


def _file_values() -> dict:
    path = config_path()
    if path is None:
        return {}
    key = str(path.resolve())
    if key not in _file_cache:
        _file_cache[key] = read_file(path)
    return _file_cache[key]


def get(name: str):
    """Value of a setting: environment variable, else configuration file, else default.
    An empty environment variable counts as not set. Flags are booleans, other settings
    strings or None."""
    setting = SETTINGS[name]
    value = os.environ.get(setting.env)
    if value:
        return value.strip().lower() not in FALSE_STRINGS if setting.is_flag else value
    value = _file_values().get(name)
    if value is None or value == "":
        return setting.default
    return value


def require(name: str, exception_class=ConfigException) -> str:
    """Value of a setting that must be set."""
    value = get(name)
    if not value:
        raise exception_class(f"{name} not set: {how_to_set(name)}")
    return value


def how_to_set(name: str) -> str:
    setting = SETTINGS[name]
    return (
        f"set {name} in the configuration file, "
        f"the {setting.env} environment variable or the {setting.option} option"
    )


def apply(config_file: Optional[str] = None, **overrides) -> None:
    """Applies the --config option and settings given as options (by dotted name, None
    if not given), so that they override the environment variables, also in
    subprocesses."""
    if config_file:
        os.environ[CONFIG_VARIABLE] = str(pathlib.Path(config_file).resolve())
    for name, value in overrides.items():
        if value is None:
            continue
        setting = SETTINGS[name]
        if setting.is_flag:
            value = "1" if value else "0"
        os.environ[setting.env] = str(value)
    config_path()  # fail early if --config or DEPARTURE_CONFIG is wrong


def export(name: str) -> None:
    """Copies a setting from the configuration file to its environment variable if that
    isn't set, for libraries that read it."""
    setting = SETTINGS[name]
    value = get(name)
    if value and not os.environ.get(setting.env):
        os.environ[setting.env] = str(value)


def options(command: str) -> Callable:
    """Decorator adding --config and the options of the settings of a command. They're
    consumed: apply them with apply_options(kwargs) at the start of the command."""

    def decorator(function):
        for setting in reversed(
            [s for s in SETTINGS.values() if command in s.commands]
        ):
            if setting.is_flag:
                decls = [f"{setting.option}/--no-{setting.option[2:]}"]
            else:
                decls = [setting.option]
            function = click.option(
                *decls,
                f"setting_{setting.name.replace('.', '__')}",
                type=(
                    click.Choice(setting.choices, case_sensitive=False)
                    if setting.choices
                    else None
                ),
                default=None,
                help=f"{setting.help} Env: {setting.env}.",
            )(function)
        return click.option(
            "--config",
            "config_file",
            type=click.Path(exists=True, dir_okay=False),
            default=None,
            help=f"Configuration file. Env: {CONFIG_VARIABLE}. Default: "
            f"{CONFIG_FILENAME} in %APPDATA%\\departure (Windows) or "
            "~/.config/departure.",
        )(function)

    return decorator


def apply_options(kwargs: dict) -> None:
    """Removes the options added by options() from a command's kwargs, and applies
    them."""
    overrides = {
        key[len("setting_") :].replace("__", "."): kwargs.pop(key)
        for key in [k for k in kwargs if k.startswith("setting_")]
    }
    try:
        apply(kwargs.pop("config_file", None), **overrides)
    except ConfigException as e:
        raise click.ClickException(str(e)) from e
