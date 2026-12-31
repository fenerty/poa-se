"""Exercise the embedded editor pins without fetching upstream sources."""
import json
import shutil
import unittest
from unittest.mock import patch

from pipeline import datavibes as dv, datavibes_release as release


class DatavibesEditor(unittest.TestCase):
    def setUp(self):
        self.assets = {path: (dv.ROOT / path).read_bytes() for path in
                       (dv.JS, dv.CSS, dv.LOCK, "site/catalog.html")}
        self.commit = json.loads(self.assets[dv.LOCK])["commit"]

    def test_offline_editor(self):
        self.assertEqual(dv.verify_public(self.assets), self.commit)
        script = self.assets[dv.JS]
        for fragment in (b"MIT License", b"function grid(", b"function paint(",
                         b"function createQueryPlan(", b"function chart("):
            self.assertIn(fragment, script)
        for fragment in (b"fetch(", b"install(examples()", b"localStorage", b"importFiles",
                         b"prepareParameters(", b"validateValue(", b"dialogSignal"):
            self.assertNotIn(fragment, script)

    @unittest.skipUnless(shutil.which("node"), "Rendering the bundled editor needs Node")
    def test_highlight_sql_in_checked_in_bundle(self):
        release.preflight(self.assets[dv.JS])

    def test_marker_dependencies_follow_the_exact_ui_revision(self):
        sources = {name: "" for name in dv.FILES}
        self.assertEqual(dv.editor_sources(sources.__getitem__), sources)
        sources.update({"src/ui.js": dv.MARKERS, "src/parameters.js": "scanner", "src/editor.css": "styles"})
        with patch.object(dv, "git", side_effect=[self.commit, *sources.values()]) as read, \
                patch.object(dv, "bundle") as compile_editor:
            dv.latest("clone")
        self.assertEqual([call.args[2] for call in read.call_args_list[1:]],
                         [self.commit + ":" + name for name in sources])
        compile_editor.assert_called_once_with(self.commit, sources)

    def test_unreviewed_editor_import_cannot_be_dropped(self):
        sources = {
            "LICENSE": "MIT License",
            "src/index.html": '<div class="codebox"><b id="lines"><b id="paint"><b id="sql"><div class="hint">',
            "src/ui.js": 'import { $, node, button, field, select } from "./dom.js";\n',
        }
        with self.assertRaisesRegex(ValueError, "UI dependencies"):
            dv.bundle(self.commit, {**sources, "src/ui.js": sources["src/ui.js"] + "markers(text)"})
        with self.assertRaisesRegex(ValueError, "UI dependencies"):
            dv.bundle(self.commit, {**sources, "src/ui.js": sources["src/ui.js"] + 'import {foo} from "./foo.js";'})

    def test_mixed_version_is_rejected(self):
        for path in (dv.JS, dv.CSS, "site/catalog.html"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                altered = self.assets[path].replace(self.commit[:12].encode(), b"bad-revision")
                dv.verify_public({**self.assets, path: altered})

    def test_clone_uses_only_the_selected_commit(self):
        with patch.object(dv, "git", side_effect=[self.commit] + ["example"] * len(dv.FILES)) as read:
            with self.assertRaisesRegex(ValueError, "licensing"):
                dv.latest("clone")
        self.assertEqual([c.args[2] for c in read.call_args_list[1:]],
                         [self.commit + ":" + path for path in dv.FILES])
        with self.assertRaisesRegex(ValueError, "boundary"):
            dv.section("unrelated code", "missing")

    def test_candidate_retags_only_its_own_editor_assets(self):
        outputs = {key: self.assets[key] for key in (dv.LOCK, dv.JS, dv.CSS)}
        old = self.assets[dv.CATALOG].replace(self.commit[:12].encode(), b"0123456789ab")
        self.assertEqual(dv.candidate(outputs, old), self.assets)
        with self.assertRaisesRegex(ValueError, "script and stylesheet"):
            dv.candidate(outputs, b"<head></head>")
