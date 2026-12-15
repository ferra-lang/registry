# Ferra Package Registry

The canonical package index for the [Ferra programming language](https://github.com/ferra-lang/ferra).

This repository stores package metadata only. Package source remains in its own Git repository, while the index maps package names and versions to immutable Git tags and checksums.

## Design

- Static and auditable: one JSON document per package.
- Decentralized: package code stays in the publisher's repository.
- Reproducible: every release points to an immutable tag and checksum.
- Lightweight: no registry server, account system, or upload API.

## Usage

```sh
git clone https://github.com/ferra-lang/registry.git ~/.ferra/registry-index
ferra add json
ferra add json --version ^0.1.0
ferra build
```

Use a different index clone with `--index`:

```sh
ferra add json --index /path/to/registry-index
```

## Index format

Package records live at `index/<name>.json`:

```json
{
  "name": "json",
  "description": "JSON support for Ferra.",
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

Published versions are immutable. Add a new version entry instead of editing or removing an existing release.

## Validation

The validator uses Python's standard library and requires no third-party dependencies:

```sh
python tools/validate_index.py --strict
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for publishing requirements and review rules.

## License

See [LICENSE](LICENSE).
