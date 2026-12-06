#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn << 'PATCH_EOF'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..f3e8778 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1076,6 +1076,8 @@ class Command:
         self.no_args_is_help = no_args_is_help
         self.hidden = hidden
         self.deprecated = deprecated
+        self._before_invoke_hooks: list[t.Callable[[Context], t.Any]] = []
+        self._after_invoke_hooks: list[t.Callable[[Context, t.Any], t.Any]] = []
 
     def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
         return {
@@ -1397,6 +1399,16 @@ class Command:
         ctx._opt_prefixes.update(parser._opt_prefixes)
         return args
 
+    def before_invoke(self, func: F) -> F:
+        """Registers a function to be called before the command callback."""
+        self._before_invoke_hooks.append(func)
+        return func
+
+    def after_invoke(self, func: F) -> F:
+        """Registers a function to be called after the command callback."""
+        self._after_invoke_hooks.append(func)
+        return func
+
     def invoke(self, ctx: Context) -> t.Any:
         """Given a context, this invokes the attached callback (if it exists)
         in the right way.
@@ -1410,8 +1422,21 @@ class Command:
             )
             echo(style(message, fg="red"), err=True)
 
+        for hook in self._before_invoke_hooks:
+            hook(ctx)
+
+        rv = None
+
         if self.callback is not None:
-            return ctx.invoke(self.callback, **ctx.params)
+            rv = ctx.invoke(self.callback, **ctx.params)
+
+        for hook in self._after_invoke_hooks:
+            new_rv = hook(ctx, rv)
+
+            if new_rv is not None:
+                rv = new_rv
+
+        return rv
 
     def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]:
         """Return a list of completions for the incomplete value. Looks
PATCH_EOF
