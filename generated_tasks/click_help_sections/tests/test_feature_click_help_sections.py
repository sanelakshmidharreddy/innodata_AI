import pytest
import click
from click.testing import CliRunner

@pytest.fixture
def runner():
    return CliRunner()

def test_help_section_basic_grouping(runner):
    @click.command()
    @click.option('--foo', help_section='Custom', help='Foo option')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Custom' in result.output
    assert 'Foo option' in result.output

def test_help_section_multiple_sections(runner):
    @click.command()
    @click.option('--a', help_section='Alpha', help='A')
    @click.option('--b', help_section='Beta', help='B')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Alpha' in result.output
    assert 'Beta' in result.output
    assert result.output.find('Alpha') < result.output.find('Beta')

def test_help_section_mixed_with_default(runner):
    @click.command()
    @click.option('--custom', help_section='Custom', help='Custom opt')
    @click.option('--default', help='Default opt')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Custom' in result.output
    assert 'Options' in result.output
    assert 'Custom opt' in result.output
    assert 'Default opt' in result.output

def test_help_section_hidden_option_exclusion(runner):
    @click.command()
    @click.option('--visible', help_section='Custom', help='Visible')
    @click.option('--hidden', help_section='Custom', hidden=True, help='Hidden')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Visible' in result.output
    assert 'Hidden' not in result.output

def test_help_section_suppress_empty_section(runner):
    @click.command()
    @click.option('--hidden', help_section='EmptySection', hidden=True, help='Hidden')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'EmptySection' not in result.output

def test_help_section_ordering_by_first_appearance(runner):
    @click.command()
    @click.option('--b', help_section='B', help='B')
    @click.option('--a', help_section='A', help='A')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert result.output.find('B') < result.output.find('A')

def test_help_section_none_is_default(runner):
    @click.command()
    @click.option('--opt', help_section=None, help='Opt')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Options' in result.output
    assert 'Opt' in result.output

def test_help_section_interaction_with_arguments(runner):
    @click.command()
    @click.argument('arg')
    @click.option('--opt', help_section='Custom', help='Opt')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Custom' in result.output

def test_help_section_formatting_preservation(runner):
    @click.command()
    @click.option('--long', help_section='Custom', help='This is a very long help text that should be wrapped by the formatter correctly.')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Custom' in result.output
    assert 'This is a very long' in result.output

def test_help_section_multiple_options_same_section(runner):
    @click.command()
    @click.option('--o1', help_section='Group', help='O1')
    @click.option('--o2', help_section='Group', help='O2')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert result.output.count('Group') == 1
    assert 'O1' in result.output
    assert 'O2' in result.output

def test_help_section_empty_string_as_header(runner):
    @click.command()
    @click.option('--opt', help_section='', help='Opt')
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert 'Opt' in result.output
