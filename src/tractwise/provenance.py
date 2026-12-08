"""Provenance: hashes, raw-download manifest, and auto-generated doc blocks."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tractwise import paths

MANIFEST_JSONL = "manifest.jsonl"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def redact_url(url: str) -> str:
    """Never persist API keys."""
    return re.sub(r"([?&])key=[^&]*", r"\1key=REDACTED", url)


def manifest_path() -> Path:
    paths.RAW_DIR.mkdir(parents=True, exist_ok=True)
    return paths.RAW_DIR / MANIFEST_JSONL


def append_manifest(entry: dict[str, Any]) -> None:
    entry = dict(entry)
    entry.setdefault("retrieved_utc", now_utc())
    if "url" in entry:
        entry["url"] = redact_url(entry["url"])
    with open(manifest_path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


def ensure_manifest_entry(dataset: str, url: str, path: Path, **extra: Any) -> None:
    """Record a file fetched outside the managed fetchers (manual curl, etc.) if not already listed."""
    digest = sha256_file(path)
    if any(e.get("sha256") == digest and e.get("dataset") == dataset for e in read_manifest()):
        return
    append_manifest({"dataset": dataset, "url": url, "bytes": path.stat().st_size, "sha256": digest,
                     "file": str(path.relative_to(paths.ROOT)), **extra})


def read_manifest() -> list[dict[str, Any]]:
    p = manifest_path()
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def replace_auto_block(path: Path, name: str, body: str, *, header: str = "") -> None:
    """Insert or replace `<!-- BEGIN AUTO: name --> ... <!-- END AUTO: name -->` in a markdown file."""
    begin = f"<!-- BEGIN AUTO: {name} -->"
    end = f"<!-- END AUTO: {name} -->"
    block = f"{begin}\n{body.rstrip()}\n{end}"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.is_file() else header
    pat = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.DOTALL)
    if pat.search(text):
        text = pat.sub(lambda _m: block, text)
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    path.write_text(text, encoding="utf-8")


def write_data_manifest_block() -> None:
    """Summarize raw-download provenance into docs/data_manifest.md (committed)."""
    entries = read_manifest()
    groups: dict[str, list[dict[str, Any]]] = {}
    for e in entries:
        groups.setdefault(e.get("dataset", "unknown"), []).append(e)
    lines = ["| Dataset | Files | Earliest retrieval (UTC) | Latest retrieval (UTC) | Base URL (query string and key omitted) |",
             "|---|---|---|---|---|"]
    for ds, es in sorted(groups.items()):
        ts = sorted(e["retrieved_utc"] for e in es)
        lines.append(f"| {ds} | {len(es)} | {ts[0]} | {ts[-1]} | `{es[0].get('url', '').split('?')[0]}` |")
    lines.append("")
    lines.append("Per-file URL, retrieval time, byte count and SHA-256 are in `data/raw/manifest.jsonl` "
                 "(local, gitignored because it can be large). Re-run `tractwise fetch` to regenerate.")
    replace_auto_block(
        paths.DOCS_DIR / "data_manifest.md",
        "raw-download-summary",
        "\n".join(lines),
        header="# Data manifest\n\nProvenance for every external dataset (spec Section 13).\n",
    )
