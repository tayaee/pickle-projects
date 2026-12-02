#!/usr/bin/env python3
"""Embed the real .kiro artifacts and root terminal files into index.html.

The page has to be one self-contained file, but the .kiro folder must stay a
real folder so it can be read like a Kiroween submission. This script keeps
both true: it reads the files on disk and rewrites the FILE_DATA block between
the __FILES_START__ / __FILES_END__ markers.

Run from anywhere:  python3 tools/embed_files.py
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

SOURCES = [
    ("AUTOEXEC.BAT", "bat"),
    ("GHOSTS.LOG", "log"),
    ("README.TXT", "text"),
    (".kiro/README.md", "text"),
    (".kiro/specs/app-spec.md", "spec"),
    (".kiro/steering/theme.md", "steering"),
    (".kiro/hooks/exorcise-guard.json", "hook"),
    (".kiro/hooks/hex-seal.json", "hook"),
    (".kiro/hooks/spec-sync.json", "hook"),
]

START = "/*__FILES_START__*/"
END = "/*__FILES_END__*/"


def main():
    data = {}
    for rel, kind in SOURCES:
        path = ROOT / rel
        if not path.exists():
            raise SystemExit("missing: %s" % path)
        body = path.read_text(encoding="utf-8").rstrip("\n")
        data[rel.lower()] = {"path": rel, "kind": kind, "body": body}

    # "</" would close the script tag early; "\/" is the same character in JS.
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    block = START + "\nvar FILE_DATA = " + payload + ";\n" + END

    index = ROOT / "index.html"
    html = index.read_text(encoding="utf-8")
    new, count = re.subn(
        re.escape(START) + r".*?" + re.escape(END),
        lambda m: block,
        html,
        flags=re.S,
    )
    if count != 1:
        raise SystemExit("expected exactly one marker block, found %d" % count)
    index.write_text(new, encoding="utf-8")
    total = sum(len(v["body"]) for v in data.values())
    print("embedded %d files, %d chars -> %s" % (len(data), total, index))


if __name__ == "__main__":
    main()
