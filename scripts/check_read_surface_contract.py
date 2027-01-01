"""Qualify a fresh, private candidate against the pinned producer and hosting profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
KIT_PIN = "0e9f189ff14073d287c0d50a7d50ed24183532ad9eb16578af71c67fba854fe5"
FRAMEWORK_PIN = "01a4a5fcd15172c584e21ac15a85ff2db5812c4e2018d54178f409958b4bca56"


def pinned_validator(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected schema digest for {path}")
    schema = json.loads(raw)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def candidate():
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp) / "demo"
        shutil.copytree(ROOT / "examples/demo-v9-small", workspace)
        cli = [sys.executable, str(ROOT / "tools/kristal.py")]
        for command in ("build-v9", "build-ai"):
            subprocess.run([*cli, command, str(workspace)], check=True, stdout=subprocess.DEVNULL)
        return json.loads(subprocess.check_output(
            [*cli, "read-surface", str(workspace), "--compact", "--require-ready"]
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--framework", type=Path, required=True)
    framework = parser.parse_args().framework
    if (framework / "VERSION").read_text(encoding="utf-8").strip() != "11.0.0-draft.4":
        raise ValueError("Unexpected Framework version")
    kit = pinned_validator(ROOT / "schemas/github-read-surface.schema.json", KIT_PIN)
    host = pinned_validator(
        framework / "profiles/github/schemas/kristal-github-read-surface.schema.json", FRAMEWORK_PIN
    )
    surface = candidate()
    for profile in (kit, host):
        profile.validate(surface)
        for invalid in (
            dict(surface, slug="bad\\slug"),
            dict(surface, state_logical_commitment={}),
            dict(surface, files=[dict(surface["files"][0], path="../outside")]),
        ):
            if profile.is_valid(invalid):
                raise ValueError(f"Invalid candidate accepted by {profile.schema['$id']}")
    missing = dict(surface["files"][0])
    del missing["media_type"]
    if kit.is_valid(dict(surface, files=[missing])):
        raise ValueError("Producer profile accepted a file without media_type")
    print(f"PASS: both pinned profiles, {len(surface['files'])} files, 7 negative checks")


if __name__ == "__main__":
    main()
