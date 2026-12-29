# Whose Merrick? Two accounts of one life, 1862–1884

A digital edition that sets two accounts of Joseph Carey Merrick's life side by side: the pamphlet sold at his exhibition in 1884, told in the first person, and the first chapter of the surgeon Frederick Treves's memoir (1923). It asks whose voice tells the life, and what each teller leaves out.

Edited by Yousra Bouzid, final project for Text as Data (Prof. Mike Kestemont and Dr. Sofie Moors), MA in Digital Text Analysis, University of Antwerp, 2026–2027.

**Read the edition:** https://bouzidyousra.github.io/whose-merrick/edition/

## What is in this repository

| Folder or file | What it holds |
|---|---|
| `sources/` | Page images of both texts (`pages/`), cropped or rendered from the scans |
| `transcription/` | PAGE XML exported from eScriptorium: the pamphlet by hand, the memoir HTR output (`_htr`) and its correction (see `transcription/README.txt`) |
| `tei/` | The TEI of both texts (`pamphlet.xml`, `memoir.xml`) and the links between them (`links.xml`) |
| `scripts/` | Notebooks: crop the pamphlet scans, render the memoir pages, prepare the eScriptorium import, PAGE to TEI, CER and WER |
| `build_edition.py`, `assets/` | The script that builds the website from the TEI, and its stylesheet and JavaScript |
| `edition/` | The generated website. Never edited by hand: rebuild it instead |
| `reflection/` | The reflection, in LaTeX (DTA template) |
| `ai-use.md` | How AI was used, and how its output was checked |

## Pipeline

| Step | Tool | Result |
|---|---|---|
| 1. Images | `scripts/crop_pamphlet.ipynb`, `scripts/extract_memoir.ipynb` | `sources/*/pages/` |
| 2. Segment and transcribe | eScriptorium; pamphlet by hand, memoir with the McCATMuS model, then corrected | `transcription/` |
| 3. Measure the model | `scripts/cer.ipynb` | Pamphlet text pages CER 1.9 %; memoir CER 1.1 % |
| 4. Convert to TEI | `scripts/page_to_tei.ipynb` | `tei/*.xml` (then encoded by hand) |
| 5. Annotate | by hand in the TEI | themes, voice, words explained, `tei/links.xml` |
| 6. Build the site | `python build_edition.py` | `edition/` |

## How to run

In the Anaconda Prompt, from the repository folder:

```
conda env create -f environment.yml
conda activate whose-merrick
python build_edition.py
```

Then open `edition/index.html` in a browser. The notebooks in `scripts/` run in the same environment.

## Sources

| | Text | Facsimiles |
|---|---|---|
| Pamphlet | *The Life and Adventures of Joseph Carey Merrick* (Leicester, 1884) | Queen Mary University of London Library Services, WZ308.E1 MER, a facsimile of the British Library copy (1878.d.12.(50.)) |
| Memoir | Frederick Treves, *The Elephant Man and Other Reminiscences* (London: Cassell, 1923), chapter 1, pp. 1–17 with passages omitted | Internet Archive |

## Licence

| What | Licence |
|---|---|
| Both texts | Public domain |
| Pamphlet facsimiles | Copyright expired; reproduced with permission and credit, Queen Mary University of London Library Services (WZ308.E1 MER) |
| Memoir facsimiles | Public domain; scan by the Internet Archive from a University of Toronto copy |
| Transcriptions, TEI encoding, links and notes | CC BY 4.0 |
| Code | MIT (see `LICENSE`) |
| Fonts and libraries | IM Fell English, Newsreader and Amiri (SIL Open Font License), StPageFlip (MIT) |

## How to cite

Bouzid, Yousra (ed.). 2026. *Whose Merrick? Two accounts of one life, 1862–1884*. Digital edition, version 1.0.0. Zenodo. https://doi.org/10.5281/zenodo.25770979

The citation details are also in `CITATION.cff`.
