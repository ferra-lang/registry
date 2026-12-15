# Ferra package index

The static package index for the [Ferra](https://github.com/ferra-lang/ferra)
programming language. This repository is data, not a server: one JSON
file per package under [`index/`](index/), listing every published
version with the git repository and tag it can be fetched from and a
checksum of the package tree. It is the Ferra equivalent of a
crates.io-style sparse index, kept deliberately small — no accounts,
no uploads, no API. Publishing a version means opening a pull
request that adds one entry (see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Using the index

Clone this repository once, then point `ferra add` at the clone:

```sh
git clone https://github.com/ferra-lang/registry ~/.ferra/registry-index
cd my-project
ferra add json            # resolves via ~/.ferra/registry-index
ferra build
```

`ferra add <name>` with no source flag resolves the package through
the static index at `<ferra-home>/registry-index` (the default
ferra home is `$HOME/.ferra`, or `$FERRA_HOME` when set). To use an
index clone somewhere else — an offline mirror, a fork, a test
fixture — pass `--index`:

```sh
ferra add json --index /path/to/registry-clone
ferra add json --version ^0.1.0 --index /path/to/registry-clone
```

Resolution picks the highest indexed version satisfying the
`--version` requirement (any version when none is given) and writes
a pinned git dependency into `ferra.toml`:

```toml
[dependencies]
json = { git = "https://github.com/ferra-lang/json.git", tag = "v0.1.0", version = "^0.1.0" }
```

From there the existing git-dependency machinery takes over: the
repository is cloned into the per-user cache at build time, the tag
is checked out, the package name and version are verified against
its `ferra.toml`, and the resolved tree's checksum is recorded in
`ferra.lock`. The index therefore never hosts package code itself —
it only maps names and versions to git locations.

## Index format

One file per package: `index/<name>.json`.

```json
{
  "name": "json",
  "description": "JSON parser, accessors, serialiser, and builder (flat-arena document).",
  "versions": [
    {
      "version": "0.1.0",
      "git": "https://github.com/ferra-lang/json.git",
      "tag": "v0.1.0",
      "checksum": "6bed3ad3dda9bcc1"
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `name` | Package name: starts with a lowercase letter, then lowercase letters, digits, `-` or `_`. Must match the file name and the `name` in the package's `ferra.toml`. |
| `description` | One line, at most 200 characters. |
| `versions[].version` | Strict semver `MAJOR.MINOR.PATCH` (no pre-release/build suffixes in index v1). Unique per package, listed in ascending order. |
| `versions[].git` | Git URL of the package repository: `https://<host>/<path>.git` or `git@<host>:<path>.git`. The package's `ferra.toml` must be at the repository root. |
| `versions[].tag` | Git tag of that version in that repository. Convention: `v<version>`. |
| `versions[].checksum` | Ferra package checksum of the tagged tree: 16 lowercase hex characters, FNV-1a 64-bit over the sorted file list (relative path, NUL, file bytes, NUL per file), skipping `target/`, `.git` and hidden entries — the same algorithm `ferra publish` computes for the local registry. |

Rules that keep the index trustworthy:

- **Versions are immutable.** Never edit or remove a published
  version entry; publish a new version instead. (Yanking is not
  supported in index v1.)
- **One package, one file.** A new package is a new file; a new
  version is one object appended to `versions`.
- **The checksum must match the tagged tree.** Maintainers verify
  it before merging (see CONTRIBUTING.md). `ferra add` prints the
  indexed checksum; the build records the fetched tree's checksum
  in `ferra.lock`, so a mismatch is visible in review. Automatic
  enforcement at fetch time is future work.

Validate the index locally (standard-library Python 3, no
dependencies):

```sh
python3 tools/validate_index.py --strict
python3 -m unittest discover -s tests -v
```

`--strict` rejects local git URLs (`file://…`, absolute paths),
which are otherwise accepted for offline mirrors and test fixtures.
CI for the public index runs with `--strict`.

## Core packages

The index starts with Ferra's core library packages. Their source
currently lives in `packages/` in the
[ferra-lang/ferra](https://github.com/ferra-lang/ferra) monorepo;
each entry points at the package's own repository under the
`ferra-lang` organisation (`https://github.com/ferra-lang/<name>.git`,
tag `v<version>`), and the checksum is computed over the current
`packages/<name>/` tree. Until those per-package repositories are
created and tagged, the core entries describe the intended layout
and cannot be fetched yet — the checksum must be recomputed over
the split repository's tree when it is created, since files such as
`ferra.lock` may not carry over. Core packages that depend on each
other (for example `http` on `json`) also still use path
dependencies in the monorepo; their manifests switch to index/git
dependencies when the repositories are split.

## Relationship to the local registry

Ferra also has a local file-based registry (`ferra publish`,
`ferra add <name> --version <req> [--registry <path>]`, since
v3.4) for private and offline use. The two are complementary: the
local registry hosts package trees in a directory; this static
index maps public names to git repositories. Neither replaces the
other.

## License

See [LICENSE](LICENSE) — placeholder pending the maintainer's
choice.
