"""Reference texts named by the Constitution, kept under international/<name>/.

    python tools/constitution/append.py [--repo .] [--pdf v43.pdf]

Writes international/military-bases-agreement-1947/: the Agreement between the Republic of the Philippines and the
United States of America concerning Military Bases, signed at Manila on 14 March 1947 (in force 26 March 1947),
named by Article XVIII, Section 25 of the Constitution. Text: the English official text as printed in the United
Nations Treaty Series, vol. 43, No. 673, pp. 272-310 (even pages; odd pages carry the French translation),
<https://treaties.un.org/doc/Publication/UNTS/Volume%2043/v43.pdf>.

The UNTS volume is a page scan. Its pages were read by OCR and the result proof-read against the page images
(every line on which two independent readings disagreed was checked by eye); the proof-read transcription is
tools/constitution/military-bases-agreement-1947.txt (one block per printed page, "<<pNNN>>" giving the PDF page;
running heads and the publisher's footnote left out). This script reads that transcription, joins words broken at
line ends, and writes preamble.md, art-001.md to art-029.md ("# Article I" ... with the article heading and one
paragraph per line), closing.md (signature clause), annex-a.md, annex-b.md and note-1.md to note-6.md (the
exchange of notes of the same day). It checks that Articles I to XXIX each occur once and in order, that the six
notes occur in order, and that the words of every file written equal, in order, the words of the transcription
(prints "N/N match"). With --pdf it also checks the sha256 of the UNTS volume.

Commit: author "Agreement concerning Military Bases of 1947-03-14 <mba-1947-03-14@treaties.un.org.invalid>",
author date 1970-01-01T12:00:00+08:00 (true in-force date 1947-03-26 in the In-force trailer), committer Lexifina.
"""
import argparse
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "military-bases-agreement-1947.txt")
FOLDER = "international/military-bases-agreement-1947"
PDF_SHA256 = "f4e53f5913826260fa4fe98744a6ff5ec8cde67b1005bbe4683bc01ef21f51d5"
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI",
         "XVII", "XVIII", "XIX", "XX", "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX"]


def paragraphs(lines, letter=False):
    """Join wrapped lines into paragraphs (blank line = break); join words broken at line ends.

    letter: also break after a short line (address, date, signature) as printed in the notes and signature clause."""
    out, cur = [], []
    for ln in lines + [""]:
        s = ln.strip()
        if not s:
            if cur:
                out.append(cur)
            cur = []
            continue
        if letter and cur and not cur[-1].endswith("-") and (
                not s[0].islower() and (len(cur[-1]) < 42 or (cur[-1].endswith((".", ":")) and len(s) < 45))):
            out.append(cur)
            cur = []
        cur.append(s)
    res = []
    for block in out:
        text = ""
        for s in block:
            if text.endswith("-") and re.search(r"[a-z]-$", text) and re.match(r"[a-z]", s):
                text = text[:-1] + s
            else:
                text = (text + " " + s) if text else s
        res.append(text)
    return res


def load():
    raw = open(SRC, encoding="utf-8").read()
    raw = raw.replace("AGREEMENT’ BETWEEN", "AGREEMENT BETWEEN")
    # a paragraph running on over a page break: drop the break
    raw = re.sub(r"([a-z,\-])\n+<<p\d+>>\n+(?=[a-z])", r"\1\n", raw)
    text = re.sub(r"\n*<<p\d+>>\n*", "\n\n", raw)
    return text.split("\n")


def split(lines):
    heads = [i for i, ln in enumerate(lines) if re.match(r"^Article [IVX]+$", ln.strip())]
    nums = [lines[i].strip().split()[1] for i in heads]
    if nums != ROMAN:
        sys.exit("articles out of order or missing: %s" % nums)
    end_arts = next(i for i, ln in enumerate(lines) if ln.startswith("SIGNED in Manila"))
    annex_a = lines.index("ANNEX A")
    annex_b = lines.index("ANNEX B")
    notes = lines.index("EXCHANGE OF NOTES")
    files = {}
    title = paragraphs(lines[:heads[0]])
    files["preamble.md"] = ["# Preamble"] + title
    for k, i in enumerate(heads):
        j = heads[k + 1] if k + 1 < len(heads) else end_arts
        body = lines[i + 1:j]
        while body and not body[0].strip():
            body.pop(0)
        files["art-%03d.md" % (k + 1)] = ["# Article " + ROMAN[k], body[0].strip()] + paragraphs(body[1:])
    files["closing.md"] = ["# Closing"] + paragraphs(lines[end_arts:annex_a], True)
    files["annex-a.md"] = ["# Annex A"] + [s.strip() for s in lines[annex_a + 1:annex_b] if s.strip()]
    files["annex-b.md"] = ["# Annex B"] + [s.strip() for s in lines[annex_b + 1:notes] if s.strip()]
    marks = [i for i in range(notes + 1, len(lines)) if lines[i].strip() in ROMAN[:6]]
    if [lines[i].strip() for i in marks] != ROMAN[:6]:
        sys.exit("notes out of order: %s" % [lines[i].strip() for i in marks])
    for k, i in enumerate(marks):
        j = marks[k + 1] if k + 1 < len(marks) else len(lines)
        files["note-%d.md" % (k + 1)] = ["# Exchange of notes, " + ROMAN[k]] + paragraphs(lines[i + 1:j], True)
    return files


def words(s):
    return re.findall(r"[A-Za-z0-9]+", re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", s).replace("-", ""))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="append.py")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--pdf")
    a = ap.parse_args(argv)
    if a.pdf:
        h = hashlib.sha256(open(a.pdf, "rb").read()).hexdigest()
        if h != PDF_SHA256:
            sys.exit("UNTS volume sha256 differs: %s" % h)
    lines = load()
    files = split(lines)
    folder = os.path.join(a.repo, FOLDER)
    os.makedirs(folder, exist_ok=True)
    for name, body in files.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n\n".join(body) + "\n")
    struct = re.compile(r"^(Article [IVX]+|ANNEX [AB]|EXCHANGE OF NOTES|I|II|III|IV|V|VI)$")
    srcw = words(" ".join(ln for ln in lines if not struct.match(ln.strip())))
    got = []
    for name in files:
        got += words(" ".join(files[name][1:]))
    print("%d files; %d articles; words written %d / transcription %d; %s" % (
        len(files), len(ROMAN), len(got), len(srcw), "29/29 match" if got == srcw else "MISMATCH"))
    return 0 if got == srcw else 1


if __name__ == "__main__":
    sys.exit(main())
