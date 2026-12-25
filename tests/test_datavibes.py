"""Exercise the embedded editor pins without fetching upstream sources."""
import json
import unittest
from unittest.mock import patch

from pipeline import datavibes as dv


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
        for fragment in (b"fetch(", b"install(examples()", b"localStorage", b"importFiles"):
            self.assertNotIn(fragment, script)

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
