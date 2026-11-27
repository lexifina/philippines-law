# Structure

| Folder | What it holds |
| --- | --- |
| `constitution/constitution/` | The 1987 Constitution, one file per section (`art-03-sec-01.md`) |
| `ra/<year>/<number>/` | Republic Acts (1946 on), by the year each took effect: `ra/2019/11232/` is the Revised Corporation Code |
| `act/<year>/<number>/` | Acts of the Philippine Commission and the Philippine Legislature (1900 to 1935): `act/1932/3815/` is the Revised Penal Code |
| `ca/<year>/<number>/` | Commonwealth Acts (1935 to 1946) |
| `pd/<year>/<number>/` | Presidential Decrees (1972 to 1986): `pd/1974/442/` is the Labor Code |
| `bp/<year>/<number>/` | Batas Pambansa (1978 to 1986) |
| `eo/<year>/<number>/` | Executive Orders: `eo/1988/209/` is the Family Code (Executive Order No. 209 of 1987, in force 1988) |
| `ra/1950/386/` | The Civil Code (Republic Act No. 386, in force 30 August 1950) |
| `rules-of-court/rule-NNN/` | The Rules of Court promulgated by the Supreme Court (1964 Rules; Rules 128 to 134 replaced by the 1989 Revised Rules on Evidence), one file per section (`rule-045/sec-001.md`) |
| `data/` | `laws.csv` (every law, with the days it was enacted, published and took effect), `paths.json` (every law's id and folder), `commits.csv` |
| `tools/` | `on.py` (a law on a given day) and the build checks |

Each act folder holds one file per section or article (`sec-001.md`, `art-0001.md`; the width follows the act's
highest number), `preamble.md` where the act has one, and a `README.md` listing its provisions. The year in a folder
name is the year the act took effect. No folder holds more than 1,000 entries.

Case law is in the private companion repository `lexifina/philippines-law-caselaw`.

## Dates

Each version is one commit, dated 12:00 Asia/Manila on the day it took effect, which its `In-force:` trailer repeats;
`In-force-basis:` says where that day comes from when it is not the act's own effectivity clause. Git cannot store
dates before 1970, so earlier versions are dated from 1970-01-01, one second apart, with the real day in `In-force:`.
No date in this repository is the day we downloaded anything.
