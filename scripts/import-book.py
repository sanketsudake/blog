#!/usr/bin/env python3
"""Import a worksheet book into content/books/<book>/.

Each book is a sibling repo with chapters/ch01.md..chNN.md + appendices.md.
The script reads those, adds Hugo front matter, converts ```mermaid fences to
the Congo {{< mermaid >}} shortcode, rewrites the source's relative chapter
links (chNN.md#anchor) to absolute Hugo relrefs, and regenerates the whole
section from scratch. The generated pages are stamped with the source commit.

Everything under content/books/<book>/ is generated — never hand-edit;
re-run this script after a book release instead:

    python3 scripts/import-book.py --book k8s-worksheet [--source ../k8s-worksheet]
    python3 scripts/import-book.py --book agentic-engineering --check

Set the release in BOOKS first. The checkout can stay on any branch.
For a branch preview, add preview_commit with the full source commit ID.
After publication, remove preview_commit and update release to the new tag.

To add a book, add an entry to BOOKS below and a branded card under static/og/.
"""

import argparse
import io
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

BLOG_ROOT = Path(__file__).resolve().parent.parent

# Per-book configuration. `parts` mirrors each source README; the appendices
# ride at the end as chapter `chapters + 1`.
BOOKS = {
    "k8s-worksheet": {
        "release": "v0.4.0",
        "preview_commit": "24156ef1cf153008b8702cd9fe685582ac0902a6",  # k8s-worksheet PR #15
        "title": "Kubernetes Internals Worksheet",
        "description": (
            "Trace 30 Kubernetes v1.38 flows from the API server to the kubelet. "
            "Use diagrams and exercises to diagnose failures and practice interview answers."
        ),
        "weight": 1,
        "chapters": 12,
        "parts": [
            ("Part A — Foundations & control plane internals", [1, 2, 3, 4]),
            ("Part B — Controllers", [5, 6]),
            ("Part C — Standards & extension interfaces", [7, 8, 9]),
            ("Part D — Operating at scale", [10]),
            ("Part E — Judgment at principal scale", [11, 12]),
            ("Reference", [13]),
        ],
        "summary": (
            "Follow a pod from kubectl apply to its first request in Kubernetes v1.38. "
            "Choose a reading path, diagnose a failure and check your answer against the rubric."
        ),
        "appendices_summary": (
            "Practice diagnosing a pod that gets no traffic without using a cluster. "
            "Check your answer with the rubric, reference tables and glossary."
        ),
        "image": "og/k8s-worksheet-book.png",
        "repo": "https://github.com/sanketsudake/k8s-worksheet",
        "pdf": "https://github.com/sanketsudake/k8s-worksheet/releases/latest/download/kubernetes-internals-worksheet.pdf",
    },
    "agentic-engineering": {
        "release": "v1.4.0",
        "title": "Agentic Engineering Worksheet",
        "description": (
            "Build and operate AI agents with 35 worked examples covering tool use, memory, "
            "retrieval, evals, and guardrails. Read the free book online or download the PDF."
        ),
        "weight": 2,
        "chapters": 14,
        "parts": [
            ("Part A — Foundations", [1, 2, 3]),
            ("Part B — Capabilities", [4, 5, 6]),
            ("Part C — Coding agents", [7, 8]),
            ("Part D — Systems", [9, 10, 11, 12]),
            ("Part E — Judgment", [13, 14]),
            ("Reference", [15]),
        ],
        "summary": (
            "A trace-first handbook on building and operating AI agents — the agent "
            "loop, context engineering, tools and MCP, memory, retrieval, coding-agent "
            "harnesses, multi-agent systems, evals, guardrails, and production ops, "
            "with 35 end-to-end traces, labs, and per-level exams."
        ),
        "appendices_summary": (
            "Quick-reference tables, a glossary, the answer-quality rubric, "
            "the architect's lens, the open-source stack by layer, and further reading "
            "— the book's last-hour revision layer."
        ),
        "image": "og/agentic-engineering-book.png",
        "repo": "https://github.com/sanketsudake/agentic-engineering",
        "pdf": "https://github.com/sanketsudake/agentic-engineering/releases/latest/download/agentic-engineering-worksheet.pdf",
    },
}


def source_ref(cfg: dict) -> str:
    """Use a fixed commit for a preview and a tag for a published book."""
    if "preview_commit" in cfg:
        commit = cfg["preview_commit"]
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            sys.exit("error: preview_commit must be a full Git commit ID")
        return commit
    return cfg["release"]


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def toml_str(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def convert_mermaid(lines: list[str]) -> list[str]:
    """Fence-state-aware conversion: only ```mermaid pairs become shortcodes."""
    out, state = [], None  # state: None | "mermaid" | "other"
    for line in lines:
        stripped = line.strip()
        if state is None and stripped == "```mermaid":
            out.append("{{< mermaid >}}")
            state = "mermaid"
        elif state == "mermaid" and stripped == "```":
            out.append("{{< /mermaid >}}")
            state = None
        elif state is None and stripped.startswith("```"):
            out.append(line)
            state = "other"
        elif state == "other" and stripped == "```":
            out.append(line)
            state = None
        else:
            out.append(line)
    if state is not None:
        sys.exit("error: unbalanced code fence detected during mermaid conversion")
    return out


# Read link destinations after the label. An inline code span can itself contain
# a link example, so consume it before looking for link syntax on that line.
LINK_RE = re.compile(
    r"(?P<ticks>`+).*?(?P=ticks)"
    r'|(?P<prefix>\]\(\s*|^ {0,3}\[[^\]]+\]:[ \t]+)'
    r'(?P<dest><[^>\n]+>|(?:[^()<>\s]|\([^()\s]*\))+)'
)


def rewrite_links(body: str, book: str, slug_by_file: dict[str, str], path: Path, root: Path) -> str:
    """Send chapter links to Hugo and other source files to the book repository."""
    root = root.resolve()

    def replace(m: re.Match) -> str:
        raw = m["dest"]
        if raw is None:
            return m[0]
        url = urlsplit(raw.strip("<>"))
        if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
            return m[0]
        target = (path.parent / unquote(url.path)).resolve()
        if not target.is_relative_to(root) or not target.exists():
            raise ValueError(f"{path}: missing repository target {raw}")
        suffix = ("?" + url.query if url.query else "") + ("#" + url.fragment if url.fragment else "")
        if target.parent == root / "chapters" and target.suffix == ".md" and target.stem in slug_by_file:
            slug = slug_by_file[target.stem]
            dest = f'{{{{< relref "/books/{book}/{slug}" >}}}}'
        else:
            kind = "tree" if target.is_dir() else "blob"
            name = quote(target.relative_to(root).as_posix(), safe="/")
            cfg = BOOKS[book]
            dest = f"{cfg['repo']}/{kind}/{source_ref(cfg)}/{name}"
        return m["prefix"] + dest + suffix

    out, fence = [], None
    for line in body.split("\n"):
        stripped = line.strip()
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is not None:
            out.append(line)
            if stripped == fence or (marker and marker[1].startswith(fence) and stripped == marker[1]):
                fence = None
        elif marker or stripped == "{{< mermaid >}}":
            fence = marker[1] if marker else "{{< /mermaid >}}"
            out.append(line)
        else:
            out.append(LINK_RE.sub(replace, line))
    return "\n".join(out)


def first_sentence(text: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    return m.group(1) if m else text.strip()


def extract_summary(body: str) -> str:
    """First sentence of the chapter opening, with markdown links flattened to text."""
    m = re.search(r"^## Why this chapter\n+(.+?)$", body, re.M)
    if not m:
        return ""
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", first_sentence(m.group(1)))


def parse_chapter(path: Path, number: int, appendices_summary: str) -> dict:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# "):
        sys.exit(f"error: {path} does not start with an H1")
    title = lines[0][2:].strip()
    body_lines = lines[1:]
    while body_lines and not body_lines[0].strip():
        body_lines.pop(0)
    if title == "Appendices":
        slug, summary = "appendices", appendices_summary
    else:
        bare = re.sub(r"^Chapter \d+ — ", "", title)
        slug = slugify(bare)
        summary = extract_summary("\n".join(body_lines))
        if not summary:
            sys.exit(f"error: no 'Why this chapter' summary found in {path}")
    return {
        "number": number,
        "file": path.stem,
        "title": title,
        "slug": slug,
        "summary": summary,
        "body": "\n".join(convert_mermaid(body_lines)).rstrip() + "\n",
    }


def generated_comment(book: str, commit: str) -> str:
    return (f"# Generated by scripts/import-book.py from "
            f"sanketsudake/{book}@{commit} — do not edit by hand.")


def front_matter(book: str, commit: str, **fields: str) -> str:
    out = ["+++", generated_comment(book, commit)]
    out += [f"{k} = {v}" for k, v in fields.items()]
    out.append("+++")
    return "\n".join(out)


def k8s_reading_guide(src: Path, slug_by_file: dict[str, str]) -> str:
    """Reuse the worksheet's reading paths and link directly to the online chapters."""
    readme = src / "README.md"
    heading = "## How to use this edition"
    _, found, rest = readme.read_text(encoding="utf-8").partition(heading + "\n")
    if not found:
        raise ValueError(f"{readme}: missing {heading}")
    guide = rest.split("\n## ", 1)[0].strip()
    links = ("[Practice without a cluster](chapters/appendices.md#practice-without-a-cluster)"
             " · [Find a flow by symptom](FLOWS.md#find-a-flow-by-symptom)")
    return rewrite_links(f"{heading}\n\n{guide}\n\n{links}", "k8s-worksheet", slug_by_file, readme, src)


def build_index(book: str, cfg: dict, chapters: list[dict], commit: str, date: str,
                guide: str = "") -> str:
    # Congo's prev/next arrows read backwards for weight-ordered sections;
    # the cascade flips them for every chapter at once. `repo` and `pdf` feed
    # the chapter call-to-action in layouts/books/single.html.
    preview = cfg.get("preview_commit")
    pdf = "" if preview else cfg["pdf"]
    fm = "\n".join([
        "+++",
        generated_comment(book, commit),
        f"title = {toml_str(cfg['title'])}",
        f"date = {date}",
        f"weight = {cfg['weight']}",
        f"summary = {toml_str(cfg['summary'])}",
        f"description = {toml_str(cfg['description'])}",
        f"images = [{toml_str(cfg['image'])}]",
        f"repo = {toml_str(cfg['repo'])}",
        f"pdf = {toml_str(pdf)}",
        "groupByYear = false",
        "[cascade]",
        "  invertPagination = true",
        "+++",
    ])
    by_num = {c["number"]: c for c in chapters}
    toc = []
    if preview:
        comparison = f"{cfg['repo']}/compare/{cfg['release']}...{preview}"
        toc.append(f"**Preview.** [Review changes since {cfg['release']}]({comparison}).\n")
    if guide:
        toc.extend([guide, "", "## Chapters", ""])
    for part, nums in cfg["parts"]:
        toc.append(f"**{part}**\n")
        for n in nums:
            c = by_num[n]
            toc.append(f"- [{c['title']}]({{{{< relref \"/books/{book}/{c['slug']}\" >}}}})")
        toc.append("")
    return f"{fm}\n\n{chr(10).join(toc)}\n"


def generate(book: str, src: Path, out_dir: Path, commit: str, date: str) -> None:
    cfg = BOOKS[book]
    n_app = cfg["chapters"] + 1
    files = [(src / "chapters" / f"ch{n:02d}.md", n) for n in range(1, n_app)]
    files.append((src / "chapters" / "appendices.md", n_app))
    chapters = [parse_chapter(p, n, cfg["appendices_summary"]) for p, n in files]
    slug_by_file = {c["file"]: c["slug"] for c in chapters}
    part_of = {n: part for part, nums in cfg["parts"] for n in nums}
    missing = [c["number"] for c in chapters if c["number"] not in part_of]
    if missing:
        sys.exit(f"error: chapters {missing} are not assigned to a part in BOOKS[{book!r}]")

    out_dir.mkdir(parents=True)

    written = []
    for c in chapters:
        page_dir = out_dir / c["slug"]
        page_dir.mkdir()
        # Distinguish the two Appendices in browser tabs and bookmarks.
        title = c["title"]
        if c["slug"] == "appendices":
            title = f"{cfg['title']} — {title}"
        fm = front_matter(
            book, commit,
            title=toml_str(title),
            **({"linkTitle": toml_str(c["title"])} if title != c["title"] else {}),
            date=date,
            weight=str(c["number"]),
            summary=toml_str(c["summary"]),
            part=toml_str(part_of[c["number"]]),
            images=f"[{toml_str(cfg['image'])}]",
            showTableOfContents="true",
        )
        body = rewrite_links(c["body"], book, slug_by_file, src / "chapters" / f"{c['file']}.md", src)
        path = page_dir / "index.md"
        path.write_text(fm + "\n\n" + body, encoding="utf-8")
        written.append(path)

    index = out_dir / "_index.md"
    guide = k8s_reading_guide(src, slug_by_file) if book == "k8s-worksheet" else ""
    index.write_text(build_index(book, cfg, chapters, commit, date, guide), encoding="utf-8")
    written.append(index)

    subprocess.check_call(
        [sys.executable, str(BLOG_ROOT / "scripts" / "md-one-sentence-per-line.py"),
         *map(str, written)], stdout=subprocess.DEVNULL)


def differences(expected: Path, actual: Path) -> list[Path]:
    def files(root):
        return {p.relative_to(root) for p in root.rglob("*") if p.is_file()}

    new, old = files(expected), files(actual)
    changed = {p for p in new & old if (expected / p).read_bytes() != (actual / p).read_bytes()}
    return sorted(changed | (new ^ old))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--book", required=True, choices=sorted(BOOKS))
    ap.add_argument("--source", help="book repository (default: ../<book>)")
    ap.add_argument("--check", action="store_true", help="compare without writing the book")
    args = ap.parse_args()
    book = args.book
    cfg = BOOKS[book]
    source = source_ref(cfg)
    repo = Path(args.source or (BLOG_ROOT.parent / book)).resolve()
    git = ["git", "-C", str(repo)]
    ref = source if "preview_commit" in cfg else f"refs/tags/{source}^{{commit}}"
    try:
        revision, date = subprocess.check_output(
            git + ["show", "-s", "--format=%H %cI", ref], text=True).split()
    except subprocess.CalledProcessError:
        sys.exit(f"Cannot read {book}@{source} in {repo}. Fetch the source branch or release tag first.")

    # Read the pinned revision even if the sibling checkout contains draft edits.
    dest = BLOG_ROOT / "content" / "books" / book
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "source"
        out = Path(tmp) / book
        data = subprocess.check_output(git + ["archive", "--format=tar", revision])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(src, filter="data")
        generate(book, src, out, revision[:7], date)
        changes = differences(out, dest)
        if not changes:
            print(f"{book} matches {source} ({revision[:7]}).")
            return
        if args.check:
            for path in changes:
                print(f"Out of sync: {dest / path}", file=sys.stderr)
            sys.exit(f"Check the source edits before running scripts/import-book.py --book {book}.")
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(out, dest)
        print(f"Imported {book}@{source} ({revision[:7]}) into {dest}.")


if __name__ == "__main__":
    main()
