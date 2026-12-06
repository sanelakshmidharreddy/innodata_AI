import pytest
import click
from click.testing import CliRunner

def test_bytesize_basic_parsing():
    """Test basic parsing of SI and IEC units with default settings."""
    bs = click.ByteSize()
    # SI Units (1000)
    assert bs.convert("1KB", None, None) == 1000
    assert bs.convert("1.5MB", None, None) == 1500000
    assert bs.convert("1 GB", None, None) == 1000000000
    # IEC Units (1024)
    assert bs.convert("1KiB", None, None) == 1024
    assert bs.convert("1.5MiB", None, None) == 1572864
    # Shorthand (1000)
    assert bs.convert("1K", None, None) == 1000
    assert bs.convert("1M", None, None) == 1000000

def test_bytesize_binary_mode():
    """Test that binary=True treats all units as powers of 1024."""
    bs = click.ByteSize(binary=True)
    # SI units become 1024
    assert bs.convert("1KB", None, None) == 1024
    assert bs.convert("1MB", None, None) == 1024 * 1024
    # Shorthand becomes 1024
    assert bs.convert("1K", None, None) == 1024
    assert bs.convert("1M", None, None) == 1048576
    # IEC remains 1024
    assert bs.convert("1KiB", None, None) == 1024

def test_bytesize_rounding():
    """Test that fractional results are rounded to the nearest integer."""
    bs = click.ByteSize()
    # 1.234 KB = 1234 bytes
    assert bs.convert("1.234KB", None, None) == 1234
    # 1.2345 KB = 1234.5 -> 1234 or 1235 depending on round() behavior (usually 1234 in Python 3 for .5 to even, but spec says int(round(value)))
    # round(1234.5) is 1234, round(1235.5) is 1236 in Python 3. 
    # Let's use a value that clearly rounds up.
    assert bs.convert("1.2346KB", None, None) == 1235

def test_bytesize_init_validation():
    """Test that __init__ validates min/max bounds logic."""
    with pytest.raises(ValueError):
        click.ByteSize(min_bytes=-1)
    with pytest.raises(ValueError):
        click.ByteSize(max_bytes=-10)
    with pytest.raises(ValueError):
        click.ByteSize(min_bytes=100, max_bytes=50)
    # Valid
    click.ByteSize(min_bytes=50, max_bytes=100)

def test_bytesize_range_validation():
    """Test that convert fails when values are outside [min, max]."""
    bs = click.ByteSize(min_bytes=1000, max_bytes=2000)
    # Boundary inclusive
    assert bs.convert("1KB", None, None) == 1000
    assert bs.convert("2KB", None, None) == 2000
    
    with pytest.raises(click.BadParameter, match="is smaller than the minimum valid value 1000"):
        bs.convert("999", None, None)
    with pytest.raises(click.BadParameter, match="is larger than the maximum valid value 2000"):
        bs.convert("2001", None, None)

def test_bytesize_invalid_inputs():
    """Test rejection of negative, empty, non-finite, or unknown units."""
    bs = click.ByteSize()
    
    with pytest.raises(click.BadParameter):
        bs.convert("-5KB", None, None)
    with pytest.raises(click.BadParameter):
        bs.convert("   ", None, None)
    with pytest.raises(click.BadParameter):
        bs.convert("10XB", None, None)
    with pytest.raises(click.BadParameter):
        bs.convert("NaN", None, None)
    with pytest.raises(click.BadParameter):
        bs.convert("inf", None, None)

def test_bytesize_integer_input():
    """Test that raw integers are accepted and validated, but not booleans."""
    bs = click.ByteSize(min_bytes=10)
    assert bs.convert(15, None, None) == 15
    
    with pytest.raises(click.BadParameter):
        bs.convert(5, None, None)  # Below min
    
    with pytest.raises(click.BadParameter):
        bs.convert(True, None, None) # Booleans rejected

def test_bytesize_cli_integration():
    """Test ByteSize within a Click command using CliRunner."""
    @click.command()
    @click.option("--size", type=click.ByteSize())
    def run(size):
        click.echo(f"Size: {size}")

    runner = CliRunner()
    result = runner.invoke(run, ["--size", "1.5GiB"])
    assert result.exit_code == 0
    assert "Size: 1610612736" in result.output

def test_bytesize_help_metavar():
    """Test that the metavar is correctly displayed as BYTESIZE."""
    @click.command()
    @click.option("--size", type=click.ByteSize())
    def run(size):
        pass

    runner = CliRunner()
    result = runner.invoke(run, ["--help"])
    assert "--size BYTESIZE" in result.output

def test_bytesize_to_info_dict():
    """Test that to_info_dict returns expected metadata for Click introspection."""
    bs = click.ByteSize(min_bytes=10, max_bytes=100, binary=True)
    info = bs.to_info_dict()
    assert info["name"] == "bytesize"
    assert info["min_bytes"] == 10
    assert info["max_bytes"] == 100
    assert info["binary"] is True

def test_bytesize_case_insensitivity():
    """Test that units are case-insensitive."""
    bs = click.ByteSize()
    assert bs.convert("1kb", None, None) == 1000
    assert bs.convert("1kib", None, None) == 1024
    assert bs.convert("1Gb", None, None) == 1000000000

def test_bytesize_large_units():
    """Test PB and PiB units."""
    bs = click.ByteSize()
    # 1 PB = 10^15
    assert bs.convert("1PB", None, None) == 1000000000000000
    # 1 PiB = 2^50
    assert bs.convert("1PiB", None, None) == 1125899906842624
