# Use of AI

I used Claude (Anthropic) throughout and ChatGPT (OpenAI) for a smaller part. The transcription, the TEI encoding and the argument are my own work. This file was drafted by Claude from the project notes and checked and edited by me.

## Tools

- **Claude (Anthropic)**, Opus models, in a Claude project with a shared memory and separate threads (setup, build). December 2026.
- **ChatGPT (OpenAI)**: second opinions on the interface mock-up and on the idea of some annotation layers.
- **McCATMuS** (HTR model, Zenodo 13788177, CC BY) in eScriptorium, suggested by Claude as the best fit for my texts. See *HTR* below.

## What AI did

**Planning**
- Kept a plan document and a decisions log, from my instructions and choices.

**Notebooks and scripts**
- `scripts/page_to_tei.ipynb` and `scripts/cer.ipynb`: Claude gave the steps and code, adapted from the week 4–6 lessons. I ran every cell, reviewed the code line by line against the lessons, and wrote the Markdown cells.
- Suggested rendering the memoir PDF with pypdfium2 at 300 dpi (`scripts/extract_memoir.ipynb`).
- `tests/test_tei.py`: Claude wrote the four tests, following the Session 10 testing lesson. I ran them.
- Worked out the reading order of the pamphlet cover and advert lines from their PAGE coordinates. I applied it in the TEI.

**TEI (advice and checks only)**
- Claude wrote no TEI. It named the lesson element for each step and checked my file afterwards.
- Not in the lessons, suggested by Claude: `<note place="foot">` (Treves's footnote, p. 7), `standOff`, `linkGrp`, `link` and `ptr` (links file), `rend="smallcaps"` (small capitals in two advert lines) and `rend="indent"` (paragraphs indented in print). All other elements come from the lessons and the week 9 tutorial.
- Pointed out the 18 words split across lines (marked with `break="no"` on their `<lb>`). I encoded them.

**Glosses, link notes and editor's notes**
- Glosses: the idea and the choice of words are mine. Claude drafted the definitions as a dictionary lookup; I checked them and placed them in the TEI.
- Link notes: I chose every link and its type. Claude drafted the wording from my comparison of the passages; I edited each note and encoded them in `links.xml`.
- Editor's notes (birth year, "voice"): my idea, placement and behaviour. Claude drafted the sentences to my brief; I edited them.

**Interface**
- Claude wrote `build_edition.py` (adapted from the week 9 script), `assets/style.css` and the JavaScript. Page-turning (my idea) uses StPageFlip (MIT).
- More than 60 versions and about a dozen option sheets. Claude built the previews; I chose, rejected or asked for changes. My ideas include, among others, the letterpress-style title, the tick boxes for each layer and the black-and-white timeline symbols.
- Claude tested in a headless browser at laptop and phone width; I checked every page in my browser and on my phone.

**Reflection**
- I drafted the reflection in Microsoft Word. Claude commented on drafts and suggested phrasing for some passages, which I paraphrased, and helped me trim it to the word limit.
- Claude converted it to LaTeX, keeping my wording (it only added a table reference and two error rates in the Method section), added the footnotes, references and table layout, and set the interface names in the edition's menu font. Figure 1 is mine.

## What I did myself

- Chose the object, question and scope; obtained the scans and permissions.
- Segmented both texts in eScriptorium, transcribed the pamphlet by hand, corrected the memoir HTR line by line.
- Encoded both texts in TEI: structure, breaks, running heads, footnote, omissions, themes, voice, glosses.
- Compared the texts, chose the 21 links and their types, and wrote the argument.
- Made the design decisions and wrote the home page introduction.
- Wrote the reflection (AI help listed under *Reflection* above).

## HTR

- McCATMuS in eScriptorium; ground truth = my hand transcription (pamphlet) and corrected transcription (memoir).
- Pamphlet text pages: CER 1.9 %, WER 9.6 % (all pages: CER 6.9 %). A measurement only; the pamphlet was transcribed by hand.
- Memoir: CER 1.1 %, WER 5.4 % before correction.
- Method: `scripts/cer.ipynb` (week 6 lesson).

## Not checked by hand

- The interface code, which I tested page by page in the browser rather than reading line by line.

## Rules followed

- Course rule (brief §7, week 9 tutorial §2): AI may write scripts, stylesheet and JavaScript, not the TEI.
- Lesson elements only; anything else is listed above.
- Every AI output was checked before use.
