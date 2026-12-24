#!/usr/bin/env python3
"""Architecture gate: each rule is proven with a synthetic source tree."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

BOOK_ROOT = _fixture.BOOK_ROOT

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class ShapeDuplicateTest(unittest.TestCase):
    """SEARCH/SHAPE: one regex, one home — and an unreadable file is skipped, not fatal."""

    @classmethod
    def setUpClass(cls):
        cls.mod = _fixture.load_module(BOOK_ROOT, "check_architecture")

    def write(self, root: str, name: str, body: str) -> str:
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_the_same_regex_in_two_files_is_reported(self):
        with tempfile.TemporaryDirectory() as root:
            first = self.write(root, "a.py", "import re\nP = re.compile(r'x+')\n")
            second = self.write(root, "b.py", "import re\nQ = re.compile(r'x+')\n")
            with mock.patch.object(self.mod._config, "BOOK_ROOT", root):
                problems = self.mod.duplicate_patterns([first, second])
        self.assertTrue(any("SHAPE" in problem for problem in problems), problems)

    def test_an_unreadable_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as root:
            missing = os.path.join(root, "gone.py")
            with mock.patch.object(self.mod._config, "BOOK_ROOT", root):
                self.assertEqual(self.mod.duplicate_patterns([missing]), [])


class DerivedIdentifierTest(unittest.TestCase):
    """A variable named after the analysed repository is coupling, whatever its suffix."""

    @classmethod
    def setUpClass(cls):
        cls.mod = _fixture.load_module(BOOK_ROOT, "check_architecture")

    def problems(self, body: str) -> list[str]:
        with mock.patch.object(self.mod, "source_names", return_value=("h2",)):
            return self.mod.derived_identifier_problems("src/x.py", body)

    def test_a_snake_case_derivative_is_reported(self):
        self.assertTrue(self.problems("h2_version = '1'\n"))

    def test_a_camel_case_derivative_is_reported(self):
        self.assertTrue(self.problems("h2Version = '1'\n"))

    def test_a_heading_pattern_is_not_evidence(self):
        # `H2_RE` is heading-level 2, not the database: an upper-case suffix alone
        # cannot tell them apart, so it is left to the vocabulary list
        self.assertEqual(self.problems("H2_RE = re.compile('^## ')\n"), [])

    def test_an_unreadable_source_configuration_yields_no_names(self):
        with mock.patch.object(
            self.mod._config, "source_roots", side_effect=self.mod._config.ConfigError("x")
        ):
            self.assertEqual(self.mod.source_names(), ())

    def test_a_root_path_relative_to_the_parent_names_its_directory(self):
        with mock.patch.object(
            self.mod._config,
            "source_roots",
            return_value=[{"label": "main", "path": "../lib/src"}, {"label": "x", "path": "src"}],
        ):
            self.assertEqual(self.mod.source_names(), ("lib",))

    def test_an_absolute_root_outside_the_tree_names_its_leaf_directory(self):
        with tempfile.TemporaryDirectory() as tree:
            current = mock.Mock()
            current.tree_root = tree
            current.srcref_dir.return_value = os.path.join(tree, "data", "srcref")
            with (
                mock.patch.object(
                    self.mod._config,
                    "source_roots",
                    return_value=[{"label": "main", "path": "/work/trees/h2db"}],
                ),
                mock.patch.object(self.mod._config, "current", return_value=current),
            ):
                self.assertEqual(self.mod.source_names(), ("h2db",))

    def test_a_maven_layout_root_resolves_past_generic_layout_directories(self):
        with tempfile.TemporaryDirectory() as tree:
            current = mock.Mock()
            current.tree_root = tree
            current.srcref_dir.return_value = os.path.join(tree, "data", "srcref")
            for path in ("/work/h2/src/main", "/work/h2/src/main/java"):
                with (
                    mock.patch.object(
                        self.mod._config,
                        "source_roots",
                        return_value=[{"label": "main", "path": path}],
                    ),
                    mock.patch.object(self.mod._config, "current", return_value=current),
                ):
                    self.assertEqual(self.mod.source_names(), ("h2",), path)

    def test_a_cloned_srcref_root_names_the_repository_not_the_clone_directory(self):
        with tempfile.TemporaryDirectory() as tree:
            current = mock.Mock()
            current.tree_root = tree
            current.srcref_dir.return_value = os.path.join(tree, "data", "srcref")
            with (
                mock.patch.object(
                    self.mod._config,
                    "source_roots",
                    return_value=[{"label": "main", "path": "data/srcref/owner__repo"}],
                ),
                mock.patch.object(self.mod._config, "current", return_value=current),
            ):
                self.assertEqual(self.mod.source_names(), ("repo",))

    def test_a_generic_src_prefix_does_not_become_a_tree_name(self):
        with (
            mock.patch.object(
                self.mod._config,
                "source_roots",
                return_value=[{"label": "main", "path": "src/python"}],
            ),
            mock.patch.object(self.mod, "_is_self_source", return_value=False),
        ):
            self.assertEqual(self.mod.source_names(), ())
        with mock.patch.object(self.mod, "source_names", return_value=("src",)):
            self.assertEqual(
                self.mod.derived_identifier_problems("lib/x.py", "src_start = 1\n"), []
            )

    def test_a_source_tree_inside_this_checkout_is_a_self_reference(self):
        with (
            mock.patch.object(
                self.mod._config,
                "source_roots",
                return_value=[{"label": "main", "path": "src/python"}],
            ),
            mock.patch.object(self.mod, "_is_self_source", return_value=True),
        ):
            self.assertEqual(self.mod.source_names(), ())

    def test_a_mixed_tree_is_not_a_self_tree(self):
        roots = [{"label": "self", "path": "src/python"}, {"label": "ext", "path": "../ext"}]
        with (
            mock.patch.object(self.mod._config, "source_roots", return_value=roots),
            mock.patch.object(self.mod, "_is_self_source", side_effect=[True, False]),
        ):
            self.assertFalse(self.mod._self_source_tree())
        with (
            mock.patch.object(self.mod._config, "source_roots", return_value=roots),
            mock.patch.object(self.mod, "_is_self_source", side_effect=[True, True]),
        ):
            self.assertTrue(self.mod._self_source_tree())

    def test_the_checker_does_not_flag_itself(self):
        source = "h2_version is a shape this rule quotes"
        with mock.patch.object(self.mod, "source_names", return_value=("h2",)):
            self.assertEqual(
                self.mod.derived_identifier_problems("src/audit/check_architecture.py", source),
                [],
            )


class SourceFileNameTest(unittest.TestCase):
    """SOURCEFILE: the toolchain's own prose may not name the tree it analyses."""

    @classmethod
    def setUpClass(cls):
        cls.mod = _fixture.load_module(BOOK_ROOT, "check_architecture")

    def problems(self, rel: str, body: str, suffixes: tuple[str, ...] = (".java",)) -> list[str]:
        with (
            mock.patch.object(self.mod, "source_suffixes", return_value=suffixes),
            mock.patch.object(self.mod, "_self_source_tree", return_value=False),
        ):
            return self.mod.source_file_problems(rel, body)

    def test_a_comment_naming_a_source_file_is_reported(self):
        found = self.problems("audit/x.py", '"""d"""\n# 见 Widget.java:12\n')
        self.assertEqual(len(found), 1)
        self.assertIn("Widget.java", found[0])

    def test_a_docstring_naming_one_is_reported_too(self):
        found = self.problems("lib/x.py", '"""Reads Widget.java, one line at a time."""\n')
        self.assertEqual(len(found), 1)
        self.assertIn(":1", found[0])

    def test_an_adapter_may_name_the_file_it_reads(self):
        self.assertEqual(
            self.problems("ingest/languages/java.py", '"""Reads Widget.java."""\n'), []
        )

    def test_a_suffix_the_book_does_not_declare_is_ignored(self):
        self.assertEqual(self.problems("lib/x.py", '"""d"""\n# 见 Widget.rs:12\n'), [])
        self.assertEqual(len(self.problems("lib/x.py", '"""d"""\n# 见 lib.rs:12\n', (".rs",))), 1)

    def test_a_name_that_resolves_inside_the_toolchain_is_not_the_tree(self):
        with mock.patch.object(self.mod, "toolchain_files", return_value=frozenset({"layout.py"})):
            self.assertEqual(
                self.problems("lib/x.py", '"""d"""\n# 见 lib/layout.py\n', (".py",)), []
            )
            self.assertEqual(
                len(self.problems("lib/x.py", '"""d"""\n# 见 lib/gadget.py\n', (".py",))), 1
            )

    def test_a_book_that_declares_no_language_forbids_nothing(self):
        self.assertEqual(self.problems("lib/x.py", '"""d"""\n# 见 Widget.java\n', ()), [])

    def test_a_dotted_toolchain_module_is_not_the_analysed_tree(self):
        with mock.patch.object(
            self.mod, "toolchain_files", return_value=frozenset({"longform_rounds.py"})
        ):
            self.assertEqual(
                self.problems("core/x.py", '"""d"""\n# see core.longform_rounds.py\n', (".py",)),
                [],
            )

    def test_a_self_tree_placeholder_is_not_a_source_file_claim(self):
        with (
            mock.patch.object(self.mod, "source_suffixes", return_value=(".py",)),
            mock.patch.object(self.mod, "_self_source_tree", return_value=True),
        ):
            self.assertEqual(
                self.mod.source_file_problems("audit/x.py", '"""`src/python/audit/x.py`."""\n'),
                [],
            )


class ToolchainOwnFilesTest(unittest.TestCase):
    """SOURCEFILE: the exempt names are this checkout's files, not this checkout's modules.

    The toolchain's tests and hook scripts are its own files as much as its modules are,
    and a book may analyse the language they are written in. Asked through the book rather
    than through a patched helper, because the exemption is built from the module's own
    location and has to answer under any `[sources]`.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        # the fixture book's last table is `[sources]`, so these keys land in it
        with open(
            os.path.join(self.root, "data", "book", "book.toml"), "a", encoding="utf-8"
        ) as handle:
            handle.write('languages = ["python"]\nsuffixes = {python = ".py"}\n')
        previous = __import__("lib._config", fromlist=["current"]).current()
        self.addCleanup(lambda: __import__("lib._config", fromlist=["reset"]).reset(previous))
        _fixture.refresh_config(self.root)
        self.mod = _fixture.load_module(self.root, "check_architecture")

    def test_a_file_that_lives_only_under_the_tests_is_the_toolchains_own(self):
        self.assertEqual(self.mod.source_suffixes(), (".py",))
        self.assertEqual(
            self.mod.source_file_problems("lib/x.py", '"""d"""\n# 见 src/test/_isolation.py\n'), []
        )

    def test_a_name_this_checkout_does_not_hold_is_still_reported(self):
        found = self.mod.source_file_problems("lib/x.py", '"""d"""\n# 见 Widget.py:12\n')
        self.assertEqual(len(found), 1)
        self.assertIn("Widget.py", found[0])


class ArchitectureRulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book_root = _fixture.BOOK_ROOT
        self.mod = _fixture.load_module(self.book_root, "check_architecture")

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.tmp.name, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return path

    def problems(self, rel: str, body: str) -> list[str]:
        path = self.write(rel, body)
        return self.mod.check(path, self.tmp.name)

    def assert_rule(self, rel: str, body: str, needle: str) -> None:
        found = self.problems(rel, body)
        self.assertTrue(any(needle in p for p in found), f"{needle!r} not in {found}")

    # -- book identity ----------------------------------------------------
    def test_book_identity_literal_is_reported_by_the_vocabulary_rule(self):
        """The identity strings live in the book's vocabulary; one rule covers them."""
        with mock.patch.object(
            self.mod._bookdecl, "book_vocabulary", return_value=("h2-source-code-analysis",)
        ):
            problems = self.mod._book_literal_problems(
                "render/x.py", "x", 'MERGED = "h2-source-code-analysis.md"'
            )
        self.assertEqual(len(problems), 1)
        self.assertIn("h2-source-code-analysis", problems[0])

    def test_a_generic_name_passes(self):
        with mock.patch.object(
            self.mod._bookdecl, "book_vocabulary", return_value=("h2-source-code-analysis",)
        ):
            self.assertEqual(
                self.mod._book_literal_problems("render/y.py", "y", "MERGED = _config.MERGED_NAME"),
                [],
            )

    # -- adapters name no tree ---------------------------------------------
    def test_an_adapter_that_spells_the_package_prefix_is_reported(self):
        """The escaped spelling (`com\\.example`) is what the plain vocabulary match cannot see."""
        body = '"""d"""\nPATTERN = r"^\\s*import\\s+(?:static\\s+)?(com\\.example\\.[\\w.]+?)"\n'
        with mock.patch.object(self.mod._config, "SOURCES", {"package_prefix": "com.example"}):
            found = self.problems("ingest/languages/java.py", body)
            self.assertTrue(any("adapter names the analysed tree" in p for p in found), found)
            self.assertTrue(any("com.example" in p for p in found), found)
            clean = self.problems("ingest/languages/kotlin.py", '"""d"""\n')
            self.assertEqual([p for p in clean if "adapter names" in p], [])

    def test_the_adapter_rule_reads_the_prefix_from_the_configuration(self):
        body = 'X = "org.h2"\n'
        with mock.patch.object(self.mod._config, "SOURCES", {"package_prefix": "org.example"}):
            self.assertEqual(self.mod._adapter_name_problems("ingest/languages/c.py", body), [])
            self.assertEqual(
                len(
                    self.mod._adapter_name_problems("ingest/languages/c.py", 'X = "org.example"\n')
                ),
                1,
            )

    def test_the_adapter_rule_only_speaks_about_adapters(self):
        with mock.patch.object(self.mod._config, "SOURCES", {"package_prefix": "org.h2"}):
            self.assertEqual(self.mod._adapter_name_problems("render/x.py", 'X = "org.h2"\n'), [])

    # -- dependency matrix ------------------------------------------------
    def test_lib_may_not_import_an_engine(self):
        self.assert_rule("lib/x.py", '"""d"""\nfrom audit import smart\n', "may not import")

    def test_core_may_import_lib_only(self):
        self.write("lib/_config.py", '"""d"""\n')
        self.assertEqual(self.problems("core/x.py", '"""d"""\nfrom lib import _config\n'), [])
        self.assert_rule("core/y.py", '"""d"""\nfrom render import to_html\n', "may not import")

    def test_engine_may_not_import_core(self):
        self.assert_rule("audit/x.py", '"""d"""\nfrom core import actions\n', "may not import")

    def test_channel_may_import_core(self):
        self.write("core/actions.py", '"""d"""\n')
        self.assertEqual(self.problems("app/x.py", '"""d"""\nfrom core import actions\n'), [])

    def test_channel_may_not_import_an_engine(self):
        self.assert_rule("app/x.py", '"""d"""\nfrom render import to_html\n', "channel imports")

    def test_sibling_engines_may_not_import_each_other(self):
        self.assert_rule(
            "audit/x.py", '"""d"""\nfrom manuscript import glossary\n', "may not import"
        )

    # -- channel purity ---------------------------------------------------
    def test_channel_must_not_spawn_processes(self):
        self.assert_rule("app/x.py", '"""d"""\nimport subprocess\n', "subprocess")

    def test_channel_must_not_write_files(self):
        self.assert_rule("app/x.py", '"""d"""\nopen("x", "w")\n', "business logic")

    # -- gates stay read-only --------------------------------------------
    def test_audit_may_not_write_outside_baselines(self):
        self.assert_rule("audit/x.py", '"""d"""\nopen("x", "w")\n', "must not write files")

    def test_audit_writing_a_baseline_is_allowed(self):
        problems = self.problems("audit/x.py", '"""d"""\nbaseline = "b"\nopen("x", "w")\n')
        self.assertEqual([p for p in problems if "must not write" in p], [])

    # -- naming and documentation ----------------------------------------
    def test_every_module_needs_a_docstring(self):
        self.assert_rule("lib/x.py", "import os\n", "missing module docstring")

    def test_stdlib_shadowing_names_are_rejected(self):
        self.assert_rule("audit/json.py", '"""d"""\n', "shadows a stdlib")

    def test_redundant_audit_prefix_is_rejected(self):
        self.assert_rule("audit/check_links.py", '"""d"""\n', "redundant audit/check")

    def test_lib_may_use_an_underscore_prefix(self):
        self.assertEqual(self.problems("lib/_util.py", '"""d"""\n'), [])

    def test_entry_scripts_must_not_be_underscored(self):
        self.assert_rule("audit/_hidden.py", '"""d"""\n', "must not start with an underscore")

    # -- paths ------------------------------------------------------------
    def test_hardcoded_repository_paths_are_rejected(self):
        self.assert_rule(
            "audit/x.py", '"""d"""\nP = "data/manuscript"\n', "hardcodes repository path"
        )

    def test_deriving_the_book_directory_by_name_is_rejected(self):
        self.assert_rule(
            "render/x.py",
            '"""d"""\nimport os\nP = os.path.join(R, "bookwright")\n',
            "derives the book directory by name",
        )

    def test_reading_the_book_root_from_config_passes(self):
        self.assertEqual(
            self.problems(
                "render/y.py", '"""d"""\nfrom lib import _config\nP = _config.BOOK_ROOT\n'
            ),
            [],
        )

    # -- scripts/ naming --------------------------------------------------
    def test_scripts_directory_accepts_check_and_new_prefixes(self):
        for name in (
            "check.sh",
            "check-book.sh",
            "new-book.ps1",
            "launch.sh",
            "bootstrap.ps1",
            "bookctl",
        ):
            with self.subTest(name=name):
                self.write("scripts/" + name, "#!/bin/sh\n")
        self.assertEqual(self.mod.check_scripts(os.path.join(self.tmp.name, "scripts")), [])

    def test_scripts_directory_rejects_other_names(self):
        self.write("scripts/verify.sh", "#!/bin/sh\n")
        self.write("scripts/report.sh", "#!/bin/sh\n")
        problems = self.mod.check_scripts(os.path.join(self.tmp.name, "scripts"))
        self.assertEqual(len(problems), 2)
        self.assertTrue(all("must start with" in p for p in problems))

    def test_scripts_directory_rejects_unknown_file_types(self):
        self.write("scripts/notes.txt", "x\n")
        problems = self.mod.check_scripts(os.path.join(self.tmp.name, "scripts"))
        self.assertTrue(any("unexpected file" in p for p in problems))

    def test_the_real_scripts_directory_follows_the_convention(self):
        self.assertEqual(self.mod.check_scripts(), [])

    # -- the layer enum ---------------------------------------------------
    def test_every_layer_list_in_the_check_derives_from_the_layer_enum(self):
        """Which directories are layers is `lib/_layers.py`'s answer, not this module's.

        The same six names used to be typed here five times, in the LLM policy and in
        the gate-trace regexes; a layer added to one copy left the others behind. The
        identity assertions are the point: a re-typed tuple would only look equal.
        """
        enum = self.mod._layers
        self.assertIs(self.mod.LAYERS, enum.LAYERS)
        self.assertIs(self.mod.CHANNEL_FORBIDDEN_LAYERS, enum.SIBLINGS)
        self.assertIs(self.mod.WIRED_LAYERS, enum.SIBLINGS)
        self.assertEqual(self.mod.CHANNELS, enum.APP)
        self.assertEqual(tuple(sorted(self.mod.DEPENDENCY_MATRIX)), tuple(sorted(enum.ALL)))

    # -- the real tree ----------------------------------------------------
    def test_the_real_toolchain_satisfies_every_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            book_root = _fixture.build_book(tmp)
            code, out = _fixture.run_inproc(book_root, "check_architecture.py")
        self.assertEqual(code, 0, out[-600:])


class ArchitectureRuleCoverageTest(unittest.TestCase):
    """The remaining rule branches and the scripts/ directory failure modes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book_root = _fixture.BOOK_ROOT
        self.mod = _fixture.load_module(self.book_root, "check_architecture")

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.tmp.name, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def problems(self, rel: str, body: str) -> list[str]:
        return self.mod.check(self.write(rel, body), self.tmp.name)

    def test_write_calls_reports_write_text_and_write_modes(self):
        import ast

        tree = ast.parse('_fsutil.write_text(p, "x")\nopen(p, "w")\nopen(p, "r")\n')
        self.mod.write_calls(tree)
        self.assertEqual(self.mod.write_calls(tree), [1, 2])

    def test_an_engine_may_not_depend_on_render(self):
        problems = self.problems("audit/x.py", '"""d"""\nfrom render import to_html\n')
        self.assertTrue(any("must not depend on render" in p for p in problems), problems)

    def test_a_channel_may_not_drive_make_py(self):
        problems = self.problems("app/web.py", '"""d"""\nimport make\n')
        self.assertTrue(any("must not drive make.py" in p for p in problems), problems)

    def test_a_literal_subprocess_timeout_is_reported(self):
        problems = self.problems(
            "audit/x.py", 'import subprocess\n\nsubprocess.run(["ls"], timeout=30)\n'
        )
        self.assertTrue(any("WAIT" in p and "literal" in p for p in problems), problems)

    def test_a_named_timeout_passes(self):
        problems = self.problems(
            "audit/x.py",
            'import subprocess\n\nTIMEOUT = 30\n\nsubprocess.run(["ls"], timeout=TIMEOUT)\n',
        )
        self.assertFalse(any("WAIT" in p for p in problems), problems)

    def test_a_sleep_outside_the_pacing_module_is_reported(self):
        problems = self.problems("audit/x.py", "import time\n\ntime.sleep(5)\n")
        self.assertTrue(any("sleep" in p for p in problems), problems)

    def test_a_scripts_directory_that_cannot_be_listed_is_reported(self):
        directory = os.path.join(self.tmp.name, "scripts")
        os.makedirs(directory, exist_ok=True)
        with mock.patch.object(self.mod.os, "listdir", side_effect=OSError("denied")):
            problems = self.mod.check_scripts(directory)
        self.assertEqual(len(problems), 1)

    def test_a_shared_shape_restated_outside_lib_is_reported(self):
        problems = self.problems(
            "audit/x.py", 'import re\n\nROW = re.compile(r"^\\s*\\|.*\\|\\s*$")\n'
        )
        self.assertTrue(any("SHAPE" in p and "TABLE_ROW_RE" in p for p in problems), problems)

    def test_lib_may_spell_a_shape_it_owns(self):
        problems = self.problems(
            "lib/x.py", 'import re\n\nROW = re.compile(r"^\\s*\\|.*\\|\\s*$")\n'
        )
        self.assertFalse(any("SHAPE" in p for p in problems), problems)

    def test_a_pattern_of_its_own_is_not_a_shared_shape(self):
        problems = self.problems("audit/x.py", 'import re\n\nOWN = re.compile(r"^v(\\d+)")\n')
        self.assertFalse(any("SHAPE" in p for p in problems), problems)

    def test_a_pattern_built_from_parts_is_left_to_the_reader(self):
        problems = self.problems(
            "audit/x.py", 'import re\n\nP = "^v"\nOWN = re.compile(P + "-x")\n'
        )
        self.assertFalse(any("SHAPE" in p for p in problems), problems)

    # -- lazy config ------------------------------------------------------
    def test_a_lib_module_holding_its_own_config_proxy_is_reported(self):
        """A re-spelled proxy is the copy-paste the one home exists to stop."""
        problems = self.problems(
            "lib/_volume.py",
            "class _BookConfig:\n    def __getattr__(self, name):\n"
            "        from lib import _config\n        return getattr(_config, name)\n",
        )
        self.assertTrue(any("LAZYCONFIG" in p and "_BookConfig" in p for p in problems), problems)

    def test_the_lazy_config_home_may_define_the_proxy(self):
        home = os.path.join(_fixture.TOOLS_DIR, "lib", "_lazy.py")
        problems = self.mod.check(home, self.tmp.name)
        self.assertFalse(any("LAZYCONFIG" in p for p in problems), problems)

    def test_a_class_without_getattr_is_not_a_config_proxy(self):
        problems = self.problems(
            "lib/x.py", "class Point:\n    def __init__(self, x):\n        self.x = x\n"
        )
        self.assertFalse(any("LAZYCONFIG" in p for p in problems), problems)

    def test_a_python_file_in_scripts_is_reported_but_a_dotfile_is_ignored(self):
        directory = os.path.join(self.tmp.name, "scripts")
        os.makedirs(directory, exist_ok=True)
        for name in ("helper.py", ".DS_Store"):
            with open(os.path.join(directory, name), "w", encoding="utf-8") as handle:
                handle.write("pass\n")
        problems = self.mod.check_scripts(directory)
        self.assertEqual(len(problems), 1)
        self.assertIn("helper.py", problems[0])


class WiringAuditTest(unittest.TestCase):
    """The rules that judge wiring, proven on injected sources and step tables."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book_root = _fixture.BOOK_ROOT
        self.mod = _fixture.load_module(self.book_root, "check_architecture")

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.tmp.name, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_report_script_without_json_output_is_reported(self):
        problems = self.mod._exit_problems(
            "audit/report.py", "audit", 'parser.add_argument("--verbose")'
        )
        self.assertEqual(problems, ["audit/report.py: report script should support --json"])

    def test_an_unparsable_module_is_skipped_and_a_spawned_script_is_a_wiring(self):
        broken = self.write("src/python/broken.py", "def (:\n")
        spawner = self.write(
            "src/python/runner.py",
            '"""d"""\nimport subprocess\nsubprocess.run(["book", "spawned_tool.py"])\n',
        )
        with mock.patch.object(self.mod.glob, "glob", return_value=[broken, spawner]):
            mentioned = self.mod.referenced_modules()
        self.assertIn("subprocess", mentioned)
        self.assertIn("spawned_tool", mentioned)

    def test_an_unparsable_step_table_yields_no_wiring(self):
        path = self.write("make_broken.py", "STEPS = [\n")
        with mock.patch.object(self.mod, "MAKE_PY", path):
            self.assertEqual(self.mod.declared_steps(), ({}, {}))

    def test_step_entries_that_are_not_name_script_pairs_are_ignored(self):
        path = self.write(
            "make_odd.py",
            'STEPS = [("one",), (name, "x.py"), ("two", "audit/two.py")]\n'
            'GROUPS = {"test": (member, "two")}\n',
        )
        with mock.patch.object(self.mod, "MAKE_PY", path):
            steps, groups = self.mod.declared_steps()
        self.assertEqual(steps, {"two": "audit/two.py"})
        self.assertEqual(groups, {"test": ("two",)})

    def test_an_empty_step_table_skips_the_reachability_check(self):
        self.assertEqual(self.mod.check_wiring({}, {}), [])

    def test_a_command_group_is_not_checked_for_membership(self):
        problems = self.mod.check_wiring({"build": "audit/x.py"}, {"test": ("nowhere",)})
        self.assertFalse(any("unknown step" in problem for problem in problems), problems)


class BookVocabularyTest(unittest.TestCase):
    """The toolchain must not name this book's subject anywhere in code."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.arch = _fixture.load_module(self.root, "check_architecture")

    def test_a_book_term_in_the_source_is_reported(self):
        with mock.patch.object(self.arch._bookdecl, "_config") as config:
            config.BOOK_VOCABULARY = ("MVStore",)
            problems = self.arch._book_literal_problems("x.py", "widgets", "x = 'MVStore'\n")
        self.assertTrue(any("MVStore" in problem for problem in problems), problems)

    def test_a_substring_of_a_longer_identifier_is_not_a_match(self):
        with mock.patch.object(self.arch._bookdecl, "_config") as config:
            config.BOOK_VOCABULARY = ("Store",)
            problems = self.arch._book_literal_problems("x.py", "widgets", "x = 'StoreHouse'\n")
        self.assertEqual(problems, [])

    def test_no_declared_vocabulary_reports_nothing(self):
        with mock.patch.object(self.arch._bookdecl, "_config") as config:
            config.BOOK_VOCABULARY = ()
            self.assertEqual(self.arch._book_literal_problems("x.py", "x", "MVStore"), [])

    def test_a_cjk_term_is_found_inside_ordinary_prose(self):
        r"""`\w` is Unicode-aware, so a word boundary would miss CJK terms in a sentence."""
        with mock.patch.object(self.arch._bookdecl, "_config") as config:
            config.BOOK_VOCABULARY = ("数据库引擎",)
            problems = self.arch._book_literal_problems(
                "x.py", "widgets", "# 数据库引擎的实现要点\n"
            )
        self.assertTrue(any("数据库引擎" in problem for problem in problems), problems)

    def test_the_list_comes_from_this_books_own_configuration(self):
        """Not from the tree's thresholds: the book's `[toolchain]` table is the home."""
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        with open(book_toml, encoding="utf-8") as fh:
            text = fh.read()
        with open(book_toml, "w", encoding="utf-8") as fh:
            fh.write(text + '\n[toolchain]\nbook_vocabulary = ["Fixture词", "Widget"]\n')
        self.arch = _fixture.load_module(self.root, "check_architecture")
        self.assertEqual(self.arch._bookdecl.book_vocabulary(), ("Fixture词", "Widget"))


class ConfigurationVocabularyTest(unittest.TestCase):
    """The shared configuration is the second face: a value there serves no one book."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.arch = _fixture.load_module(self.root, "check_architecture")
        self.config_dir = os.path.join(self.root, "data", "config")
        self.language_dir = os.path.join(self.root, "data", "language")

    def write_config(self, name: str, payload) -> str:
        path = os.path.join(self.config_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        return path

    def problems(self, payload, **patched) -> list[str]:
        """`check_config` on one document, with the two authorities spelled out."""
        path = self.write_config("note-probe.json", payload)
        settings = {"BOOK_VOCABULARY": ("MVStore",), **patched}
        with mock.patch.object(
            self.arch._bookdecl._config, "BOOK_VOCABULARY", settings["BOOK_VOCABULARY"]
        ):
            with mock.patch.object(
                self.arch, "source_names", return_value=settings.get("names", ())
            ):
                with mock.patch.object(
                    self.arch, "source_prefix", return_value=settings.get("prefix", "")
                ):
                    return self.arch.check_config(path)

    def test_a_book_term_in_a_shared_value_is_reported_with_its_key_path(self):
        problems = self.problems({"_note": "the MVStore floor was 0.65"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("note-probe.json:_note", problems[0])
        self.assertIn("MVStore", problems[0])

    def test_a_generic_value_is_not_evidence(self):
        payload = {
            "_note": "the floor scales with chapter length",
            "quality": {"symbol_floor": 0.55},
        }
        self.assertEqual(self.problems(payload), [])

    def test_a_key_is_the_schema_rather_than_a_sentence(self):
        # `chapter`, `figures`, `books` are keys the toolchain reads: a generic noun there
        # says what the data is, so the rule reads values only
        self.assertEqual(self.problems({"MVStore": {"chapters": 3}}), [])

    def test_the_source_table_may_declare_the_tree_it_reads(self):
        payload = {"sources": {"package_prefix": "com.example", "label": "Widget source"}}
        problems = self.problems(payload, names=("widget",), prefix="com.example")
        self.assertEqual(problems, [])

    def test_a_value_outside_the_source_table_may_not_name_the_tree(self):
        problems = self.problems(
            {"thresholds": {"symbol_floor": "widget_version scale"}}, names=("widget",)
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("thresholds.symbol_floor", problems[0])
        self.assertIn('analysed tree name "widget"', problems[0])

    def test_both_shared_areas_are_read(self):
        with mock.patch.object(self.arch._config, "CONFIG_DIR", self.config_dir):
            with mock.patch.object(self.arch._config, "LANGUAGE_DIR", self.language_dir):
                found = self.arch.config_files()
        self.assertTrue(any(path.startswith(self.config_dir) for path in found), found)
        self.assertTrue(any(path.startswith(self.language_dir) for path in found), found)


class ImportTimeConfigReadTest(unittest.TestCase):
    """Modules the console entry imports must read configuration when they run.

    `[project.scripts] bookwright = app.cli:main` imports a fixed set of modules
    in-process; a module-level `_config.` read binds the first book's values there
    and breaks `with _config.use(cfg)`. Script modules outside that closure run in
    a child process, where an import-time read is harmless — so the invariant is
    about the entry chain, not about every file.
    """

    SEEDS = ("cli", "tui", "web", "actions", "make", "check_runner", "settings", "scaffold")
    # scaffold keeps its layout constants at module level on purpose: creating a
    # book must report a broken source policy as its own error, and a call-time
    # read would let _config raise ConfigError first (see rf-75).
    ALLOWED = frozenset({"scaffold"})

    def modules(self) -> dict[str, str]:
        root = os.path.join(_fixture.TOOLS_DIR)
        found = {}
        for base, _dirs, files in os.walk(root):
            for name in files:
                if name.endswith(".py"):
                    found[name[:-3]] = os.path.join(base, name)
        return found

    def imports_of(self, path: str) -> set[str]:
        import ast

        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        out = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                out.update(alias.name for alias in node.names)
                out.add(node.module.split(".")[-1])
            elif isinstance(node, ast.Import):
                out.update(alias.name.split(".")[-1] for alias in node.names)
        return out

    def module_level_reads(self, path: str) -> bool:
        import ast

        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        for node in tree.body:
            value = getattr(node, "value", None)
            if not isinstance(node, (ast.Assign, ast.AnnAssign)) or value is None:
                continue
            for sub in ast.walk(value):
                if (
                    isinstance(sub, ast.Attribute)
                    and isinstance(sub.value, ast.Name)
                    and sub.value.id == "_config"
                ):
                    return True
        return False

    def test_the_entry_chain_never_reads_config_while_importing(self):
        modules = self.modules()
        seen, todo = set(), [name for name in self.SEEDS if name in modules]
        while todo:
            name = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            todo.extend(m for m in self.imports_of(modules[name]) if m in modules and m not in seen)
        offenders = sorted(
            name
            for name in seen
            if name not in self.ALLOWED and self.module_level_reads(modules[name])
        )
        self.assertEqual(
            offenders, [], f"module-level _config read on the console entry chain: {offenders}"
        )


if __name__ == "__main__":
    unittest.main()
