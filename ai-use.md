# Use of AI

I used Claude (Anthropic) throughout this project, and ChatGPT (OpenAI) for a smaller part. Below is what each was used for, what I did with the output, and how I checked it. The transcription, the TEI encoding and the argument of the edition are my own work. This file was drafted by Claude from the project's working notes, then checked and edited by me.

## Tools

- **Claude (Anthropic)**, Opus models, used in a Claude project: one coordinating chat with a shared project memory, and separate task threads (setup and build). Period: December 2026.
- **ChatGPT (OpenAI)**: for second opinions on the interface mock-up and on the idea of some annotation layers (not on the encoding itself).
- **McCATMuS** (HTR model, Zenodo 13788177, CC BY) in eScriptorium, for the memoir and for a test run on the pamphlet. See *HTR* below.

## What AI did

**Planning**
- Kept a plan document and a log of editorial and technical decisions, from my instructions and choices.

**Notebooks and scripts**
- For `scripts/page_to_tei.ipynb` and `scripts/cer.ipynb`, Claude gave the steps and the code, adapted from the week 4 to 6 lesson notebooks. I ran every cell, reviewed the code line by line against the lessons, and wrote the Markdown cells, as revision for the exam.
- Suggested how to render the memoir PDF pages as images (pypdfium2, 300 dpi), used in `scripts/extract_memoir.ipynb`.
- Worked out the reading order of the pamphlet's cover and advertisement lines from their coordinates in the PAGE files, since eScriptorium had them in the wrong order. I applied the new order in the TEI myself.

**TEI (advice and checks only)**
- Claude did not write any TEI. For each step it named the element from the lessons and where it applies, and after each step it checked my file and told me what was wrong.
- Elements that are not in the lessons were suggested by Claude: `<note place="foot">`, for Treves's own footnote on p. 7 of the memoir, and `standOff`, `linkGrp`, `link` and `ptr` for the links file. Everything else uses elements from the lessons and the week 9 tutorial (`fw`, `head`, `choice`, `add`, `unclear`, `gap`, `hi`, `lb break="no"`, `seg ana`, `taxonomy`, `note type="gloss"`).
- Pointed out the 18 words split across two lines, so that I could mark them with `<lb break="no"/>`.

**Words explained, link notes and editor's notes**
- Glosses: the idea of explaining words, and the choice of which words, are mine. Claude drafted the short definitions, as a dictionary lookup, to save time. I checked each one and placed them in the TEI myself.
- Link notes: I chose every link between the two texts and its type. Claude drafted the wording of the notes from my own comparison of the passages; I checked and edited each one, and encoded them in `links.xml` myself.
- Editor's notes: the two notes in the interface (the birth year, and what "voice" means) were my idea, as was where they appear and how they open. Claude drafted the sentences to my brief; I edited and approved them.

**The interface**
- Claude wrote the code of the website: `build_edition.py` (adapted from the week 9 script), `assets/style.css` and the JavaScript inside the generated pages. The page-turning view was my idea; it uses the StPageFlip library (MIT).
- The design went through more than 60 versions of the full interface and about a dozen sheets of options (fonts, headers, timeline, marks for explained words, and others). For each design question Claude built the previews; I chose among them, rejected many, or asked for changes. Ideas that came from me include the title appearing letter by letter like letterpress type, the tick boxes that switch each layer on and off, and the black-and-white symbols on the timeline.
- Claude tested the pages in a headless browser (laptop and phone width) after each change. I checked every page in my own browser and on my phone.

**Reflection**
- The reflection is written by me. Claude only gave comments on my drafts in the chat.

## What I did myself

- Chose the object, the question and the scope, and obtained the scans and permissions.
- Segmented both texts in eScriptorium, transcribed the pamphlet by hand, and corrected the HTR output of the memoir line by line.
- Encoded both texts in TEI: structure, page and line breaks, running heads, footnote, omissions, themes, voice, glosses.
- Compared the two texts passage by passage, chose the 21 links and their types, and wrote the argument they support.
- Made the design decisions of the interface, and wrote the home page introduction.
- Wrote the reflection.

## HTR

- Model: McCATMuS in eScriptorium. Ground truth: my own hand transcription (pamphlet) and my corrected transcription (memoir).
- Pamphlet, text pages: CER 1.9 %, WER 9.6 %. All pages, including cover and advertisement: CER 6.9 %. The pamphlet itself was transcribed by hand, so the HTR run was only a measurement.
- Memoir: CER 1.1 %, WER 5.4 % before correction.
- Method and results: `scripts/cer.ipynb` (week 6 lesson method).

## What I did not check by hand

- I did not read the interface code line by line. I tested what it does, page by page, in the browser.

## Rules I followed

- Course rule (project brief §7, week 9 tutorial §2): AI may write the script, stylesheet and JavaScript, not the TEI.
- Lesson elements only in the TEI; any element outside the lessons is listed above as suggested by AI.
- Every AI output was checked before it went into the edition; anything not checked by hand is listed above.
