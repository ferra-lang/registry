#!/usr/bin/env python3
"""Tests for tools/validate_index.py (standard library only).

Run from the repository root:

    python3 -m unittest discover -s tests -v
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import validate_index as vi  # noqa: E402


def entry(name="shout", versions=None, description="Shouts."):
    if versions is None:
        versions = [{
            "version": "0.1.0",
            "git": "https://github.com/ferra-lang/shout.git",
            "tag": "v0.1.0",
            "checksum": "0123456789abcdef",
        }]
    return {"name": name, "description": description, "versions": versions}


class ValidateIndexTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ferra-index-test-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, fname, data):
        path = os.path.join(self.dir, fname)
        with open(path, "w", encoding="utf-8") as fh:
            if isinstance(data, str):
                fh.write(data)
            else:
                json.dump(data, fh)
        return path

    def validate(self, strict=False):
        return vi.validate_index(self.dir, strict)

    def test_valid_entry_passes(self):
        self.write("shout.json", entry())
        errors, warnings, packages, versions = self.validate(strict=True)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual((packages, versions), (1, 1))

    def test_multiple_versions_ascending(self):
        vs = [
            {"version": "0.1.0", "git": "https://example.com/s.git",
             "tag": "v0.1.0", "checksum": "0" * 16},
            {"version": "0.2.0", "git": "git@example.com:s.git",
             "tag": "v0.2.0", "checksum": "f" * 16},
            {"version": "1.0.0", "git": "https://example.com/s.git",
             "tag": "v1.0.0", "checksum": "a" * 16},
        ]
        self.write("shout.json", entry(versions=vs))
        errors, _, _, versions = self.validate(strict=True)
        self.assertEqual(errors, [])
        self.assertEqual(versions, 3)

    def test_duplicate_names_rejected(self):
        # Same package name claimed by two files (one misnamed).
        self.write("shout.json", entry())
        self.write("shout2.json", entry())
        errors, _, _, _ = self.validate()
        self.assertTrue(any("duplicate package name" in e for e in errors),
                        errors)

    def test_filename_must_match_name(self):
        self.write("other.json", entry())
        errors, _, _, _ = self.validate()
        self.assertTrue(any("does not match" in e for e in errors), errors)

    def test_bad_semver_rejected(self):
        for bad in ("0.1", "v0.1.0", "01.0.0", "0.1.0-rc1", "0.1.0+build",
                    "1.0", ""):
            vs = [{"version": bad, "git": "https://example.com/s.git",
                   "tag": "v0.1.0", "checksum": "0" * 16}]
            self.write("shout.json", entry(versions=vs))
            errors, _, _, _ = self.validate()
            self.assertTrue(any("semver" in e for e in errors),
                            (bad, errors))

    def test_duplicate_and_unordered_versions_rejected(self):
        dup = [
            {"version": "0.1.0", "git": "https://example.com/s.git",
             "tag": "v0.1.0", "checksum": "0" * 16},
            {"version": "0.1.0", "git": "https://example.com/s.git",
             "tag": "v0.1.0", "checksum": "1" * 16},
        ]
        self.write("shout.json", entry(versions=dup))
        errors, _, _, _ = self.validate()
        self.assertTrue(any("duplicate version" in e for e in errors), errors)
        unordered = list(reversed([
            {"version": "0.1.0", "git": "https://example.com/s.git",
             "tag": "v0.1.0", "checksum": "0" * 16},
            {"version": "0.2.0", "git": "https://example.com/s.git",
             "tag": "v0.2.0", "checksum": "1" * 16},
        ]))
        self.write("shout.json", entry(versions=unordered))
        errors, _, _, _ = self.validate()
        self.assertTrue(any("ascending" in e for e in errors), errors)

    def test_bad_git_urls_rejected(self):
        for bad in ("http://example.com/s.git", "https://example.com/s",
                    "example.com/s.git", "https://example.com/s .git",
                    "ssh://git@example.com/s.git", ""):
            vs = [{"version": "0.1.0", "git": bad,
                   "tag": "v0.1.0", "checksum": "0" * 16}]
            self.write("shout.json", entry(versions=vs))
            errors, _, _, _ = self.validate()
            self.assertTrue(any("git" in e for e in errors), (bad, errors))

    def test_local_git_url_allowed_unless_strict(self):
        for local in ("file:///srv/repos/shout", "/srv/repos/shout"):
            vs = [{"version": "0.1.0", "git": local,
                   "tag": "v0.1.0", "checksum": "0" * 16}]
            self.write("shout.json", entry(versions=vs))
            errors, _, _, _ = self.validate(strict=False)
            self.assertEqual(errors, [], local)
            errors, _, _, _ = self.validate(strict=True)
            self.assertTrue(any("strict" in e for e in errors), errors)

    def test_bad_checksum_rejected(self):
        for bad in ("0123", "0123456789ABCDEF", "zzzzzzzzzzzzzzzz", ""):
            vs = [{"version": "0.1.0", "git": "https://example.com/s.git",
                   "tag": "v0.1.0", "checksum": bad}]
            self.write("shout.json", entry(versions=vs))
            errors, _, _, _ = self.validate()
            self.assertTrue(any("checksum" in e for e in errors),
                            (bad, errors))

    def test_bad_tag_rejected_and_unconventional_tag_warns(self):
        vs = [{"version": "0.1.0", "git": "https://example.com/s.git",
               "tag": "bad tag", "checksum": "0" * 16}]
        self.write("shout.json", entry(versions=vs))
        errors, _, _, _ = self.validate()
        self.assertTrue(any("tag" in e for e in errors), errors)
        vs[0]["tag"] = "release-0.1.0"
        self.write("shout.json", entry(versions=vs))
        errors, warnings, _, _ = self.validate()
        self.assertEqual(errors, [])
        self.assertTrue(any("convention" in w for w in warnings), warnings)

    def test_schema_violations_rejected(self):
        cases = [
            {"name": "shout", "versions": []},                      # missing key
            dict(entry(), extra=1),                                  # unknown key
            entry(description=""),                                   # empty desc
            entry(description="x" * 201),                            # long desc
            entry(versions=[]),                                      # no versions
            entry(name="Shout"),                                     # bad name
            entry(name="9shout"),                                    # bad name
            entry(versions=[{"version": "0.1.0"}]),                  # missing keys
            entry(versions=[dict(entry()["versions"][0], yanked=True)]),
        ]
        for data in cases:
            self.write("shout.json", data)
            errors, _, _, _ = self.validate()
            self.assertTrue(errors, data)

    def test_unparseable_and_non_json_files_rejected(self):
        self.write("shout.json", "{not json")
        errors, _, _, _ = self.validate()
        self.assertTrue(any("parse" in e for e in errors), errors)
        os.remove(os.path.join(self.dir, "shout.json"))
        self.write("shout.txt", entry())
        errors, _, _, _ = self.validate()
        self.assertTrue(any(".json" in e for e in errors), errors)

    def test_empty_and_missing_index_rejected(self):
        errors, _, _, _ = self.validate()
        self.assertTrue(errors)
        errors, _, _, _ = vi.validate_index(
            os.path.join(self.dir, "nope"))
        self.assertTrue(errors)

    def test_shipped_index_is_valid_strict(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        errors, warnings, packages, versions = vi.validate_index(
            os.path.join(root, "index"), strict=True)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertGreaterEqual(packages, 17)
        self.assertGreaterEqual(versions, packages)


if __name__ == "__main__":
    unittest.main()
