import click
from click.testing import CliRunner
import pytest

def test_mutex_group_conflict():
    @click.command()
    @click.option("--a", mutex_group="g1")
    @click.option("--b", mutex_group="g1")
    def cli(a, b):
        pass
    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "val", "--b", "val"])
    assert result.exit_code != 0
    assert "mutually exclusive" in result.output

def test_mutex_group_no_conflict():
    @click.command()
    @click.option("--a", mutex_group="g1")
    @click.option("--b", mutex_group="g2")
    def cli(a, b):
        return f"{a}-{b}"
    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "1", "--b", "2"], standalone_mode=False)
    assert result.return_value == "1-2"

def test_requires_missing_dependency():
    @click.command()
    @click.option("--a")
    @click.option("--b", requires=["a"])
    def cli(a, b):
        pass
    runner = CliRunner()
    result = runner.invoke(cli, ["--b", "val"])
    assert result.exit_code != 0
    assert "requires" in result.output

def test_requires_satisfied_dependency():
    @click.command()
    @click.option("--a")
    @click.option("--b", requires=["a"])
    def cli(a, b):
        return f"{a}-{b}"
    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "1", "--b", "2"], standalone_mode=False)
    assert result.return_value == "1-2"

def test_requires_by_flag_name():
    @click.command()
    @click.option("--foo", "f")
    @click.option("--bar", requires=["--foo"])
    def cli(f, bar):
        return f"{f}-{bar}"
    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "1", "--bar", "2"], standalone_mode=False)
    assert result.return_value == "1-2"

def test_default_values_ignored_for_mutex():
    @click.command()
    @click.option("--a", default="1", mutex_group="g1")
    @click.option("--b", default="2", mutex_group="g1")
    def cli(a, b):
        return f"{a}-{b}"
    runner = CliRunner()
    result = runner.invoke(cli, [], standalone_mode=False)
    assert result.return_value == "1-2"

def test_env_var_source_awareness():
    @click.command()
    @click.option("--a", envvar="A", mutex_group="g1")
    @click.option("--b", envvar="B", mutex_group="g1")
    def cli(a, b):
        pass
    runner = CliRunner()
    result = runner.invoke(cli, [], env={"A": "1", "B": "2"})
    assert result.exit_code != 0
    assert "mutually exclusive" in result.output

def test_help_output_not_interfered():
    @click.command()
    @click.option("--a", mutex_group="g1", help="Option A")
    @click.option("--b", mutex_group="g1", help="Option B")
    def cli():
        pass
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Option A" in result.output
    assert "Option B" in result.output

def test_flag_is_active_only_if_set():
    @click.command()
    @click.option("--a", is_flag=True, default=False, mutex_group="g1")
    @click.option("--b", is_flag=True, default=False, mutex_group="g1")
    def cli(a, b):
        return f"{a}-{b}"
    runner = CliRunner()
    result = runner.invoke(cli, ["--a"], standalone_mode=False)
    assert result.return_value == "True-False"

def test_multiple_requires_chain():
    @click.command()
    @click.option("--a")
    @click.option("--b", requires=["a"])
    @click.option("--c", requires=["b"])
    def cli(a, b, c):
        return f"{a}-{b}-{c}"
    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "1", "--b", "2", "--c", "3"], standalone_mode=False)
    assert result.return_value == "1-2-3"

def test_mutex_group_with_three_options():
    @click.command()
    @click.option("--a", mutex_group="g1")
    @click.option("--b", mutex_group="g1")
    @click.option("--c", mutex_group="g1")
    def cli(a, b, c):
        pass
    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "1", "--c", "3"])
    assert result.exit_code != 0
    assert "mutually exclusive" in result.output

def test_requires_with_multiple_dependencies():
    @click.command()
    @click.option("--a")
    @click.option("--b")
    @click.option("--c", requires=["a", "b"])
    def cli(a, b, c):
        return f"{a}-{b}-{c}"
    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "1", "--b", "2", "--c", "3"], standalone_mode=False)
    assert result.return_value == "1-2-3"
