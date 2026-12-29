import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import hashlib

CLI = Path(__file__).resolve().parents[1] / "tools/kristal.py"
spec = importlib.util.spec_from_file_location("continuity_kit", CLI)
kt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kt)


def as_sync_manifest(surface):
    # Existing Manager output shape for a valid local read-surface observation.
    files = [{k: row[k] for k in ("path", "role", "size", "sha256")} for row in surface["files"]]
    out = {k: copy.deepcopy(surface[k]) for k in (
        "slug", "state_ref", "target_root", "entrypoint", "state_logical_commitment",
        "surface_digest", "file_count", "total_bytes", "materialization_object_count")}
    out.update({
        "format": "kristal.github-sync-manifest/1.0",
        "read_surface_format": surface["format"],
        "manager_version": "test-only",
        "title": "Test",
        "files": files,
        "policy": {k: True for k in (
            "derived_read_surface", "sync_is_not_publication", "activation_is_separate",
            "materialization_blobs_are_not_implicitly_copied")},
    })
    return out


class PublicationContinuityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = Path(tempfile.mkdtemp(prefix="continuity-kit-test-"))
        cls.seed = cls.temp / "seed"
        try:
            cls._cli_fixture("init", cls.seed, "--slug", "continuity-demo", "--title", "Test")
            artifact = cls.seed / "canon/domain/core.json"
            artifact.write_text('{"value":1}\n', encoding="utf-8")
            cls._cli_fixture("register-artifact", cls.seed, "--file", "canon/domain/core.json",
                             "--artifact-id", "urn:kristal:continuity:core", "--contract-id", "continuity.core")
            cls._cli_fixture("build-v9", cls.seed)
            cls._cli_fixture("build-ai", cls.seed)
        except Exception:
            shutil.rmtree(cls.temp, ignore_errors=True)
            raise

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp, ignore_errors=True)

    @staticmethod
    def _cli_fixture(*args):
        r = subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stdout + r.stderr)

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(dir=self.temp))
        self.ws = self.folder / "workspace"
        shutil.copytree(self.seed, self.ws)
        self.manifest_path = self.folder / "sync-manifest.json"
        self.previous_surface = kt._github_read_surface(self.ws)
        self.assertTrue(self.previous_surface["ready"], self.previous_surface["errors"])
        self.previous = as_sync_manifest(self.previous_surface)
        self.write_previous()

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def write_previous(self):
        self.manifest_path.write_text(json.dumps(self.previous), encoding="utf-8")

    def run_check(self, *extra):
        return subprocess.run([sys.executable, str(CLI), "check-publication-continuity", str(self.ws),
                               "--previous-manifest", str(self.manifest_path), "--compact", *map(str, extra)],
                              capture_output=True, text=True)

    def tree_bytes(self):
        return {p.relative_to(self.ws).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.ws.rglob("*") if p.is_file()}

    def test_unchanged_readonly_and_not_authority(self):
        before = self.tree_bytes()
        r = self.run_check("--repository", "owner/repo")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["format"], kt.PUBLICATION_CONTINUITY_FORMAT)
        self.assertEqual(obj["status"], "UNCHANGED")
        self.assertEqual(obj["repository"], "owner/repo")
        self.assertEqual(obj["changes"], {"added": [], "modified": [], "retired": []})
        self.assertIsNone(obj["previous"]["commit"])
        self.assertIsNone(obj["candidate"]["commit"])
        self.assertFalse(obj["qualification_established"])
        self.assertFalse(obj["publication_authorized"])
        self.assertEqual(before, self.tree_bytes())

    def test_add_or_modify_document_is_continuity_ok(self):
        self.ws.joinpath("docs/continuity-note.md").write_text("# New document\n", encoding="utf-8")
        self._cli_fixture("build-ai", self.ws)
        r = self.run_check()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["status"], "CONTINUITY_OK")
        self.assertIn("docs/continuity-note.md", obj["changes"]["added"])
        self.assertFalse(obj["changes"]["retired"])
        self.assertFalse(obj["publication_authorized"])

    def test_same_profile_document_retirement_needs_review(self):
        doc = self.ws / "docs/retired-note.md"
        doc.write_text("# Existing document\n", encoding="utf-8")
        self._cli_fixture("build-ai", self.ws)
        self.previous = as_sync_manifest(kt._github_read_surface(self.ws))
        self.write_previous()
        doc.unlink()
        self._cli_fixture("build-ai", self.ws)
        r = self.run_check()
        self.assertEqual(r.returncode, 3, r.stderr + r.stdout)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["previous"]["profile"], obj["candidate"]["profile"])
        self.assertEqual(obj["status"], "REVIEW_REQUIRED")
        self.assertEqual(obj["changes"]["retired"], ["docs/retired-note.md"])
        self.assertTrue(obj["requires_independent_authorization"])
        self.assertFalse(obj["publication_authorized"])

    def test_full_to_limited_profile_blocked(self):
        # Reproduce the local-only capsule missing even though previous hosting
        # used full read-surface. Do not mutate the prior observation.
        cfg = self.ws / "kristal.workspace.json"
        state = json.loads(cfg.read_text(encoding="utf-8"))
        state["portable_ai"]["enabled"] = False
        cfg.write_text(json.dumps(state), encoding="utf-8")
        (self.ws / "AI_MANIFEST.json").unlink()
        r = self.run_check()
        self.assertEqual(r.returncode, 3, r.stderr + r.stdout)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["status"], "REVIEW_REQUIRED")
        self.assertEqual(obj["previous"]["profile"], kt.GITHUB_READ_SURFACE_FORMAT)
        self.assertEqual(obj["candidate"]["profile"], kt._PRIVATE_READ_SURFACE_FORMAT)
        self.assertIn("AI_MANIFEST.json", obj["changes"]["retired"])
        self.assertTrue(obj["requires_independent_authorization"])
        self.assertFalse(obj["publication_authorized"])

    def test_limited_to_full_profile_also_blocked(self):
        candidate = self.previous_surface
        (self.ws / "AI_MANIFEST.json").unlink()
        self.previous = as_sync_manifest(kt._github_read_surface(self.ws))
        report = kt._check_publication_continuity(self.previous, candidate)
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        self.assertTrue(report["requires_independent_authorization"])

    def test_invalid_digest_and_identity_drift_do_not_issue_report(self):
        self.previous["surface_digest"] = "sha256:" + "0" * 64
        self.write_previous()
        r = self.run_check()
        self.assertEqual(r.returncode, 2)
        self.assertIn("digest differs", r.stderr)
        self.assertEqual(r.stdout, "")
        self.previous = as_sync_manifest(self.previous_surface)
        candidate = copy.deepcopy(self.previous_surface)
        candidate["state_ref"] = "urn:kristal:state:different"
        self._rehash(candidate)
        with self.assertRaisesRegex(ValueError, "Identity drift"):
            kt._check_publication_continuity(self.previous, candidate)

    def test_malformed_input_and_stale_read_surface_fail_closed(self):
        self.manifest_path.write_text('{"format": "one", "format": "two"}', encoding="utf-8")
        r = self.run_check()
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("Duplicate JSON", r.stderr)
        self.write_previous()
        (self.ws / "canon/domain/core.json").write_text('{"changed":true}\n', encoding="utf-8")
        r = self.run_check()
        self.assertEqual(r.returncode, 2)
        self.assertIn("not ready", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_casefold_collision_and_traversal_fail_closed(self):
        previous = copy.deepcopy(self.previous)
        for path in ("../surprise", "README.MD", "NUL.txt", "README.md/child", ".git/config"):
            obs = copy.deepcopy(previous)
            row = copy.deepcopy(obs["files"][0]); row["path"] = path
            obs["files"].append(row)
            obs["file_count"] += 1
            obs["total_bytes"] += row["size"]
            with self.assertRaisesRegex(ValueError, "unsafe|colliding"):
                kt._check_publication_continuity(obs, self.previous_surface)

    @staticmethod
    def _rehash(surface):
        projection = {k: surface[k] for k in (
            "format", "slug", "state_ref", "state_logical_commitment", "entrypoint", "materialization_objects")}
        projection["files"] = [{k: x[k] for k in ("path", "role", "size", "sha256")} for x in surface["files"]]
        surface["surface_digest"] = "sha256:" + hashlib.sha256(kt.canonicalize(projection).encode("utf-8")).hexdigest()
        return surface

    def test_prior_materialization_requires_exact_previous_ai_index_bytes(self):
        # A prior materialization inventory is external metadata. Its exact
        # descriptor list is carried by the prior AI index, not its sync manifest.
        surface = copy.deepcopy(self.previous_surface)
        index = json.loads((self.ws / "ai/INDEX.json").read_text(encoding="utf-8"))
        objects = [{"availability":"external", "locator":"external://generic-test",
                    "transport_class":"materialization", "digest":"sha256:" + "1" * 64, "size":1}]
        index["materialization_blobs"] = objects
        prior_index = self.folder / "prior-index.json"
        prior_index.write_text(json.dumps(index), encoding="utf-8")
        row = next(x for x in surface["files"] if x["path"] == "ai/INDEX.json")
        row.update({"size": prior_index.stat().st_size, "sha256": "sha256:" + kt.hash_file(prior_index)})
        surface.update({"materialization_objects": objects, "materialization_object_count": len(objects),
                        "total_bytes": sum(x["size"] for x in surface["files"])})
        self.previous = as_sync_manifest(self._rehash(surface))
        self.write_previous()
        self.assertNotEqual(self.run_check().returncode, 0)
        r = self.run_check("--previous-ai-index", prior_index)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        doc = json.loads(r.stdout)
        self.assertEqual(doc["status"], "CONTINUITY_OK")
        self.assertFalse(doc["publication_authorized"])
        prior_index.write_bytes(prior_index.read_bytes() + b" ")
        r = self.run_check("--previous-ai-index", prior_index)
        self.assertEqual(r.returncode, 2)
        self.assertIn("bytes differ", r.stderr)
        self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
