import logging  # for type hinting
import io
from contextlib import redirect_stdout
from typing import Callable, Any, Optional

from departure.commons import config

_console_handler: Optional[logging.Handler] = None


def log_function_stdout_to_debug(
    logger: logging.Logger, function: Callable[..., None], *argv: Any
):
    # skip the work (e.g. formatting a table of departures) if it isn't logged
    if not logger.isEnabledFor(logging.DEBUG):
        return
    stdout_string = io.StringIO()
    with redirect_stdout(stdout_string):
        function(*argv)
    logger.debug(stdout_string.getvalue())


def init_logging(level: Optional[str] = None) -> logging.Logger:
    """Logs of departure to the console, at `level`, else at the log.level setting.
    Call it once settings given as options are applied; calling it again only changes
    the level."""
    global _console_handler
    logger = logging.getLogger("departure")

    if _console_handler is None:
        _console_handler = logging.StreamHandler()
        _console_handler.setFormatter(
            logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        )
        logger.addHandler(_console_handler)

    default = config.SETTINGS["log.level"].default
    error = None
    if level is None:
        try:
            level = config.get("log.level")
        except config.ConfigException as e:
            level, error = default, str(e)
    name = str(level).strip().upper()
    if name not in config.LOG_LEVELS:
        error = (
            f"unknown log level {level} (one of {', '.join(config.LOG_LEVELS)}), "
            f"using {default}"
        )
        name = default
    logger.setLevel(name)
    if error:
        logger.error("%s", error)

    return logger
