import pytest
from click import Command, Group, Context, ClickException, testing

@pytest.fixture
def runner():
    return testing.CliRunner()

def test_before_invoke_registration_and_execution():
    cmd = Command("test", callback=lambda: "done")
    called = []
    cmd.before_invoke(lambda ctx: called.append(True))
    result = cmd.invoke(Context(cmd))
    assert called == [True]
    assert result == "done"

def test_after_invoke_registration_and_execution():
    cmd = Command("test", callback=lambda: "done")
    called = []
    cmd.after_invoke(lambda ctx, res: called.append(res))
    result = cmd.invoke(Context(cmd))
    assert called == ["done"]
    assert result == "done"

def test_before_invoke_fifo_order():
    cmd = Command("test", callback=lambda: None)
    order = []
    cmd.before_invoke(lambda ctx: order.append(1))
    cmd.before_invoke(lambda ctx: order.append(2))
    cmd.invoke(Context(cmd))
    assert order == [1, 2]

def test_after_invoke_fifo_order():
    cmd = Command("test", callback=lambda: "base")
    cmd.after_invoke(lambda ctx, res: res + "-1")
    cmd.after_invoke(lambda ctx, res: res + "-2")
    result = cmd.invoke(Context(cmd))
    assert result == "base-1-2"

def test_after_invoke_result_transformation():
    cmd = Command("test", callback=lambda: 10)
    cmd.after_invoke(lambda ctx, res: res * 2)
    result = cmd.invoke(Context(cmd))
    assert result == 20

def test_after_invoke_no_transformation_on_none():
    cmd = Command("test", callback=lambda: 10)
    cmd.after_invoke(lambda ctx, res: None)
    result = cmd.invoke(Context(cmd))
    assert result == 10

def test_after_invoke_skipped_on_exception():
    cmd = Command("test", callback=lambda: exec("raise ValueError('fail')"))
    called = []
    cmd.after_invoke(lambda ctx, res: called.append(True))
    with pytest.raises(ValueError):
        cmd.invoke(Context(cmd))
    assert called == []

def test_before_invoke_context_access():
    cmd = Command("test", callback=lambda: None)
    ctx_info = []
    cmd.before_invoke(lambda ctx: ctx_info.append(ctx.info_name))
    cmd.invoke(Context(cmd, info_name="mycmd"))
    assert ctx_info == ["mycmd"]

def test_after_invoke_context_access():
    cmd = Command("test", callback=lambda: "val")
    ctx_info = []
    cmd.after_invoke(lambda ctx, res: ctx_info.append(ctx.info_name))
    cmd.invoke(Context(cmd, info_name="mycmd"))
    assert ctx_info == ["mycmd"]

def test_group_hooks_execution():
    group = Group("grp", callback=lambda: "group", invoke_without_command=True)
    called = []
    group.before_invoke(lambda ctx: called.append("before"))
    group.after_invoke(lambda ctx, res: called.append("after"))
    group.invoke(Context(group))
    assert called == ["before", "after"]

def test_before_invoke_decorator_syntax():
    cmd = Command("test", callback=lambda: "ok")
    @cmd.before_invoke
    def hook(ctx):
        ctx.obj = "injected"
    ctx = Context(cmd)
    cmd.invoke(ctx)
    assert ctx.obj == "injected"

def test_after_invoke_decorator_syntax():
    cmd = Command("test", callback=lambda: 5)
    @cmd.after_invoke
    def hook(ctx, res):
        return res + 5
    result = cmd.invoke(Context(cmd))
    assert result == 10

def test_hooks_interaction_with_standalone_mode_false(runner):
    cmd = Command("test", callback=lambda: "final")
    cmd.after_invoke(lambda ctx, res: "transformed")
    result = runner.invoke(cmd, standalone_mode=False)
    assert result.return_value == "transformed"
