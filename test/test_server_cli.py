import importlib
import sys

import click

from departure.cli import server

GOOD = """
import click

COMMAND = "good"


@click.command()
def run():
    pass
"""


def test_broken_back_end_does_not_hide_others(tmp_path, monkeypatch):
    for name, source in (
        ("a_missing_module", "import module_that_does_not_exist"),
        ("b_missing_library", "raise ImportError('no DLL')"),
        ("c_good", GOOD),
    ):
        directory = tmp_path / "fake_renderers" / name
        directory.mkdir(parents=True)
        (directory / "__init__.py").write_text("")
        (directory / "cli.py").write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()

    group = click.Group()
    server.add_renderers(group, importlib.import_module("fake_renderers"))
    assert list(group.commands) == ["good"]

    for module in [m for m in sys.modules if m.startswith("fake_renderers")]:
        del sys.modules[module]
