"""Behavior tests for the source-digest authoring guard."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import check_digest as guard

DOCS = Path(guard.__file__).resolve().parents[2]
PR, CX = DOCS / "foundations" / "PRINCIPLES.md", DOCS / "foundations" / "CONTEXT.md"
BASE = {
    "source_type": "book", "source_ref": "Example Book: A Subtitle",
    "coverage": "selective", "scope": "Chapters 1-3: https://example.com/book",
    "limitations": "Later chapters were outside this pass.", "prior_mediation": "none",
    "visibility": "public", "provenance": "Read from the public example text.",
}

def rel(folder: Path, target: Path, anchor: str) -> str:
    return f"{Path(os.path.relpath(target.resolve(), folder.resolve())).as_posix()}#{anchor}"

def digest(folder: Path, body: str | None = None, **opts: str) -> str:
    data = {**BASE, **{k: v for k, v in opts.items() if k in BASE}}
    if opts.get("quote"):
        data = {key: f'"{value}"' for key, value in data.items()}
    if body is None:
        pr = f"{PR.resolve().as_posix()}#extensible--open" if opts.get("absolute") else rel(folder, PR, "extensible--open")
        cx = f"{CX.resolve().as_posix()}#the-first-domain-engineering" if opts.get("absolute") else rel(folder, CX, "the-first-domain-engineering")
        body = (
            "## Claims\nEvidence: turn 2 | reader | challenges\n"
            "![skip](./PRINCIPLES.md#extensible--open)\n## Mapping\n"
            f"- [Extensible & Open]({pr})\n- [The First Domain: Engineering]({cx})\n"
            "## Verification\n"
        )
    return "---\n" + "\n".join(f"{key}: {data[key]}" for key in BASE) + f"\n---\n{body}"

def write(folder: Path, name: str = "example-digest.md", **opts: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(digest(folder, **opts), encoding="utf-8")
    return path

def cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        return guard.main(argv), out.getvalue(), err.getvalue()


class GuardTests(unittest.TestCase):
    def test_conversation_evidence_and_missing_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = write(root, source_type="conversation", visibility="private")
            original = path.read_text(encoding="utf-8")
            for old, new, reason in (
                ("Evidence:", "Quoted:", "locator | speaker | stance"),
                ("turn 2 | reader | challenges", "turn 2 | reader", "locator"),
                ("reader | challenges", "  | challenges", "speaker"),
                ("challenges", "challenges\nEvidence: turn 3 | user |  ", "stance"),
                ("coverage: selective", "", "missing front matter field coverage"),
                ("coverage: selective", "coverage: complete\ncoverage: selective", "duplicate"),
                ("---\n## Claims", "## Claims", "closing ---"),
                ("#extensible--open", "", "missing an anchor"),
            ):
                with self.subTest(reason):
                    path.write_text(original.replace(old, new), encoding="utf-8")
                    self.assertIn(reason, "\n".join(guard.check_file(path)))

    def test_unreadable_inputs_and_empty_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(cli([str(root)])[0], 1)
            self.assertEqual(cli([])[0], 1)
            path = write(root)
            with patch.dict(guard.FOUNDATIONS, {"CONTEXT.md": root / "missing"}):
                self.assertEqual(cli(["--list-headings"])[0], 1)
                self.assertEqual(cli([str(path)])[0], 1)
            path.write_bytes(b"\xff")
            self.assertEqual(cli([str(path)])[0], 1)

    def test_accepts(self) -> None:
        cases = [
            {}, {"source_type": "other", "coverage": "indirect"}, {"quote": "1"},
            {"visibility": "private", "absolute": "1"},
            {"source_type": "conversation", "visibility": "private", "absolute": "1"},
            {"coverage": "complete", "limitations": "An earlier pass did not read chapter 2. This reading is complete."},
        ]
        for opts in cases:
            with self.subTest(opts), tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(guard.check_file(write(Path(tmp), **opts)), [])

    def test_rejects(self) -> None:
        secret = "SECRET_LABEL"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            def links(folder: Path, kind: str) -> str:
                cx = rel(folder, CX, "the-first-domain-engineering")
                if kind == "abs":
                    return f"## Claims\n## Mapping\n- [Extensible & Open]({PR.resolve().as_posix()}#extensible--open)\n- [The First Domain: Engineering]({CX.resolve().as_posix()}#the-first-domain-engineering)\n## Verification\n"
                anchor = "extensible-open" if kind == "anchor" else "extensible--open"
                label = secret if kind == "label" else "Extensible & Open"
                href = f"{(folder / 'PRINCIPLES.md').resolve().as_posix()}#{anchor}" if kind == "fake" else rel(folder, PR, anchor)
                line = "" if kind == "gap" else f"- [{label}]({href})"
                tail = "~~~\n## Verification\n~~~\n" if kind == "fence" else "## Verification\n"
                return f"## Claims\n## Mapping\n{line}\n- [The First Domain: Engineering]({cx})\n{tail}"

            specs = [
                ("talk", "visibility to private", "page", {"source_type": "conversation"}),
                ("git", "Git checkout", "page", {"visibility": "private", "git": "1"}),
                ("anchor", "not a live heading", "anchor", {}),
                ("label", 'live heading "Extensible & Open"', "label", {}),
                ("fake", "does not resolve", "fake", {"visibility": "private"}),
                ("abs", "absolute path", "abs", {}),
                ("gap", "missing a verbatim link to foundations/PRINCIPLES.md", "gap", {}),
                ("fence", "missing heading ## Verification", "fence", {}),
            ]
            for name, phrase, kind, opts in specs:
                with self.subTest(name):
                    folder = base / "secret-checkout" / name
                    folder.mkdir(parents=True)
                    if opts.get("git"):
                        (folder / ".git").mkdir()
                    path = folder / "example-digest.md"
                    path.write_text(digest(folder, links(folder, kind), **{key: value for key, value in opts.items() if key in BASE}), encoding="utf-8")
                    blob = "\n".join(guard.check_file(path))
                    self.assertIn(phrase, blob)
                    self.assertTrue(secret not in blob and "secret-checkout" not in blob)
            fence = base / "secret-checkout" / "fence"
            ok = f"## Claims\n## Mapping\n- [Extensible & Open]({rel(fence, PR, 'extensible--open')})\n- [The First Domain: Engineering]({rel(fence, CX, 'the-first-domain-engineering')})\n```\n[{secret}](./PRINCIPLES.md#nope)\n```\n## Verification\n"
            self.assertEqual(guard.check_file(write(fence, body=ok)), [])
            bad = {"source_type": "podcast", "source_ref": "TODO", "coverage": "partial", "scope": "|", "limitations": '""', "prior_mediation": "[Author]", "visibility": "secret-mode", "provenance": "---"}
            folder = base / "fields"
            text = "---\n" + "\n".join(f"{key}: {value}" for key, value in bad.items()) + "\nnote: SuperSecretValue\n  indented: x\n---\n" + links(folder, "page")
            path = write(folder, "broken-digest.md")
            path.write_text(text, encoding="utf-8")
            blob = "\n".join(guard.check_file(path))
            for phrase in (
                "must be book, conversation, other", "looks like a placeholder",
                "must be complete, selective, indirect, unavailable",
                "nonempty single line", "must be private, public",
                "unknown front matter field", "not a bare field",
            ):
                with self.subTest(phrase):
                    self.assertIn(phrase, blob)
            self.assertFalse(any(hidden in blob for hidden in ("SuperSecretValue", "podcast", "partial", "secret-mode", "TODO")))
            (folder / "open-digest.md").write_text("\n" + digest(folder), encoding="utf-8")
            self.assertIn("missing opening", "\n".join(guard.check_file(folder / "open-digest.md")))

    def test_cli(self) -> None:
        code, out, err = cli(["--list-headings"])
        self.assertEqual((code, err), (0, ""))
        self.assertTrue("#extensible--open" in out and "#the-first-domain-engineering" in out and str(PR) not in out)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root, "ok-digest.md")
            (root / "notes.md").write_text("SECRET_NOTES\n", encoding="utf-8")
            (root / ".bad-digest.md").write_text("HIDDEN_SECRET\n", encoding="utf-8")
            (root / "alias-digest.md").symlink_to(root / "notes.md")
            code, out, err = cli([str(root)])
            self.assertEqual(code, 0, err)
            self.assertTrue("OK: 1 digest;" in out and "SECRET_NOTES" not in out + err)
            code, _, err = cli([str(root / "private-folder" / "gone-digest.md")])
            self.assertIn("gone-digest.md does not exist", err)
            self.assertNotIn("private-folder", err)
            code, out, err = cli([str(write(root, "bad-digest.md", source_ref="PrivateRef TODO item"))])
            self.assertIn("AUTHORING GUARD FAILED", err)
            self.assertNotIn("PrivateRef", out + err)
            self.assertEqual(out, "")
