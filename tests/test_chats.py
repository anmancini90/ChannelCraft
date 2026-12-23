"""Exercise the installed skill with a synthetic sidebar. No real chat calls."""
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts import install


class ChatInstall(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.workspace = self.home / "My private studio"
        self.kit = Path(install.install(self.workspace)["kit"])
        self.root = self.workspace / "channels"
        self.channel = "shadow-lab"
        self.hq = "mock-hq"
        self.idea = dict(schema=1, idea="Test a lamp", style="host", format="short", channel=self.channel)
        self.project = ("--chat-project", "mock-local-project")

    def cli(self, script, *args, payload=None, who="mock-hq", fails=False):
        env = os.environ.copy()
        env.pop("CODEX_THREAD_ID", None)
        if who:
            env["CODEX_THREAD_ID"] = who
        data = None if payload is None else json.dumps(payload).encode()
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", "scripts/" + script + ".py", *args],
                              cwd=self.kit, env=env, input=data, capture_output=True, timeout=20)
        if fails:
            self.assertNotEqual(proc.returncode, 0, proc.stdout)
            self.assertNotIn(b"Traceback", proc.stderr)
            return proc.stderr.decode()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def chat(self, *args, **kw):
        return self.cli("chats", "--root", self.root, self.channel, *args, **kw)

    def setup(self, *args, **kw):
        return self.cli("onboard", "--root", self.root, "--input", "-", *args,
                        payload=kw.pop("payload", self.idea), **kw)

    def start(self, slug="lamp", **kw):
        return self.cli("channelcraft", "--root", self.root, "start", self.channel, slug,
                        "--idea", "Private text stays here", *self.project, **kw)

    def check_in(self, request, child, *, child_first):
        self.assertEqual(request["action"], "create")
        self.assertEqual(request["tool"], "mcp__codex_app__create_thread")
        args = request["arguments"]
        self.assertEqual(args["target"], {"type": "project", "projectId": self.project[1],
                                          "environment": {"type": "local"}})
        self.assertNotIn("Private text", args["prompt"])
        scope = json.loads(args["prompt"].splitlines()[-1])
        self.assertEqual(scope, dict(channel=self.channel, kit=str(self.kit), root=str(self.root),
                                     slot=request["slot"], ticket=request["ticket"]))
        params = [scope["slot"], "--ticket", scope["ticket"]]
        if child_first:
            self.chat("enter", *params, who=child)
        bound = self.chat("confirm", *params, "--thread", child)
        self.assertEqual(bound["thread_id"], child)
        info = self.chat("enter", *params, who=child)
        self.assertEqual(info["autopilot"], "off")
        self.assertEqual(info["slot"], scope["slot"])
        return info

    def test_no_niche_to_two_pilots_and_return_visit(self):
        fragment = self.cli("present", "--inline", self.home, "--dedicated")
        attr = 'data-cc-chats="dedicated"'
        self.assertIn(attr, Path(fragment["fragment"]).read_text("utf-8").splitlines()[0])
        common = ["--workspace", self.workspace, "--input", "-"]
        find = self.cli("discover", "prepare", *common, payload=dict(schema=1, route="discover"))
        options = [dict(name=name, angle="Show how it works", format="short", fit="One light",
                        risk="Needs contrast", pilot="Test a desk lamp", evidence=[])
                   for name in ["Paper shadows", "Small terrariums", "Window stills"]]
        report = self.cli("discover", "compare", *common, "--id", find["id"],
                          payload=dict(as_of=date.today().isoformat(), options=options,
                                       recommendation="A", reason="Easy to try."))
        choice = dict(schema=1, route="choose", id=find["id"], revision=report["revision"], pick="B")
        card = self.cli("present", "--inline", self.home, "--dedicated", "--workspace", self.workspace,
                        "--id", find["id"], "--revision", report["revision"])
        self.assertIn(attr, Path(card["fragment"]).read_text("utf-8").splitlines()[0])
        preview = self.setup(*self.project, "--standard", "--check", payload=choice)
        self.assertNotIn("chat", preview)
        self.assertFalse(any(self.root.iterdir()))
        self.assertFalse((self.workspace / ".channelcraft-threads.json").exists())
        saved = self.setup(*self.project, "--standard", payload=choice)
        self.channel = saved["channel"]
        self.assertEqual(saved["chat"]["hq"]["thread_id"], self.hq)
        self.assertEqual(saved["chat"]["hq"]["title"], "Small terrariums · HQ")
        self.assertEqual(json.loads(Path(saved["profile"]).read_text("utf-8"))["setup"]["idea"], options[1]["name"])
        request = saved["chat"]["request"]
        self.assertEqual(request["arguments"]["thinking"], "high")
        self.assertEqual(request["arguments"]["speed"], "standard")
        ops = self.check_in(request, "mock-operations", child_first=True)
        self.assertEqual(ops["episode_count"], 0)
        duplicate = self.setup(*self.project, payload=choice)["chat"]["request"]
        self.assertEqual(duplicate["action"], "reuse")
        self.assertNotIn("arguments", duplicate)
        self.assertIn("original HQ", self.start(who="mock-operations", fails=True))
        for slug in ("lamp", "light"):
            start = self.start(slug)
            req = start["chat"]["request"]
            self.assertEqual(req["arguments"]["thinking"], "max")
            self.assertNotIn("speed", req["arguments"])
            info = self.check_in(req, "mock-" + slug, child_first=False)
            self.assertEqual(info["episode"], slug)
            self.assertEqual(info["brief"]["stage"], "01-research")
            self.assertNotIn("operations", info["files"])
            reused = self.chat("launch", req["slot"], *self.project)
            self.assertEqual(reused["action"], "reuse")
            self.assertNotIn("arguments", reused)
        slots = self.chat("status")["slots"]
        self.assertEqual(set(slots), {"hq", "operations", "production/light", "production/lamp"})
        self.assertEqual(len({row["link"] for row in slots.values()}), 4)
        self.assertEqual(self.chat("brief", "operations")["episode_count"], 2)
        for doc in ("roles", "chats"):
            self.assertTrue((self.kit / "docs" / (doc + ".md")).is_file())

    def test_interrupt_and_recovery(self):
        initial = self.setup("--chat-projectless")["chat"]["request"]
        self.assertEqual(initial["arguments"]["target"], {"type": "projectless"})
        self.assertNotIn("speed", initial["arguments"])
        for command in [("launch", "operations", *self.project), ("manual", "operations")]:
            result = self.chat(*command)
            self.assertEqual(result["action"], "pending")
            self.assertNotIn("arguments", result)
            self.assertNotIn("prompt", result)
        self.chat("enter", "operations", "--ticket", "wrong", who="mock-ops", fails=True)
        self.chat("confirm", "operations", "--ticket", initial["ticket"], "--thread", "mock-ops",
                  who="mock-wrong", fails=True)
        self.chat("release", "operations", "--ticket", initial["ticket"], "--confirmed-absent")
        next_req = self.chat("launch", "operations", *self.project)
        self.assertNotEqual(initial["ticket"], next_req["ticket"])
        self.chat("enter", "operations", "--ticket", initial["ticket"], who="mock-ops", fails=True)
        self.check_in(next_req, "mock-ops", child_first=False)
        self.assertEqual(self.chat("manual", "operations")["action"], "reuse")
        self.chat("launch", "production/no-pick", *self.project, fails=True)
        self.chat("adopt", who="mock-ops", fails=True)

    def test_single_chat_and_manual_resume(self):
        plain = self.setup()
        self.assertNotIn("chat", plain)
        self.assertIn("prompt", self.chat("manual", "operations", who=None))
        self.assertEqual(self.chat("status")["slots"], {})
        self.assertFalse((self.workspace / ".channelcraft-threads.json").exists())
        recovered = self.setup(*self.project)
        self.assertEqual(recovered["chat"]["action"], "check_status")
        self.assertNotIn("request", recovered["chat"])
        self.chat("adopt")
        self.chat("attach", "operations", who="mock-ops")
        self.assertEqual(self.chat("launch", "operations", *self.project)["action"], "reuse")

    def test_unavailable_identity_preserves_private_desk(self):
        result = self.setup(*self.project, who=None)
        self.assertEqual(result["status"], "created")
        self.assertEqual(result["chat"]["action"], "check_status")
        self.assertEqual(self.chat("status")["slots"], {})
        self.assertTrue(Path(result["shared"]).is_file())
        self.assertTrue(Path(result["operations"]).is_file())

    def test_shared_decision_invalidates_both_role_and_edit(self):
        saved = self.setup(*self.project)
        self.start()
        view = self.chat("brief", "production/lamp")
        with Path(saved["shared"]).open("a", encoding="utf-8") as note:
            note.write("\nCreator requests daylight only.\n")
        self.assertIn("changed", self.chat("brief", "production/lamp", "--expect", view["token"], fails=True))
        updated = self.chat("brief", "production/lamp")
        self.assertNotEqual(updated["brief"]["token"], view["brief"]["token"])
        self.cli("channelcraft", "--root", self.root, "note", self.channel, "lamp", "--token",
                 view["brief"]["token"], "--record", "Old decision", "--next-action", "Check", fails=True)
        self.assertEqual(self.chat("brief", "production/lamp")["token"], updated["token"])
