import runpy
import tempfile
import unittest
from pathlib import Path

rewrite_links = runpy.run_path(str(Path(__file__).with_name("import-book.py")))["rewrite_links"]
check = runpy.run_path(str(Path(__file__).with_name("check-book-links.py")))["check"]


class BookLinksTest(unittest.TestCase):
    def test_import_resolves_source_paths_and_preserves_literal_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "chapters/ch01.md"
            exam = root / "exams/l1/exam.md"
            for path in (source, exam):
                path.parent.mkdir(parents=True)
                path.touch()
            def rewrite(text):
                return rewrite_links(text, "agentic-engineering", {"ch01": "agent-loop"}, source)
            relref = '{{< relref "/books/agentic-engineering/agent-loop" >}}'
            self.assertEqual(rewrite('[Trace](../chapters/ch01.md#trace-2)'), f'[Trace]({relref}#trace-2)')
            self.assertEqual(rewrite('[exam]: ../exams/l1/exam.md "L1"'),
                             '[exam]: https://github.com/sanketsudake/agentic-engineering/blob/HEAD/exams/l1/exam.md "L1"')
            self.assertIn('/tree/HEAD/exams/l1', rewrite('[file list](../exams/l1/)'))
            literal = ('[Here](#questions) [Site](/books/) [Docs](https://example.org/a_(b)?x=1#term)\n'
                       '`[sample](wrong.md)`\n```md\n[sample](wrong.md)\n```\n')
            self.assertEqual(rewrite(literal), literal)
            with self.assertRaisesRegex(ValueError, "missing repository target"):
                rewrite('[missing](missing.md)')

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
