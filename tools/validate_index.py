#!/usr/bin/env python3
"""Validate the Ferra static package index.

Usage:
    python3 tools/validate_index.py [--strict] [INDEX_DIR]

INDEX_DIR defaults to ``index/`` next to this script's repository
root. Each entry is one JSON file ``index/<name>.json``:

    {
      "name": "json",
      "description": "JSON parser, accessors, serialiser, builder.",
      "versions": [
        {
          "version": "0.1.0",
          "git": "https://github.com/ferra-lang/json.git",
          "tag": "v0.1.0",
          "checksum": "6bed3ad3dda9bcc1"
        }
      ]
    }

Checks (all errors are collected and printed; exit 1 if any):

* every file in the index directory is ``<name>.json`` and parses
  as a JSON object with exactly the keys ``name``, ``description``
  and ``versions`` (no unknown keys);
* ``name`` is a valid Ferra package name (starts with a lowercase
  letter; then lowercase letters, digits, ``-`` or ``_``) and
  matches the file name; duplicate names across files are errors;
* ``description`` is a non-empty string of at most 200 characters;
* ``versions`` is a non-empty list; each entry is an object with
  exactly the keys ``version``, ``git``, ``tag`` and ``checksum``;
* ``version`` is strict semver ``MAJOR.MINOR.PATCH`` (no leading
  zeroes, no pre-release/build suffixes in index v1); versions
  within one package are unique and listed in ascending order;
* ``git`` is a well-formed git URL: ``https://<host>/<path>.git``
  or ``git@<host>:<path>.git``. Local forms (``file:///abs/path``
  and absolute paths) are accepted for offline mirrors and test
  fixtures unless ``--strict`` is given (CI for the public index
  runs with ``--strict``);
* ``tag`` is a non-empty string without whitespace or ``~^:?*[``
  and does not start with ``-`` or ``.`` or end with ``.lock``;
  by convention it is ``v<version>`` (a different tag is a
  warning, not an error);
* ``checksum`` is the Ferra package checksum: 16 lowercase hex
  characters (FNV-1a 64-bit over the package tree, the same
  algorithm ``ferra publish`` uses; see README.md).

Standard library only.
"""

import json
import os
import re
import sys

NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
CHECKSUM_RE = re.compile(r"^[0-9a-f]{16}$")
HTTPS_GIT_RE = re.compile(r"^https://[A-Za-z0-9.-]+(?::[0-9]+)?/[^\s]+\.git$")
SSH_GIT_RE = re.compile(r"^git@[A-Za-z0-9.-]+:[^\s]+\.git$")
FILE_GIT_RE = re.compile(r"^file:///[^\s]+$")
ABS_PATH_RE = re.compile(r"^/[^\s]+$")


def parse_semver(text):
    m = SEMVER_RE.match(text) if isinstance(text, str) else None
    if not m:
        return None
    return tuple(int(g) for g in m.groups())


def check_git_url(url, strict):
    """Return an error string, or None when the URL form is OK."""
    if not isinstance(url, str) or not url:
        return "git must be a non-empty string"
    if any(c.isspace() for c in url):
        return "git URL must not contain whitespace"
    if HTTPS_GIT_RE.match(url) or SSH_GIT_RE.match(url):
        return None
    if FILE_GIT_RE.match(url) or ABS_PATH_RE.match(url):
        if strict:
            return ("local git URL %r is not allowed in the public "
                    "index (--strict); use https:// or git@" % url)
        return None
    return ("git URL %r is not a recognised form "
            "(https://<host>/<path>.git or git@<host>:<path>.git)" % url)


def check_tag(tag):
    if not isinstance(tag, str) or not tag:
        return "tag must be a non-empty string"
    if any(c.isspace() for c in tag) or any(c in "~^:?*[" for c in tag):
        return "tag %r contains characters git forbids in refs" % tag
    if tag.startswith("-") or tag.startswith(".") or tag.endswith(".lock"):
        return "tag %r is not a valid git ref name" % tag
    if ".." in tag or "//" in tag:
        return "tag %r is not a valid git ref name" % tag
    return None


def validate_entry(path, data, strict, errors, warnings):
    """Validate one parsed index entry; append problems to lists."""
    where = os.path.basename(path)
    if not isinstance(data, dict):
        errors.append("%s: top level must be a JSON object" % where)
        return None
    keys = set(data.keys())
    expected = {"name", "description", "versions"}
    if keys != expected:
        errors.append(
            "%s: keys must be exactly %s, got %s"
            % (where, sorted(expected), sorted(keys)))
        return None
    name = data["name"]
    if not isinstance(name, str) or not NAME_RE.match(name):
        errors.append("%s: invalid package name %r" % (where, name))
        return None
    stem = os.path.basename(path)[:-len(".json")]
    if stem != name:
        errors.append(
            "%s: file name does not match package name %r" % (where, name))
    desc = data["description"]
    if not isinstance(desc, str) or not desc.strip():
        errors.append("%s: description must be a non-empty string" % where)
    elif len(desc) > 200:
        errors.append("%s: description is longer than 200 characters" % where)
    versions = data["versions"]
    if not isinstance(versions, list) or not versions:
        errors.append("%s: versions must be a non-empty list" % where)
        return name
    seen = set()
    prev = None
    for i, entry in enumerate(versions):
        at = "%s: versions[%d]" % (where, i)
        if not isinstance(entry, dict):
            errors.append("%s must be an object" % at)
            continue
        ekeys = set(entry.keys())
        eexpected = {"version", "git", "tag", "checksum"}
        if ekeys != eexpected:
            errors.append(
                "%s keys must be exactly %s, got %s"
                % (at, sorted(eexpected), sorted(ekeys)))
            continue
        ver = parse_semver(entry["version"])
        if ver is None:
            errors.append(
                "%s version %r is not strict semver MAJOR.MINOR.PATCH"
                % (at, entry["version"]))
        else:
            if ver in seen:
                errors.append("%s duplicate version %s" % (at, entry["version"]))
            seen.add(ver)
            if prev is not None and ver < prev:
                errors.append(
                    "%s versions must be listed in ascending order" % at)
            prev = ver
        err = check_git_url(entry["git"], strict)
        if err:
            errors.append("%s %s" % (at, err))
        err = check_tag(entry["tag"])
        if err:
            errors.append("%s %s" % (at, err))
        elif ver is not None and entry["tag"] != "v" + entry["version"]:
            warnings.append(
                "%s tag %r does not follow the v<version> convention"
                % (at, entry["tag"]))
        if not isinstance(entry["checksum"], str) or not CHECKSUM_RE.match(
                entry["checksum"]):
            errors.append(
                "%s checksum %r must be 16 lowercase hex characters "
                "(FNV-1a 64-bit package checksum)"
                % (at, entry["checksum"]))
    return name


def validate_index(index_dir, strict=False):
    """Return (errors, warnings, package_count, version_count)."""
    errors = []
    warnings = []
    if not os.path.isdir(index_dir):
        return (["index directory %s does not exist" % index_dir],
                warnings, 0, 0)
    names = {}
    version_count = 0
    files = sorted(os.listdir(index_dir))
    if not files:
        errors.append("%s: index directory is empty" % index_dir)
    for fname in files:
        path = os.path.join(index_dir, fname)
        if not os.path.isfile(path):
            errors.append("%s: not a regular file" % fname)
            continue
        if not fname.endswith(".json"):
            errors.append(
                "%s: index files must be named <package>.json" % fname)
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            errors.append("%s: cannot parse JSON: %s" % (fname, exc))
            continue
        name = validate_entry(path, data, strict, errors, warnings)
        if name is not None:
            if name in names:
                errors.append(
                    "duplicate package name %r in %s and %s"
                    % (name, names[name], fname))
            else:
                names[name] = fname
            if isinstance(data, dict) and isinstance(
                    data.get("versions"), list):
                version_count += len(data["versions"])
    return errors, warnings, len(names), version_count


def main(argv):
    strict = False
    args = []
    for arg in argv[1:]:
        if arg == "--strict":
            strict = True
        elif arg in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            args.append(arg)
    if len(args) > 1:
        print("usage: validate_index.py [--strict] [INDEX_DIR]",
              file=sys.stderr)
        return 2
    if args:
        index_dir = args[0]
    else:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        index_dir = os.path.join(root, "index")
    errors, warnings, packages, versions = validate_index(index_dir, strict)
    for warning in warnings:
        print("warning: %s" % warning)
    for error in errors:
        print("error: %s" % error)
    if errors:
        print("FAIL: %d error(s) in %s" % (len(errors), index_dir))
        return 1
    print("OK: %d package(s), %d version(s) in %s%s"
          % (packages, versions, index_dir,
             " (strict)" if strict else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
