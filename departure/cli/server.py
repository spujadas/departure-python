import importlib
import logging
import pkgutil
import sys

import click

from departure.commons import config
from departure.commons.log import init_logging

logger = logging.getLogger(__name__)


# CLI entry point
@click.group()
@config.options(config.SERVER)
def entry_point(**kwargs):
    """
    Starts a departure board display server using the back end specified by COMMAND.
    Back ends are available as additional packages, see online documentation for full
    list.

    Settings: options before COMMAND, else environment variables, else the configuration
    file.
    """
    config.apply_options(kwargs)


def early_options(argv: list) -> dict:
    """Values of the options of the group, which are needed before the back ends are
    imported (pysdl2 reads PYSDL2_DLL_PATH when imported), by option name."""
    names = {"--config"} | {
        s.option for s in config.SETTINGS.values() if config.SERVER in s.commands
    }
    values = {}
    i = 0
    while i < len(argv) and argv[i].startswith("-"):  # until COMMAND
        name, equals, value = argv[i].partition("=")
        if name in names and not equals and i + 1 < len(argv):
            value = argv[i + 1]
            i += 1
        if name in names:
            values[name] = value
        i += 1
    return values


def apply_early_options(argv: list) -> None:
    values = early_options(argv)
    try:
        config.apply(
            values.pop("--config", None),
            **{
                s.name: values.get(s.option)
                for s in config.SETTINGS.values()
                if config.SERVER in s.commands
            },
        )
        config.export("server.sdl2_dll_path")
    except config.ConfigException as e:
        init_logging()
        logger.error("%s", e)
    else:
        init_logging()


# find modules in namespace
def iter_namespace(ns_pkg):
    # code from https://packaging.python.org/guides/creating-and-discovering-plugins/
    # Specifying the second argument (prefix) to iter_modules makes the
    # returned name an absolute name instead of a relative one. This allows
    # import_module to work without having to do additional modification to
    # the name.
    return pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + ".")


# find available renderers (departure.renderer.*) and add their command to CLI
def add_renderers(group: click.Group, ns_pkg) -> None:
    for _, name, _ in iter_namespace(ns_pkg):
        # get .cli submodule
        try:
            submodule = importlib.import_module(".cli", name)
        except ImportError as e:
            # e.g. outdated back end, or missing library: don't hide other back ends
            logger.warning("back end %s is not available: %s", name, e)
            continue

        # get run() function - bound to @click.command
        command_function = getattr(submodule, "run")

        # get command name for CLI
        command_name = getattr(submodule, "COMMAND")

        # add command to CLI
        group.add_command(command_function, name=command_name)


# settings for the back ends, then import them if any
apply_early_options(sys.argv[1:])
try:
    # ignore pylint errors if no renderers available => will be caught at runtime
    # pylint: disable=no-name-in-module,import-error
    import departure.renderer
except ModuleNotFoundError:
    # run anyway if no renderers found
    pass
else:
    # pylint: disable=no-member
    add_renderers(entry_point, departure.renderer)


if __name__ == "__main__":
    entry_point()
