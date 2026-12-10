"""Finds the laws whose provisions this repository cannot address by `<law>/sec-<n>`.

    python -X utf8 tools/check_structure.py .            # the laws that restart their numbering
    python -X utf8 tools/check_structure.py . --all      # every law with a defect, one line each
    python -X utf8 tools/check_structure.py . --json     # the same, as JSON lines
    python -X utf8 tools/check_structure.py . --only eo/1987/292

STRUCTURE.md says each act folder holds one file per section, the width following the act's highest
number. That holds only while a law's section numbers are unique, and in two ways they are not.

A law restarts its numbering and the folder cannot say so. The Administrative Code of 1987
(Executive Order No. 292) opens "Section 1" thirty times: once in Book I, and again in every Book
and every Title of Book IV. No numeral in it is above 80, so at most 80 files can exist for its
hundreds of provisions, and `eo/1987/292/sec-052.md` cannot say which Section 52 it holds. Ninety
per cent of the Code is therefore inside whichever files were open when the rest was read, which is
why `sec-071.md` holds 790 lines that open with a section number and runs to 664 KB.

A law quotes the provisions it amends. A section of the amending act and a section of the code it
rewrites are both "SEC. 12", and a reader counting lines sees two. A designation inside a quotation
is not a second series in this law, so quotation marks are tracked across each file.

A folder may carry the second level in its file names instead. The 1987 Constitution does:
`art-02-sec-05.md` is Article II's section 5, and Article IX restarts its sections in each of its
four sub-articles, `art-09-a-sec-01.md` onward. Counting those files by numeral alone would make a
gap out of every restart, so each series is checked on its own.

For every law folder this reports:

  restart   a file holds a second "Section 1" after its own provision: the folder has two numbering
            series and the scheme can address one of them. This is the only failure.
  duplicate the same numeral is stated in two or more files
  gap       a numeral missing between the lowest and the highest of its series, counted per series
            so that an article's restart is not read as a gap
  held      a file that holds many provisions, listed after the restarts so that a file carrying a
            whole instrument is visible. Not a failure on its own: an appropriation act's first
            section can run to 100 KB and still be one section.

Exit 0: no law restarts its numbering. Exit 1: one does.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SKIP = {'.git', 'data', 'tools', 'vulnerabilities', 'visualisations', 'results', 'img', '.github'}
FILE = re.compile(r'^(sec|art)-(\d+)(?:-(?:([a-z])-)?sec-(\d+))?\.md$')
# The sources are not consistent about spacing: "SEC.2.", "SEC. 2.", "Section 2 .", "Sec. 2.-".
# A dash is left out on purpose: a table of contents writes "Section 1 - Title" on every line.
SEC = re.compile(r'^[\s#>*_]*(?:"|``|`)?\s*(?:SECTION|Section|Sec\.|SEC\.|sec\.)\s*(\d+)\s*(?:[A-Z])?\s*(?!\.\d)[.:]')
ART = re.compile(r'^[\s#>*_]*(?:"|``|`)?\s*(?:ARTICLE|Article|Art\.|ART\.|art\.)\s*(\d+)\s*(?:[A-Z])?\s*(?!\.\d)[.:]')
OPEN = re.compile(r'^[\s#>*_]*["\u201c]')


def law_folders(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP)
        if Path(dirpath) == root:
            continue
        prov = sorted(f for f in filenames if FILE.match(f))
        if prov:
            yield Path(dirpath), prov


def stated(text: str, rx: re.Pattern) -> list[tuple[int, bool]]:
    """(numeral, quoted) for every line of a provision that opens with a designation."""
    out, lines, quotes = [], text.splitlines(), 0
    if lines and lines[0].startswith('#'):
        lines = lines[1:]
    for line in lines:
        m = rx.match(line)
        inside = quotes % 2 == 1 or bool(OPEN.match(line))
        if m:
            out.append((int(m.group(1)), inside))
        quotes += line.count('"') + line.count('\u201c') + line.count('\u201d')
    return out


def name_key(name: str) -> tuple[tuple, int, str, bool]:
    """(series, numeral, the numeral as printed, the numeral is a section) from a file name.

    `sec-071.md` is series ("sec",) numeral 71. `art-09-a-sec-05.md` is series
    ("art", 9, "a") numeral 5: the Constitution restarts its section numbering in every
    article, and in Article IX again in every sub-article, so the file name carries the
    series and the folder already avoids the collision this check looks for.
    """
    m = FILE.match(name)
    scheme, art, sub, sec = m.group(1), int(m.group(2)), m.group(3), m.group(4)
    if sec is None:
        return (scheme,), art, m.group(2), scheme == 'sec'
    head = (scheme, art) if sub is None else (scheme, art, sub)
    return head, int(sec), m.group(4), True


def inspect(folder: Path, files: list[str]) -> dict:
    own: dict[tuple, dict[int, str]] = {}
    for name in files:
        head, n, _, _ = name_key(name)
        own.setdefault(head, {})[n] = name
    where: dict[tuple, dict[int, set[str]]] = {}
    restart: list[str] = []
    held = 0
    holding = ''
    for name in files:
        head, n, _, is_sec = name_key(name)
        rx = SEC if is_sec else ART
        seen = stated((folder / name).read_text(encoding='utf-8', errors='replace'), rx)
        if len(seen) > held:
            held, holding = len(seen), name
        for num, quoted in seen:
            if quoted:
                continue
            where.setdefault(head, {}).setdefault(num, set()).add(name)
            if num == 1 and n > 1:
                restart.append(name)
    every = [n for d in own.values() for n in d]
    lo, hi = min(every), max(every)
    gap: list[int] = []
    for numbers in own.values():
        width = range(min(numbers), max(numbers) + 1)
        gap.extend(n for n in width if n not in numbers)
    return {'law': folder.as_posix(), 'files': len(files), 'scheme': name_key(files[0])[0][0],
            'width': len(name_key(files[0])[2]), 'first': lo, 'last': hi,
            'restart': sorted(set(restart)),
            'duplicate': sorted({n for d in where.values() for n, fs in d.items() if len(fs) > 1}),
            'held': held, 'holding': holding, 'gap': gap}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('repo', nargs='?', default='.', type=Path)
    ap.add_argument('--json', action='store_true', help='one JSON object per law with a defect')
    ap.add_argument('--only', help='one law folder, as a path under the repository')
    ap.add_argument('--all', action='store_true', help='every law with a defect, not only restarts')
    args = ap.parse_args()

    rows = []
    for folder, files in law_folders(args.repo):
        if args.only and folder.relative_to(args.repo).as_posix() != args.only:
            continue
        rows.append(inspect(folder, files))

    if args.json:
        for r in rows:
            if r['restart'] or r['duplicate'] or r['gap'] or r['held'] > 1:
                print(json.dumps(r, ensure_ascii=False))
        return 1 if any(r['restart'] for r in rows) else 0

    bad = [r for r in rows if r['restart']]
    print(f"checked {len(rows)} law folders.")
    print(f"\n{len(bad)} restart their numbering: a file opens a second Section 1 (or Article 1).")
    for r in bad:
        print(f"  {r['law']:<22} {', '.join(r['restart'][:4])}"
              + (f" and {len(r['restart']) - 4} more" if len(r['restart']) > 4 else ''))
    print("\nthe files that hold the most provisions:")
    for r in sorted(rows, key=lambda r: -r['held'])[:10]:
        print(f"  {r['law'] + '/' + r['holding']:<40} {r['held']:>4} designations, "
              f"in a law of {r['files']} files")
    print(f"\nalso: {sum(1 for r in rows if r['duplicate'])} laws state a numeral in two or more files; "
          f"{sum(1 for r in rows if r['gap'])} laws have a numeral missing between their lowest and "
          f"highest; {sum(r['held'] > 1 for r in rows)} files hold more than one designation.")
    if args.all:
        print()
        rows.sort(key=lambda r: -(len(r['restart']) * 3 + r['held']))
        print(f"{'law':<24}{'files':>6}{'range':>11}{'restart':>9}{'dup':>6}{'held':>6}{'gap':>6}")
        for r in rows:
            if r['restart'] or r['duplicate'] or r['gap'] or r['held'] > 1:
                print(f"{r['law']:<24}{r['files']:>6}{str(r['first']) + '-' + str(r['last']):>11}"
                      f"{len(r['restart']):>9}{len(r['duplicate']):>6}{r['held']:>6}{len(r['gap']):>6}")
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
