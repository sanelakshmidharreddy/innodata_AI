#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn << 'PATCH_EOF'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..79fcc2e 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1047,7 +1047,9 @@ class Command:
         no_args_is_help: bool = False,
         hidden: bool = False,
         deprecated: bool | str = False,
+        aliases: cabc.Sequence[str] | None = None,
     ) -> None:
+        self.aliases = list(aliases) if aliases else []
         #: the name the command thinks it has.  Upon registering a command
         #: on a :class:`Group` the group will default the command name
         #: with this information.  You should instead use the
@@ -1800,13 +1802,28 @@ class Group(Command):
         info_dict.update(commands=commands, chain=self.chain)
         return info_dict
 
-    def add_command(self, cmd: Command, name: str | None = None) -> None:
+    def add_command(
+        self, cmd: Command, name: str | None = None, *, aliases: cabc.Sequence[str] | None = None
+    ) -> None:
         """Registers another :class:`Command` with this group.  If the name
         is not provided, the name of the command is used.
         """
         name = name or cmd.name
         if name is None:
             raise TypeError("Command has no name.")
+
+        if aliases is not None:
+            cmd.aliases = list(aliases)
+
+        for alias in [name] + cmd.aliases:
+            if not alias or alias.isspace():
+                raise ValueError(f"Command alias {alias!r} cannot be empty.")
+            if alias in self.commands:
+                raise ValueError(f"Command {alias!r} is already defined.")
+            for existing_cmd in self.commands.values():
+                if alias in existing_cmd.aliases:
+                    raise ValueError(f"Command {alias!r} is already defined.")
+
         _check_nested_chain(self, name, cmd, register=True)
         self.commands[name] = cmd
 
@@ -1960,7 +1977,14 @@ class Group(Command):
         """Given a context and a command name, this returns a :class:`Command`
         object if it exists or returns ``None``.
         """
-        return self.commands.get(cmd_name)
+        if cmd_name in self.commands:
+            return self.commands[cmd_name]
+
+        for cmd in self.commands.values():
+            if cmd_name in cmd.aliases:
+                return cmd
+
+        return None
 
     def list_commands(self, ctx: Context) -> list[str]:
         """Returns a list of subcommand names in the order they should appear."""
@@ -1997,6 +2021,8 @@ class Group(Command):
             rows = []
             for subcommand, cmd in commands:
                 help = cmd.get_short_help_str(limit)
+                if cmd.aliases:
+                    subcommand = f"{subcommand} ({', '.join(cmd.aliases)})"
                 rows.append((subcommand, help))
 
             if rows:
@@ -2123,10 +2149,14 @@ class Group(Command):
         """
         from click.shell_completion import CompletionItem
 
-        results = [
-            CompletionItem(name, help=command.get_short_help_str())
-            for name, command in _complete_visible_commands(ctx, incomplete)
-        ]
+        results = []
+        for name, command in _complete_visible_commands(ctx, ""):
+            if name.startswith(incomplete):
+                results.append(CompletionItem(name, help=command.get_short_help_str()))
+            for alias in command.aliases:
+                if alias.startswith(incomplete):
+                    results.append(CompletionItem(alias, help=command.get_short_help_str()))
+
         results.extend(super().shell_complete(ctx, incomplete))
         return results
 
PATCH_EOF
