import runpy
import tempfile
import unittest
from pathlib import Path

importer = runpy.run_path(str(Path(__file__).with_name("import-book.py")))
rewrite_links = importer["rewrite_links"]
check = runpy.run_path(str(Path(__file__).with_name("check-book-links.py")))["check"]


class BookLinksTest(unittest.TestCase):
    def test_preview_pins_source_and_omits_the_release_pdf(self):
        book = "k8s-worksheet"
        cfg = dict(importer["BOOKS"][book], parts=[])
        cfg.pop("preview_commit", None)
        build_index = importer["build_index"]
        self.assertEqual(importer["source_ref"](cfg), cfg["release"])
        self.assertIn(cfg["pdf"], build_index(book, cfg, [], "abc1234", "2026-12-26"))
        cfg["preview_commit"] = "main"
        with self.assertRaisesRegex(SystemExit, "full Git commit ID"):
            importer["source_ref"](cfg)
        commit = cfg["preview_commit"] = "a" * 40
        self.assertEqual(importer["source_ref"](cfg), commit)
        index = build_index(book, cfg, [], commit[:7], "2026-12-26")
        self.assertIn(f"/compare/{cfg['release']}...{commit}", index)
        self.assertNotIn(cfg["pdf"], index)

    def test_generated_book_detects_edits_missing_pages_and_extra_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            expected, actual = Path(tmp) / "source", Path(tmp) / "site"
            for root in (expected, actual):
                (root / "chapter").mkdir(parents=True)
                (root / "chapter/index.md").write_text("Original")
                (root / "_index.md").write_text("Index")
            compare = importer["differences"]
            self.assertEqual(compare(expected, actual), [])
            (actual / "chapter/index.md").write_text("Local edit")
            (actual / "_index.md").unlink()
            (actual / "extra.md").touch()
            self.assertEqual(compare(expected, actual),
                             [Path("_index.md"), Path("chapter/index.md"), Path("extra.md")])

    def test_import_resolves_source_paths_and_preserves_literal_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "chapters/ch01.md"
            exam = root / "exams/l1/exam.md"
            for path in (source, exam):
                path.parent.mkdir(parents=True)
                path.touch()
            def rewrite(text):
                return rewrite_links(text, "agentic-engineering", {"ch01": "agent-loop"}, source, root)
            relref = '{{< relref "/books/agentic-engineering/agent-loop" >}}'
            release = importer["BOOKS"]["agentic-engineering"]["release"]
            self.assertEqual(rewrite('[Trace](../chapters/ch01.md#trace-2)'), f'[Trace]({relref}#trace-2)')
            self.assertEqual(rewrite('[exam]: ../exams/l1/exam.md "L1"'),
                             f'[exam]: https://github.com/sanketsudake/agentic-engineering/blob/{release}/exams/l1/exam.md "L1"')
            self.assertIn(f'/tree/{release}/exams/l1', rewrite('[file list](../exams/l1/)'))
            literal = ('[Here](#questions) [Site](/books/) [Docs](https://example.org/a_(b)?x=1#term)\n'
                       '`[sample](wrong.md)`\n```md\n[sample](wrong.md)\n```\n')
            self.assertEqual(rewrite(literal), literal)
            with self.assertRaisesRegex(ValueError, "missing repository target"):
                rewrite('[missing](missing.md)')

    def test_reading_guide_links_to_chapters_and_pinned_flow_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "chapters").mkdir()
            (root / "chapters/ch01.md").touch()
            (root / "chapters/appendices.md").touch()
            (root / "FLOWS.md").touch()
            readme = root / "README.md"
            readme.write_text("# Title\n\n## How to use this edition\n\n"
                              "[Start](chapters/ch01.md#first)\n\n## Chapters\n\nOther content\n")
            slugs = {"ch01": "intro", "appendices": "appendices"}
            guide = importer["k8s_reading_guide"](root, slugs)
            ref = importer["source_ref"](importer["BOOKS"]["k8s-worksheet"])
            self.assertIn('{{< relref "/books/k8s-worksheet/intro" >}}#first', guide)
            self.assertIn(f"/blob/{ref}/FLOWS.md#find-a-flow-by-symptom", guide)
            self.assertNotIn("Other content", guide)

    def test_build_rejects_a_missing_rendered_fragment(self):
        with tempfile.TemporaryDirectory() as tmp:
            public = Path(tmp).resolve()
            page = public / "books/demo/index.html"
            page.parent.mkdir(parents=True)
            page.write_text('<link rel="canonical" href="https://example.org/books/demo/">'
                            '<h2 id="practice">Practice</h2><a href="#typo">Go</a>')
            with self.assertRaisesRegex(ValueError, "missing heading"):
                check(public)
            page.write_text(page.read_text().replace("#typo", "#practice"))
            check(public)

    def test_diagram_bundle_loads_on_the_commit_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            public = Path(tmp).resolve()
            page = public / "books/demo/index.html"
            page.parent.mkdir(parents=True)
            chapter = ('<link rel=canonical href=https://branch.example/books/demo/>'
                       '<div class=mermaid>graph TD; A-->B</div>')
            bundle = "/js/mermaid.bundle.abc.js"
            script = '<script integrity="sha256-abc" src="{}"></script>'
            page.write_text(chapter)
            with self.assertRaisesRegex(ValueError, "missing local Mermaid script"):
                check(public)
            page.write_text(chapter + script.format("https://branch.example" + bundle))
            with self.assertRaisesRegex(ValueError, "relative URL"):
                check(public)
            page.write_text(chapter + script.format(bundle))
            with self.assertRaisesRegex(ValueError, "missing fingerprinted asset"):
                check(public)
            script_file = public / bundle.lstrip("/")
            script_file.parent.mkdir()
            script_file.touch()
            check(public)


if __name__ == "__main__":
    unittest.main()
