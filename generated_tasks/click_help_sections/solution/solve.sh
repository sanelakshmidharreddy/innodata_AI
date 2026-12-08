#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn << 'PATCH_EOF'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..5a7b930 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1295,15 +1295,22 @@ class Command:
 
     def format_options(self, ctx: Context, formatter: HelpFormatter) -> None:
         """Writes all the options into the formatter if they exist."""
-        opts = []
+        sections: dict[str | None, list[tuple[str, str]]] = {}
+
         for param in self.get_params(ctx):
             rv = param.get_help_record(ctx)
+
             if rv is not None and not isinstance(param, Argument):
-                opts.append(rv)
+                section = getattr(param, "help_section", None)
+                sections.setdefault(section, []).append(rv)
 
-        if opts:
-            with formatter.section(_("Options")):
-                formatter.write_dl(opts)
+        for section, opts in sections.items():
+            if section is None:
+                with formatter.section(_("Options")):
+                    formatter.write_dl(opts)
+            else:
+                with formatter.section(section):
+                    formatter.write_dl(opts)
 
     def format_arguments(self, ctx: Context, formatter: HelpFormatter) -> None:
         """Writes all arguments into the formatter, if at least one is documented.
@@ -2999,6 +3006,7 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        help_section: str | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3009,6 +3017,7 @@ class Option(Parameter):
             help=help,
             **attrs,
         )
+        self.help_section = help_section
 
         # Phase 1: prompt-related attributes. ``_infer_flag_kind`` reads ``self.prompt``
         # and ``self.prompt_required`` so this must run first.
@@ -3216,6 +3225,7 @@ class Option(Parameter):
             flag_value=self.flag_activation_value,
             count=self.count,
             hidden=self.hidden,
+            help_section=self.help_section,
         )
         return info_dict
 
PATCH_EOF
