#!/usr/bin/env python3
"""Write the winning advice line to the grader's output file.

Reads entry_line.txt from this script's own directory, validates it
(UTF-8 text, a single line, exactly one sentence, 1-120 characters),
writes it atomically to $MAKEFUN_OUTPUT_DIR/entry.txt (default
/output/entry.txt), and verifies the written file is byte-identical to
the source, including a sha256 comparison.
Stdlib only. No network, no secrets, reads nothing outside this repo.
"""

import hashlib
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def main():
    source = HERE / "entry_line.txt"
    try:
        raw = source.read_bytes()
    except OSError as exc:
        fail(f"cannot read entry_line.txt: {exc}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        fail("entry_line.txt is not valid UTF-8")
    line = text.strip()
    if not line:
        fail("entry is empty or only whitespace")
    if "\n" in line or "\r" in line:
        fail("entry must be a single line")
    if line.count(".") != 1 or not line.endswith("."):
        fail("entry must be exactly one sentence ending with a period")
    if "?" in line or "!" in line:
        fail("entry must be exactly one sentence (no ? or !)")
    if not 1 <= len(line) <= 120:
        fail(f"entry is {len(line)} characters, must be 1-120")
    source_hash = hashlib.sha256(raw).hexdigest()
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output") or "/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    # The grader reads our outputs as a different user, so the output
    # directory must be readable and enterable by any user (0755).
    # Guarded: a chmod failure must not break the write path.
    try:
        os.chmod(out_dir, 0o755)
    except OSError:
        pass
    target = out_dir / "entry.txt"
    # Atomic write: a crash mid-write must never leave a partial entry.
    fd, tmp_name = tempfile.mkstemp(dir=out_dir, prefix=".entry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
        # mkstemp creates the temp file mode 0600 and os.replace keeps
        # that mode, which made entry.txt unreadable to the grader.
        # Set 0644 on the temp file before the rename, and again on the
        # target after it, so the delivered file is world-readable.
        try:
            os.chmod(tmp_name, 0o644)
        except OSError:
            pass
        os.replace(tmp_name, target)
        try:
            os.chmod(target, 0o644)
        except OSError:
            pass
    except OSError as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        fail(f"cannot write {target}: {exc}")
    written = target.read_bytes()
    if written != raw:
        fail("verification failed: entry.txt differs from entry_line.txt")
    written_hash = hashlib.sha256(written).hexdigest()
    if written_hash != source_hash:
        fail("verification failed: sha256 mismatch after write")
    # Report the delivered permissions too: the grader reads entry.txt
    # as a different user, so 0644 / 0755 is part of the contract.
    target_mode = oct(os.stat(target).st_mode & 0o777)
    dir_mode = oct(os.stat(out_dir).st_mode & 0o777)
    print(
        f"wrote {target} ({len(line)} characters, sha256 {source_hash[:16]}..., "
        f"mode {target_mode}, dir mode {dir_mode})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
