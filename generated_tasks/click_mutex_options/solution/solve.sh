#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn << 'PATCH_EOF'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..48dec58 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1397,10 +1397,42 @@ class Command:
         ctx._opt_prefixes.update(parser._opt_prefixes)
         return args
 
+    def _validate_constraints(self, ctx: Context) -> None:
+        from .exceptions import UsageError
+
+        def is_active(p: Option) -> bool:
+            source = ctx.get_parameter_source(p.name)
+            if source is None or source == ParameterSource.DEFAULT:
+                return False
+            if p.is_flag and p.default is False and ctx.params.get(p.name) is False:
+                return False
+            return True
+
+        for param in self.get_params(ctx):
+            if not isinstance(param, Option):
+                continue
+
+            if is_active(param):
+                if param.requires:
+                    for req in param.requires:
+                        found = False
+                        for p in self.get_params(ctx):
+                            if (p.name == req or req in p.opts or req in p.secondary_opts) and is_active(p):
+                                found = True
+                                break
+                        if not found:
+                            raise UsageError(f"Option {param.name!r} requires {req!r}")
+
+            if param.mutex_group and is_active(param):
+                for other in self.get_params(ctx):
+                    if other is not param and other.mutex_group == param.mutex_group and is_active(other):
+                        raise UsageError(f"Options {param.name!r} and {other.name!r} are mutually exclusive")
+
     def invoke(self, ctx: Context) -> t.Any:
         """Given a context, this invokes the attached callback (if it exists)
         in the right way.
         """
+        self._validate_constraints(ctx)
         if self.deprecated:
             message = _(
                 "DeprecationWarning: The command {name!r} is deprecated.{extra_message}"
@@ -2999,8 +3031,12 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        mutex_group: str | None = None,
+        requires: cabc.Sequence[str] | None = None,
         **attrs: t.Any,
     ) -> None:
+        self.mutex_group = mutex_group
+        self.requires = requires
         super().__init__(
             param_decls,
             type=type,
PATCH_EOF
