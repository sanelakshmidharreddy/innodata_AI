#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn << 'PATCH_EOF'
diff --git a/src/click/__init__.py b/src/click/__init__.py
index a34ab02..2399bb3 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -54,6 +54,7 @@ from .termui import secho as secho
 from .termui import style as style
 from .termui import unstyle as unstyle
 from .types import BOOL as BOOL
+from .types import ByteSize as ByteSize
 from .types import Choice as Choice
 from .types import DateTime as DateTime
 from .types import File as File
diff --git a/src/click/types.py b/src/click/types.py
index b6e98a9..7c58055 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -885,6 +885,95 @@ class BoolParamType(ParamType[bool]):
         return "BOOL"
 
 
+class ByteSize(ParamType[int]):
+    name = "bytesize"
+
+    def __init__(
+        self, 
+        min_bytes: int | None = None, 
+        max_bytes: int | None = None, 
+        binary: bool = False
+    ) -> None:
+        if min_bytes is not None and min_bytes < 0:
+            raise ValueError("min_bytes must be >= 0")
+        if max_bytes is not None and max_bytes < 0:
+            raise ValueError("max_bytes must be >= 0")
+        if min_bytes is not None and max_bytes is not None and min_bytes > max_bytes:
+            raise ValueError("min_bytes must be <= max_bytes")
+
+        self.min_bytes = min_bytes
+        self.max_bytes = max_bytes
+        self.binary = binary
+
+    def convert(
+        self, value: t.Any, param: Parameter | None, ctx: Context | None
+    ) -> int:
+        import re
+
+        if isinstance(value, bool):
+            self.fail(_("Bool is not a valid integer."), param, ctx)
+
+        if isinstance(value, int):
+            return self._check_range(value, param, ctx)
+
+        if not isinstance(value, str):
+            self.fail(_("{value!r} is not a valid byte size.").format(value=value), param, ctx)
+
+        match = re.match(r"^\s*([0-9.]+)\s*([a-zA-Z]*)\s*$", value)
+        if not match:
+            self.fail(_("{value!r} is not a valid byte size.").format(value=value), param, ctx)
+
+        num_str, unit_str = match.groups()
+        try:
+            num = float(num_str)
+        except ValueError:
+            self.fail(_("{value!r} is not a valid number.").format(value=num_str), param, ctx)
+
+        if not t.cast(bool, __import__("math").isfinite(num)) or num < 0:
+            self.fail(_("{value!r} is not a valid byte size.").format(value=value), param, ctx)
+
+        unit_str = unit_str.upper()
+        base = 1024 if self.binary else 1000
+
+        units = {
+            "": 1,
+            "B": 1,
+            "K": base, "KB": base, "KIB": 1024,
+            "M": base**2, "MB": base**2, "MIB": 1024**2,
+            "G": base**3, "GB": base**3, "GIB": 1024**3,
+            "T": base**4, "TB": base**4, "TIB": 1024**4,
+            "P": base**5, "PB": base**5, "PIB": 1024**5,
+        }
+
+        if unit_str not in units:
+            self.fail(_("Unknown unit {unit!r}.").format(unit=unit_str), param, ctx)
+
+        bytes_val = int(round(num * units[unit_str]))
+        return self._check_range(bytes_val, param, ctx)
+
+    def _check_range(self, value: int, param: Parameter | None, ctx: Context | None) -> int:
+        if self.min_bytes is not None and value < self.min_bytes:
+            self.fail(_("{value} is smaller than the minimum valid value {min}.").format(
+                value=value, min=self.min_bytes
+            ), param, ctx)
+        if self.max_bytes is not None and value > self.max_bytes:
+            self.fail(_("{value} is larger than the maximum valid value {max}.").format(
+                value=value, max=self.max_bytes
+            ), param, ctx)
+        return value
+
+    def get_metavar(self, param: Parameter, ctx: Context) -> str:
+        return "BYTESIZE"
+
+    def to_info_dict(self) -> ParamTypeInfoDict:
+        info = super().to_info_dict()
+        info.update({"min_bytes": self.min_bytes, "max_bytes": self.max_bytes, "binary": self.binary})
+        return info
+
+    def __repr__(self) -> str:
+        return f"ByteSize(min={self.min_bytes}, max={self.max_bytes}, binary={self.binary})"
+
+
 class UUIDParameterType(ParamType[uuid.UUID]):
     name = "uuid"
 
@@ -1429,6 +1518,9 @@ BOOL: t.Final[BoolParamType] = BoolParamType()
 #: A UUID parameter.
 UUID: t.Final[UUIDParameterType] = UUIDParameterType()
 
+#: A byte size parameter.
+BYTESIZE: t.Final[ByteSize] = ByteSize()
+
 
 class OptionHelpExtra(t.TypedDict, total=False):
     envvars: tuple[str, ...]
PATCH_EOF
