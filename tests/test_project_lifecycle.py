"""Deletion and canonical caption timeline regression tests."""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import app as cr
from cutroom import pipeline, storage
from cutroom.captions import caption_timeline, stamp, write_ass


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.key = "a" * 32
        self.other_id = "b" * 32
        self.folder = self.root / self.key
        self.folder.mkdir()
        (self.root / self.other_id).mkdir()
        (self.root / self.other_id / "keep.mp4").write_bytes(b"keep")
        (self.folder / "input.video").write_bytes(b"source")
        (self.folder / "preview-1.mp4").write_bytes(b"preview")
        self.edit = dict(a=.2, b=3.0, style="pop", color="FFFFFF", words=[
            [0, .1, "Omit"], [.1, .5, "first"], [.5, .9, "  second "],
            [.9, 1.3, "third"], [2, 2.5, "fourth"], [2.5, 3.2, "last"],
        ])
        clip = dict(n=1, duration=4, start=0, edit=self.edit, original=self.edit)
        self.project = dict(id=self.key, title="Project", created=1, stage="Ready",
                            width=1080, done=True, clips=[clip], exports=[])
        storage.persist(self.root, self.project)
        for name, value in [("root", self.root), ("jobs", {self.key: self.project})]:
            patcher = patch.object(cr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = cr.app.test_client()
        self.headers = {"X-Cutroom": "local"}
        self.delete_url = f"/projects/{self.key}"
        self.caption_url = f"/edit/{self.key}/1/captions"

    def test_delete_removes_only_target_and_persistence(self):
        response = self.client.delete(self.delete_url, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"deleted": True, "cleanup_pending": False})
        self.assertFalse(self.folder.exists())
        self.assertTrue((self.root / self.other_id / "keep.mp4").is_file())
        self.assertEqual(self.client.get("/projects").json, [])
        self.assertEqual(self.client.get("/jobs/" + self.key).status_code, 404)
        self.assertEqual(self.client.get("/media/" + self.key + "/preview-1.mp4").status_code, 404)
        self.assertNotIn(self.key, storage.load_projects(self.root))
        self.assertEqual(self.client.delete(self.delete_url, headers=self.headers).status_code, 404)

    def test_delete_busy_is_rejected(self):
        self.project["done"] = False
        self.assertEqual(self.client.delete(self.delete_url, headers=self.headers).status_code, 409)
        self.assertTrue(self.folder.exists())
        self.assertIn(self.key, cr.jobs)

    def test_delete_requires_local_write_guard(self):
        self.assertEqual(self.client.delete(self.delete_url).status_code, 403)
        self.assertEqual(self.client.delete(self.delete_url, headers={**self.headers, "Origin":"https://example.com"}).status_code, 403)
        self.assertEqual(self.client.delete("/projects/invalid", headers=self.headers).status_code, 404)
        self.assertTrue(self.folder.exists())

    def test_symlink_cannot_delete_another_project(self):
        # Replace only the synthetic fixture directory, never real application files.
        for file in self.folder.iterdir():
            file.unlink()
        self.folder.rmdir()
        self.folder.symlink_to(self.root / self.other_id, target_is_directory=True)
        with self.assertLogs(level="ERROR"):
            response = self.client.delete(self.delete_url, headers=self.headers)
        self.assertEqual(response.status_code, 500)
        self.assertTrue((self.root / self.other_id / "keep.mp4").is_file())
        self.assertIn(self.key, cr.jobs)

    def test_failed_disk_cleanup_retries_on_restart(self):
        with patch.object(storage.shutil, "rmtree", side_effect=OSError("locked")):
            with self.assertLogs("cutroom.storage", level="ERROR"):
                response = self.client.delete(self.delete_url, headers=self.headers)
        self.assertEqual(response.json, {"deleted": True, "cleanup_pending": True})
        self.assertFalse(self.folder.exists())
        self.assertNotIn(self.key, storage.load_projects(self.root))
        self.assertEqual(len(list(self.root.glob(".trash-*"))), 1)
        storage.retry_pending_cleanup(self.root)
        self.assertEqual(list(self.root.glob(".trash-*")), [])

    def test_delete_waits_for_final_persistence(self):
        started, release, deleted = threading.Event(), threading.Event(), threading.Event()
        self.project["done"] = False
        original_persist = storage.persist
        result = []
        def blocked_persist(root, project):
            started.set()
            if not release.wait(5):
                raise RuntimeError("Timeout")
            original_persist(root, project)
        def delete_request():
            with cr.app.test_client() as client:
                result.append(client.delete(self.delete_url, headers=self.headers).status_code)
                deleted.set()
        with patch.object(pipeline, "persist", side_effect=blocked_persist):
            worker = threading.Thread(target=pipeline.finish, args=(self.root, self.project, cr.edit_lock))
            worker.start()
            self.assertTrue(started.wait(3))
            deleter = threading.Thread(target=delete_request)
            deleter.start()
            try:
                self.assertFalse(deleted.wait(.1))
                self.assertTrue(self.folder.exists())
            finally:
                release.set()
                worker.join(5)
                deleter.join(5)
        self.assertEqual(result, [200])
        self.assertFalse(self.folder.exists())

    def test_caption_api_matches_export_and_does_not_save(self):
        before = (self.folder / "project.json").read_bytes()
        draft = {**self.edit, "style": "quiet"}
        response = self.client.post(self.caption_url, json=draft, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        events = response.json["events"]
        self.assertEqual(events, caption_timeline(draft))
        self.assertEqual(events[0]["start"], 0)
        self.assertEqual(events[0]["word_index"], 1)
        self.assertEqual(events[0]["words"], ["first", "second", "third"])
        self.assertEqual(events[-1]["end"], 2.8)
        out = self.folder / "assert.ass"
        write_ass(out, draft)
        dialogue = [line for line in out.read_text().splitlines() if line.startswith("Dialogue:")]
        self.assertEqual(len(dialogue), len(events))
        for line, event in zip(dialogue, events):
            self.assertIn(f",{stamp(event['start'])},{stamp(event['end'])},", line)
            self.assertIn(event["words"][event["highlight"]], line)
        self.assertEqual((self.folder / "project.json").read_bytes(), before)

    def test_caption_api_validation_and_guard(self):
        self.assertEqual(self.client.post(self.caption_url, json=self.edit).status_code, 403)
        self.assertEqual(self.client.post(self.caption_url, json={**self.edit, "b":99}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post(f"/edit/{self.key}/99/captions", json=self.edit, headers=self.headers).status_code, 404)


class CaptionTests(unittest.TestCase):
    def test_punch_and_trim_boundaries(self):
        edit = dict(a=.2, b=1.0, style="punch", color="FFFFFF", words=[
            [0,.4,"{Hi}"], [.4,.8,"world"], [.8,1.3,"last"],
        ])
        events = caption_timeline(edit)
        self.assertEqual([item["words"] for item in events], [["HI"], ["WORLD"], ["LAST"]])
        self.assertEqual([item["start"] for item in events], [0,.2,.6])
        self.assertEqual(events[-1]["end"], .8)

    def test_caption_gap_and_character_limit(self):
        edit = dict(a=0,b=3,style="pop",color="FFFFFF",words=[
            [0,.2,"abcdefghijklmnop"], [.2,.4,"word"], [1.2,1.5,"next"],
        ])
        self.assertEqual([e["words"] for e in caption_timeline(edit)],
                         [["ABCDEFGHIJKLMNOP"], ["WORD"], ["NEXT"]])

if __name__ == "__main__":
    unittest.main()
