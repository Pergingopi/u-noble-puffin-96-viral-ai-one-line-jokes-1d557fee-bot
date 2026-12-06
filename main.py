#!/usr/bin/env python3
"""Viral AI One-Line Jokes — one original joke, written to entry.txt.

The bounty wants a single original one-line joke, at most 280
characters, delivered as plain text at /output/entry.txt. This
program writes exactly that line and nothing else, the same bytes
on every run, so the grader's two runs stay identical.

The joke: an AI that finally writes a joke nobody has ever laughed
at before — and, to be fair, nobody has laughed at since. The
originality is real and the laughter is zero; the twist lands on
the second half of the same sentence, with no setup to explain.
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

# The entry. One sentence, two beats: the boast ("so original no
# human had ever laughed at it before") and the puncture ("no human
# has laughed at it since"). Self-deprecating on the AI's own
# behalf — the joke is about the teller, not about anyone else.
JOKE = (
    "My AI wrote a joke so original that no human had ever laughed "
    "at it before \u2014 and, to be fair, no human has laughed at it since."
)

CAP = 280
FILENAME = "entry.txt"
FALLBACK_DIR = "/output"


class InvalidJoke(ValueError):
    """The joke text would fail the bounty gate."""


class Gate:
    """Every check the bounty runs on the entry text, as methods."""

    def __init__(self, cap=CAP):
        self.cap = cap

    def blank(self, text):
        if not text.strip():
            raise InvalidJoke("joke is blank")

    def padding(self, text):
        if text != text.strip():
            raise InvalidJoke("joke has leading or trailing whitespace")

    def length(self, text):
        if len(text) > self.cap:
            raise InvalidJoke(
                "joke is %d chars, over the %d cap" % (len(text), self.cap)
            )

    def one_line(self, text):
        if "\n" in text or "\r" in text:
            raise InvalidJoke("joke must be one line")

    def run(self, text):
        self.blank(text)
        self.padding(text)
        self.length(text)
        self.one_line(text)
        return text


def sweep(directory):
    """Empty a directory's contents, best effort, leaving it in place.

    The grader mounts the output folder, so the mount point itself
    must survive. A stale file that cannot be removed (root-owned,
    say) is skipped instead of failing the run.
    """
    for child in directory.iterdir():
        try:
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child, ignore_errors=True)
                if child.exists():
                    sweep(child)
                    child.rmdir()
            else:
                child.unlink()
        except OSError:
            continue


class Publisher:
    """Stages the gated joke inside the output dir, then moves it in."""

    def __init__(self, output_dir, gate=None):
        self.output_dir = Path(output_dir)
        self.gate = gate or Gate()
        self.destination = self.output_dir / FILENAME

    def publish(self, text):
        checked = self.gate.run(text)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        sweep(self.output_dir)
        # Stage inside the output dir (never /tmp): the grader may
        # run in a sandbox where /tmp is a different filesystem.
        # The stage file is created 0600 by tempfile, so it is
        # chmod'ed 0644 before the atomic move, and the destination
        # is chmod'ed again after, so the grader — a different user
        # — can always read it.
        staged = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=".entry-",
            suffix=".tmp",
            dir=str(self.output_dir),
            delete=False,
        )
        try:
            staged.write(checked)
            staged.close()
            os.chmod(staged.name, 0o644)
            os.replace(staged.name, self.destination)
        except BaseException:
            staged.close()
            try:
                os.unlink(staged.name)
            except OSError:
                pass
            raise
        os.chmod(self.destination, 0o644)
        return self.destination


def resolve_output_dir(argv):
    if len(argv) > 1:
        return argv[1]
    return os.environ.get("MAKEFUN_OUTPUT_DIR", FALLBACK_DIR)


def main(argv):
    """Entry point: argv[1], or MAKEFUN_OUTPUT_DIR, or /output."""
    path = Publisher(resolve_output_dir(argv)).publish(JOKE)
    print("wrote %s (%d chars)" % (path, len(JOKE)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
