"""A new official build on Google Play leads to an archived pair and a filed port, with no network: the page, the download and the signature are the test's."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests.sandbox import ROOT, Sandbox

PAGE = '[[["{}"]],[[[36]],[[[26,"8.0"]]]]] a review ,"242.3",null'


class Official(Sandbox):
    def setUp(self):
        super().setUp()
        self.ini = self.d / "play.ini"
        self.ini.write_text("[google]\nemail = who@example.invalid\naas_token = aas_et/secret\n")
        self.ini.chmod(0o600)
        self.env.update(OFFICIAL_PLAY_INI=str(self.ini), PATH=f"{self.d}:{os.environ['PATH']}")
        self.apk(self.client / "243.3", "243.3")
        self.keeper = self.d / "apkeep"   # the download: the folder is its last argument
        self.keeper.write_text(f'#!/bin/sh\nfor out; do :; done\n[ -e {self.d}/denied ] && {{ echo "who@example.invalid aas_et/secret: BadAuthentication"; exit 1; }}\ncp {self.d}/served/*.apk "$out"\n')
        self.keeper.chmod(0o755)
        self.serves("243.4")
        with mock.patch.dict(os.environ, self.env, clear=True):
            for m in ("facts", "store"):   # what they read of the environment is this world's
                sys.modules.pop(m, None)
            spec = importlib.util.spec_from_file_location("official", ROOT / "tracks/client/official.py")
            self.official = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.official)
        self.addCleanup(lambda: [sys.modules.pop(m, None) for m in ("facts", "store")])
        self.page = mock.Mock(return_value=PAGE.format("243.4"))

    def apk(self, folder: Path, build: str, split="split_config.arm64_v8a.apk", base="base.apk"):
        folder.mkdir(exist_ok=True)
        for f in (base, split):
            with zipfile.ZipFile(folder / f, "w") as z:
                z.writestr("AndroidManifest.xml", f"x {build} y".encode("utf-16le"))

    def serves(self, build: str):
        self.apk(self.d / "served", build, "com.jagex.oldscape.android.config.arm64_v8a.apk", "com.jagex.oldscape.android.apk")

    def run_(self, *args, signed=True) -> tuple:
        """(exit code, what it said)."""
        out = io.StringIO()
        with mock.patch.dict(os.environ, self.env, clear=True), mock.patch.object(sys, "argv", ["official.py", *args]), contextlib.redirect_stdout(out), \
                mock.patch.object(self.official, "page", self.page), mock.patch.object(self.official, "signer", lambda apk: self.official.JAGEX if signed else "other"):
            return self.official.main(), out.getvalue()

    def due(self) -> str:
        return self.run_("--due")[1].strip()

    def test_a_new_build_is_archived_and_its_port_filed_once(self):
        self.assertEqual(self.due(), "Google Play serves 243.4: to be archived and its port filed")
        self.assertEqual(self.run_()[0], 0)
        self.assertEqual(sorted(x.name for x in (self.client / "243.4").iterdir()), ["base.apk", "split_config.arm64_v8a.apk"])
        self.assertEqual((self.client / "re/243.4/base.apk").resolve(), (self.client / "243.4/base.apk").resolve())
        text = (self.d / "changes/client-port-243.4/change.md").read_text()
        for x in ("track: client", "feature: release/243.4-v1", "tools/protmap/re-build.sh 243.4 243.3", "client-port-243.4 --check"):
            self.assertIn(x, text)
        self.assertNotIn("fork-revision", text)
        self.assertEqual(self.due(), "")
        self.assertEqual(self.run_()[0], 0)   # run again: nothing twice
        self.assertEqual(self.page.call_count, 1)   # one read a day, whoever asks

    def test_killed_before_the_port_was_filed_it_is_filed_by_the_next(self):
        self.apk(self.client / "243.4", "243.4")
        before = (self.client / "243.4/base.apk").stat().st_ino
        self.apk(self.client / "242", "242.3")   # archived under another name, and never linked
        self.assertIn("243.4", self.due())
        self.assertIn("already in", self.run_()[1])
        self.assertEqual((self.client / "243.4/base.apk").stat().st_ino, before)   # never replaced
        self.assertTrue((self.d / "changes/client-port-243.4").exists())
        self.assertEqual({x.name: x.resolve() for x in (self.client / "re/242.3").iterdir()}, {x.name: x.resolve() for x in (self.client / "242").iterdir()})

    def test_a_new_revision_names_the_servers_steps_and_a_build_after_an_open_port_waits_for_it(self):
        self.run_()
        self.serves("244.1")
        (self.d / "state/play.json").unlink()
        self.page.return_value = PAGE.format("244.1")
        self.assertEqual(self.run_()[0], 0)
        text = (self.d / "changes/client-port-244.1/change.md").read_text()
        for x in ("fork-revision-244", "A revision bump", "- client-port-243.4", "re-build.sh 244.1 243.4"):
            self.assertIn(x, text)

    def test_what_live_is_made_of_or_older_is_no_news(self):
        for build in ("243.3", "242.9"):
            self.page.return_value = PAGE.format(build)
            (self.d / "state/play.json").unlink(missing_ok=True)
            self.assertEqual(self.due(), "")

    def test_what_fails_is_in_the_line_and_no_credential_is(self):
        (self.d / "denied").write_text("")
        code, said = self.run_()
        self.assertEqual(code, 1)
        for text in (said, self.due(), (self.d / "state/play.json").read_text()):
            self.assertIn("BadAuthentication", text)
            self.assertNotIn("who@example", text)
            self.assertNotIn("secret", text)
        (self.d / "denied").unlink()
        self.assertIn("not Jagex-signed", self.run_(signed=False)[1])
        self.ini.chmod(0o644)
        self.assertIn("readable by others", self.run_()[1])
        self.ini.unlink()
        self.run_()
        self.assertIn("no Google Play credentials", self.due())
        self.assertFalse((self.client / "243.4").exists())
        self.assertFalse(list((self.d / "changes").glob("client-port-*")))

    def test_a_page_that_does_not_answer_or_names_no_version_is_said(self):
        self.page.side_effect = OSError("no route")
        self.assertIn("its page did not answer", self.due())
        self.page.side_effect = None
        self.assertIn("243.4", self.due())   # asked again: it had not answered
        (self.d / "state/play.json").unlink()
        self.page.return_value = "varies with device"
        self.assertIn("names no version", self.due())

    def test_hd_prints_what_is_new_or_why_it_cannot_tell(self):
        for news, line in (("echo 243.4 is new;:", "news"), ("exit 3;:", "it failed"), (":", "")):
            self.cfg["repos"]["client"]["news"] = news
            (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
            got = [x for x in self.hd().splitlines() if x.startswith("news")]
            self.assertEqual(bool(got), bool(line))
            self.assertIn(line, " ".join(got))


if __name__ == "__main__":
    unittest.main()
