<!-- harbor-canary-300aa375-6e39-41a6-a917-5d8274ba7e3b -->

# Feature: ByteSize ParamType for Click

Implement a new `click.ByteSize` parameter type in `src/click/types.py` and export it in `src/click/__init__.py`. This type converts human-readable byte strings (e.g., '1.5GB', '2MiB') into integer byte counts, supporting both SI (decimal) and IEC (binary) units, with optional range validation.

### Public API
- `class click.ByteSize(ParamType)`
- `ByteSize(min_bytes: int | None = None, max_bytes: int | None = None, binary: bool = False)`
- `ByteSize.convert(value, param, ctx) -> int`
- Exported as `click.ByteSize` in `click/__init__.py` and `click/types.py`.

### Behavioral Specification
1. **Parsing Logic**:
   - Support integer or decimal float mantissas (e.g., '512', '1.5').
   - Support optional whitespace between the number and the unit (e.g., '10 MB').
   - Case-insensitive unit matching (e.g., 'kb', 'KiB', 'GB').
   - **Units (binary=False)**:
     - SI Units (Powers of 1000): KB, MB, GB, TB, PB.
     - IEC Units (Powers of 1024): KiB, MiB, GiB, TiB, PiB.
     - Shorthand (Powers of 1000): K, M, G, T, P.
   - **Units (binary=True)**:
     - All units (SI, IEC, and Shorthand) are treated as powers of 1024.
   - **Rounding**: Fractional results must be converted to integers using `int(round(value))`.

2. **Validation**:
   - `__init__` must raise `ValueError` if `min_bytes < 0`, `max_bytes < 0`, or `min_bytes > max_bytes`.
   - `convert` must call `self.fail(...)` for:
     - Negative inputs (e.g., '-5KB').
     - Empty or whitespace-only strings.
     - Non-finite numbers (NaN/Inf).
     - Unknown units (e.g., '10XB').
     - Values outside the `[min_bytes, max_bytes]` inclusive range.
   - If the input is already an `int`, validate it against bounds and non-negativity (reject `bool`).

3. **Integration**:
   - Implement `to_info_dict` and `get_metavar` (returning "BYTESIZE") for compatibility with Click's help system.
   - Ensure zero Python warnings are emitted (Click enforces `filterwarnings = ['error']`).

### Acceptance Criteria
- `click.ByteSize` is available and correctly parses '1KB' as 1000 and '1KiB' as 1024 by default.
- When `binary=True`, '1KB' is parsed as 1024.
- Range validation correctly enforces `min_bytes` and `max_bytes`.
- All existing Click tests pass.
