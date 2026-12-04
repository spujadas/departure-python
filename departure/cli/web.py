import uvicorn
import click

from departure.commons import config


@click.command()
@config.options(config.WEB)
def start(**kwargs):
    """
    Starts the departure web server (API, and the front end if web.static_webroot is
    set) on port 8000.

    Settings: options, else environment variables, else the configuration file.
    """
    config.apply_options(kwargs)
    # reload: development only (restarts when the code changes); it runs the server in a
    # second process, which may keep the port if the console is closed without Ctrl+C
    uvicorn.run(
        "departure.web.api_server:app", reload=config.get("web.reload"), host="0.0.0.0"
    )


if __name__ == "__main__":
    start()
