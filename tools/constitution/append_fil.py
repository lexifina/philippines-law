"""Plumbing commit helper: add files (dict path->bytes) on top of origin/main without a checkout."""
import subprocess, os, tempfile, re, hashlib, datetime

def git(repo, *a, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(['git', '-c', 'core.quotepath=off', '-C', repo, *a], input=inp, capture_output=True, env=e)
    if r.returncode: raise SystemExit('git %s failed: %s' % (a[:2], r.stderr.decode('utf8', 'replace')[:300]))
    return r.stdout

def commit_files(repo, files, msg, author, email, date_iso, slug, parent='origin/main'):
    idx = tempfile.mktemp(suffix='.idx')
    env = {'GIT_INDEX_FILE': idx}
    git(repo, 'read-tree', parent, env=env)
    for p, b in sorted(files.items()):
        sha = git(repo, 'hash-object', '-w', '--stdin', inp=b).decode().strip()
        git(repo, 'update-index', '--add', '--cacheinfo', '100644,%s,%s' % (sha, p), env=env)
    tree = git(repo, 'write-tree', env=env).decode().strip()
    os.remove(idx)
    pc = int(git(repo, 'log', '-1', '--format=%ct', parent).decode())
    now = max(int(datetime.datetime.now().timestamp()), pc)
    cenv = {'GIT_AUTHOR_NAME': author, 'GIT_AUTHOR_EMAIL': email, 'GIT_AUTHOR_DATE': date_iso,
            'GIT_COMMITTER_NAME': 'Lexifina', 'GIT_COMMITTER_EMAIL': '%s-law@lexifina.com' % slug,
            'GIT_COMMITTER_DATE': '%d +0000' % now}
    return git(repo, 'commit-tree', tree, '-p', git(repo, 'rev-parse', parent).decode().strip(), env=cenv, inp=msg.encode()).decode().strip()
"""Filipino text of the 1987 Constitution of the Republic of the Philippines ("Ang 1987 Konstitusyon ng Republika ng
Pilipinas"), added to constitution/constitution/fil/ beside the English text, one file per Section as there.

    python -X utf8 tools/constitution/append_fil.py <clone of the repo, main == origin/main> [--push]

Fetches the Filipino text (PDF), splits it into the preamble, Article I and the Sections of Articles II to XVIII
(Article IX by its parts A to D), checks every file against an independent text extraction (words in order) and the
file set against the held English files, and makes one commit on top of origin/main by plumbing.
Needs the poppler `pdftotext` program.
"""
import re, sys, os, hashlib, difflib, tempfile, subprocess, urllib.request, ssl

URL = 'https://www.icnl.org/wp-content/uploads/Philippines_ang1987.pdf'
BASE = 'constitution/constitution'
ROM = {'I':1,'II':2,'III':3,'IV':4,'V':5,'VI':6,'VII':7,'VIII':8,'IX':9,'X':10,'XI':11,'XII':12,'XIII':13,'XIV':14,'XV':15,'XVI':16,'XVII':17,'XVIII':18}

def fetch(url):
    ctx = ssl._create_unverified_context()
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=240, context=ctx).read()

def pdftotext(b, mode):
    d = tempfile.mkdtemp(); p = os.path.join(d, 'x.pdf'); open(p, 'wb').write(b)
    subprocess.run(['pdftotext', '-enc', 'UTF-8', '-' + mode, p, p + '.txt'], check=True)
    return open(p + '.txt', encoding='utf8').read()

def words(t): return re.findall(r'\w+', re.sub(r'([a-z,.;:)])([A-Z])', r'\1 \2', t))

def indent(l): return len(l) - len(l.lstrip(' '))

def paras(lines):
    out = []
    for l in lines:
        if not l.strip(): continue
        t = re.sub(r'\s+', ' ', l).strip()
        new = not out or indent(l) >= 2 or re.match(r'^\(\w{1,4}\)\s', t)
        if new: out.append(t)
        else:
            if out[-1].endswith('-') and t[:1].islower() and False: out[-1] += t
            else: out[-1] += ' ' + t
    return out

def parse(text):
    L = [l.replace('\t', ' ').rstrip() for l in text.replace('\f', '\n').split('\n')]
    L = [l for l in L if not re.fullmatch(r'\s*\d{1,3}\s*', l)]            # page numbers
    files = {}; order = []
    art = None; sub = ''; sec = None; buf = []; notes = []
    def flush():
        nonlocal buf
        if art is None: return
        if sec is None and art != 'I':
            buf = []; return
        key = None
        n = ROM[art]
        if sec is None: name = 'art-%02d.md' % n; title = 'Artikulo %s' % art
        else:
            name = 'art-%02d%s-sec-%02d.md' % (n, ('-' + sub.lower()) if sub else '', sec)
            title = 'Artikulo %s%s, Seksyon %d' % (art, ('-' + sub) if sub else '', sec)
        files[name] = '# %s\n%s\n' % (title, '\n'.join(paras(buf)))
        order.append(name); buf = []
    pre = []
    for l in L:
        m = re.match(r'^\s*ARTIKULO ([IVXL]+)\s*$', l)
        if m:
            flush(); art = m.group(1); sub = ''; sec = None; continue
        if art is None:
            pre.append(l); continue
        if indent(l) >= 12:
            m2 = re.match(r'^\s+([ABCDK])\. ', l)
            if m2 and art == 'IX': flush(); sub = {'K': 'C'}.get(m2.group(1), m2.group(1)); sec = None
            continue
        m = re.match(r'^SEK[A-Z]*\s*(\d+)?\.\s*(.*)$', l)
        if m:
            prev = sec; flush()
            if m.group(1): sec = int(m.group(1))
            else: sec = (prev or 0) + 1; notes.append('%s%s: Seksyon %d printed without its number' % (art, sub, sec))
            if not l.startswith('SEKSYON ') and m.group(1): notes.append('%s%s: Seksyon %d heading misprinted as %s' % (art, sub, sec, l.split('.')[0]))
            buf = [l]; continue
        buf.append(l)
    flush()
    # preamble: lines after the title and the heading "PANIMULA (Preamble)"
    pl = [x for x in pre if x.strip()]
    i = next(i for i, x in enumerate(pl) if x.strip().startswith('Kami,'))
    files['preamble.md'] = '# Panimula\n%s\n' % '\n'.join(paras(pl[i:]))
    parse.notes = notes
    return files

def verify(files, raw):
    W = words(raw); pos = 0; ok = 0; bad = []
    for name in ['preamble.md'] + [k for k in files if k != 'preamble.md']:
        A = words(files[name].split('\n', 1)[1])
        head = A[:6]
        k = next((i for i in range(pos, len(W) - len(head)) if W[i:i + len(head)] == head), None)
        if k is None: bad.append((name, 'start')); continue
        win = W[k:k + len(A) + 400]
        sm = difflib.SequenceMatcher(None, win, A, autojunk=False)
        m = sum(b.size for b in sm.get_matching_blocks())
        if m == len(A): ok += 1
        else: bad.append((name, m, len(A)))
        pos = k + 1
    return ok, bad

# ---------------------------------------------------------------- driver
README = """# Ang 1987 Konstitusyon ng Republika ng Pilipinas (Filipino)

Filipino na teksto ng Konstitusyon ng 1987, pinagtibay sa plebesito noong 2 Pebrero 1987. Ang bawat Seksyon ay nasa sariling file, na may parehong pangalan ng file sa English sa naunang folder (`art-01.md`, `art-NN-sec-MM.md`, `art-09-a-` hanggang `art-09-d-`, `preamble.md`).

Filipino text of the 1987 Constitution, the same text as the English files in the parent folder ({n} files, same names).

- Source: {url} (copy of the Filipino text; the Official Gazette page for the Filipino text refuses automated requests)
- Source SHA-256: {sha}
- Article titles and the sub-headings between Sections are left out, as in the English files.
- The text is kept as published, including its misprints. Three Section headings are misprinted in the source and are read in their place: Article VI Section 4 (printed `SEKSYON.`), Article XI Section 13 (`SEKYON 13.`), Article XVI Section 5 (`SEKSYONS 5.`). The part of Article IX headed `K.` in the source (Komisyon sa Halalan) is filed as `art-09-c-` (Commission on Elections).
"""

def main():
    repo = sys.argv[1]
    pdf = fetch(URL); sha = hashlib.sha256(pdf).hexdigest()
    files = parse(pdftotext(pdf, 'layout'))
    ok, bad = verify(files, pdftotext(pdf, 'raw'))
    print('files matching the source: %d/%d' % (ok, len(files)), bad)
    assert ok == len(files) and not bad
    tree = [os.path.basename(x) for x in git(repo, 'ls-tree', '--name-only', 'origin/main', BASE + '/').decode().split('\n') if x]
    en = set(f for f in tree if f.startswith('art-') or f == 'preamble.md')
    print('only English:', sorted(en - set(files)), 'only Filipino:', sorted(set(files) - en))
    assert en == set(files)
    out = {BASE + '/fil/' + k: v.encode('utf8') for k, v in files.items()}
    out[BASE + '/fil/README.md'] = README.format(n=len(files), url=URL, sha=sha).encode('utf8')
    out['tools/constitution/append_fil.py'] = open(__file__, 'rb').read()
    msg = ('1987 Const. (fil): Ang 1987 Konstitusyon ng Republika ng Pilipinas, Filipino na teksto\n\n'
           'Filipino text of the Constitution as ratified on 1987-02-02, one file per Section with the names of the English files, in constitution/constitution/fil/.\n\n'
           'Kind: constitution\nIn-force: 1987-02-02\nSource: %s\nSource-sha256: %s\n' % (URL, sha))
    c = commit_files(repo, out, msg, '1987 Constitution', 'constitution-1987-fil@officialgazette.gov.ph.invalid', '1987-02-02T12:00:00+0800', 'philippines')
    print(c)
    if '--push' in sys.argv:
        print(git(repo, 'push', 'origin', '%s:refs/heads/main' % c).decode())

if __name__ == '__main__':
    main()
