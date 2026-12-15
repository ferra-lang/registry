# Contributing to the Ferra package index

The index is maintained by pull request. There is no upload API and
no account to create: if your package is a public git repository
with a `ferra.toml` at its root and a version tag, it can be listed.

## Publishing a new package

1. **Prepare the package repository.**
   - `ferra.toml` at the repository root, with `[package] name`
     matching the name you want to claim and a `[lib]` section.
   - The package must build with the current Ferra release
     (`ferra build` / `ferra check` in a consumer project).
   - Dependencies must be registry or git dependencies — path
     dependencies and branch-pinned git dependencies are not
     allowed in published packages (the same rule `ferra publish`
     enforces for the local registry).
   - Include a license file in your own repository. The index does
     not record licenses; consumers read them from your repo.
2. **Tag the release** in your repository, by convention
   `v<version>` (for example `v0.1.0`), and push the tag.
3. **Compute the checksum** of the tagged tree. The checksum is
   FNV-1a 64-bit over the sorted file list (relative path, NUL,
   file bytes, NUL per file), skipping `target/`, `.git` and
   hidden entries — identical to what `ferra publish` computes.
   The easiest way to get it today is a dry-run publish into a
   scratch local registry, which prints the checksum without
   writing anything:

   ```sh
   cd your-package
   ferra publish --dry-run
   ```
4. **Open a pull request** against this repository adding
   `index/<name>.json` (format: see README.md). One package per
   pull request.
5. **Validation must pass:**

   ```sh
   python3 tools/validate_index.py --strict
   python3 -m unittest discover -s tests
   ```

## Publishing a new version of an existing package

1. Bump `version` in `ferra.toml`, tag `v<new-version>`, push.
2. Compute the new checksum (step 3 above).
3. Open a pull request appending one object to the `versions`
   array in `index/<name>.json`, keeping ascending version order.
   Do not modify or remove earlier entries — published versions
   are immutable, and consumers' lockfiles pin them.

## Name policy

- First come, first served, but names that impersonate Ferra core
  packages, the Ferra project, or another author's package will be
  rejected or removed.
- Names must be valid Ferra package names (lowercase letter first,
  then lowercase letters, digits, `-`, `_`) and should describe
  what the package does. Empty placeholder packages ("name
  squatting") are not accepted: the tagged tree must contain a
  working library.
- Only the package's maintainers may add versions to its entry.
  If maintainership changes hands, say so in the pull request;
  a maintainer of this index will verify with the previous owner
  where possible.

## What maintainers check before merging

- `tools/validate_index.py --strict` passes (schema, duplicate
  names, semver, URL form, checksum form).
- The git URL is reachable and the tag exists
  (`git ls-remote <url> <tag>`).
- The tagged tree's `ferra.toml` name and version match the entry,
  it has no path/branch dependencies, and its recomputed checksum
  matches the entry.
- For a new package: the name policy above.

## Removing or yanking a version

Not supported in index v1. If a published version is broken,
publish a fixed version. If a version is dangerous (malicious or
legally problematic), open an issue or contact the maintainers —
removal is a maintainer decision, done by a commit that explains
itself, never silently.
