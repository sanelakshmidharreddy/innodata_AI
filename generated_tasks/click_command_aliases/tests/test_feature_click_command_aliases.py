import pytest
import click
from click.testing import CliRunner

def test_alias_invocation():
    @click.group()
    def cli(): pass
    @cli.command(aliases=['alt'])
    def target(): click.echo('success')
    runner = CliRunner()
    result = runner.invoke(cli, ['alt'])
    assert result.exit_code == 0
    assert result.output == 'success\n'

def test_alias_override():
    @click.group()
    def cli(): pass
    cmd = click.Command('target', callback=lambda: None, aliases=['orig'])
    cli.add_command(cmd, aliases=['new'])
    runner = CliRunner()
    assert runner.invoke(cli, ['orig']).exit_code != 0
    assert runner.invoke(cli, ['new']).exit_code == 0

def test_collision_name_alias():
    @click.group()
    def cli(): pass
    cli.command(name='cmd1')(lambda: None)
    with pytest.raises(ValueError, match='already defined'):
        cli.add_command(click.Command('cmd2', callback=lambda: None), aliases=['cmd1'])

def test_collision_alias_alias():
    @click.group()
    def cli(): pass
    cli.add_command(click.Command('c1', callback=lambda: None), aliases=['a1'])
    with pytest.raises(ValueError, match='already defined'):
        cli.add_command(click.Command('c2', callback=lambda: None), aliases=['a1'])

def test_invalid_alias_whitespace():
    @click.group()
    def cli(): pass
    with pytest.raises(ValueError, match='empty'):
        cli.add_command(click.Command('c1', callback=lambda: None), aliases=[' '])

def test_help_output_format():
    @click.group()
    def cli(): pass
    cli.add_command(click.Command('target', callback=lambda: None), aliases=['a1', 'a2'])
    runner = CliRunner()
    result = runner.invoke(cli, ['--help'])
    assert 'target (a1, a2)' in result.output

def test_shell_completion_includes_aliases():
    @click.group()
    def cli(): pass
    cli.add_command(click.Command('target', callback=lambda: None), aliases=['alias1'])
    ctx = click.Context(cli)
    completions = [c.value for c in cli.shell_complete(ctx, 'alias')]
    assert 'alias1' in completions

def test_hidden_command_hides_aliases():
    @click.group()
    def cli(): pass
    cli.add_command(click.Command('target', callback=lambda: None, hidden=True), aliases=['hidden_alias'])
    runner = CliRunner()
    result = runner.invoke(cli, ['--help'])
    assert 'hidden_alias' not in result.output
    ctx = click.Context(cli)
    completions = [c.value for c in cli.shell_complete(ctx, 'hidden')]
    assert 'hidden_alias' not in completions

def test_context_invoked_subcommand():
    invoked = []
    @click.group()
    @click.pass_context
    def cli(ctx):
        invoked.append(ctx.invoked_subcommand)
    @cli.command(aliases=['alt'])
    def target(): pass
    runner = CliRunner()
    runner.invoke(cli, ['alt'])
    assert invoked == ['alt']

def test_command_constructor_aliases():
    cmd = click.Command('target', callback=lambda: None, aliases=['a1'])
    assert cmd.aliases == ['a1']

def test_multiple_aliases():
    @click.group()
    def cli(): pass
    @cli.command(aliases=['a1', 'a2'])
    def target(): click.echo('ok')
    runner = CliRunner()
    assert runner.invoke(cli, ['a1']).output == 'ok\n'
    assert runner.invoke(cli, ['a2']).output == 'ok\n'

def test_get_command_resolution():
    @click.group()
    def cli(): pass
    cmd = click.Command('target', callback=lambda: None)
    cli.add_command(cmd, aliases=['alias'])
    ctx = click.Context(cli)
    assert cli.get_command(ctx, 'alias') is cmd
    assert cli.get_command(ctx, 'target') is cmd
