"""Build the edition "Whose Merrick? Two accounts of one life, 1862-1884": TEI in, plain HTML out.

Adapted from the week 9 script of Text as Data (build_edition.py, the Class Tradition edition).
It turns each text, the pamphlet (1884) and the memoir (1923), into a page of its own:
the facsimile and the transcription, linked line by line. It reads tei/pamphlet.xml and
tei/memoir.xml, the images from sources/*/pages, and writes the edition to edition/ with the
stylesheet, the script and the images. The result needs no server: open edition/index.html.

Run:  python build_edition.py
"""
import csv
import difflib
import html
import json
import re
import shutil
from pathlib import Path

from lxml import etree

# --- Settings -----------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
WITNESSES = HERE / 'tei'                  # pamphlet.xml and memoir.xml (links.xml is read separately)
IMAGES = {'pamphlet': HERE / 'sources' / 'pamphlet' / 'pages',
          'memoir': HERE / 'sources' / 'memoir' / 'pages'}
SENTENCES = None
SITE = HERE / 'edition'                   # where the edition is written (emptied first!)
ASSETS = HERE / 'assets'                  # style.css and edition.js, copied into SITE at every build
LEAVE_OUT = set()                         # sigla to leave out; empty: all 21, W and X (alpha and beta) included
BASE = 'W'                                # the synoptic view marks where each witness differs from this one: W is alpha, the first copy
MARKS = True                              # False: the columns side by side, unmarked (a translation, say)
ALIGNMENT = False                         # one sentence at a time: CollateX's alignment (week 6) and every version
TITLE = 'Whose Merrick? Two accounts of one life, 1862–1884'

NS = {'tei': 'http://www.tei-c.org/ns/1.0'}
XML_ID = '{http://www.w3.org/XML/1998/namespace}id'
SIDES = {'r': 'recto', 'v': 'verso',
         'cover': 'cover', 'advert': 'advertisement', 'back': 'back cover', 'title': 'title page'}
NAMES = {'pamphlet': 'The pamphlet', 'memoir': 'The memoir'}   # Whose Merrick: the menu names of the two texts


def name(el):
    """The name of an element without its namespace: '{http://...}lb' -> 'lb'."""
    return etree.QName(el).localname


def side_label(n):
    """'r' -> 'recto', 'v' -> 'verso'; any other page name as it is: '3' -> 'page 3'."""
    return SIDES.get(n, f'page {n}')


def load_witnesses(folder=WITNESSES):
    """Every witness whose folder holds a TEI file with the folder's name: {'G': tree, ...}."""
    trees = {}
    for tei in sorted(folder.glob('*.xml')):
        if tei.stem != 'links' and tei.stem not in LEAVE_OUT:
            trees[tei.stem] = etree.parse(str(tei))
    return trees


# --- 1. From TEI to HTML (building_the_edition.ipynb, part 1) ----------------------------------------------
# Every TEI element becomes an HTML element with class="tei-NAME", so that CSS can style
# it. The table says which HTML element; anything not in it becomes a <span>, so nothing
# in your TEI is ever lost. Add a line when your TEI grows.
MAP = {
    'head': 'div',
    'p': 'div',
    'del': 'del',      # HTML has deletions and insertions too
    'add': 'ins',
    'abbr': 'abbr',
    'hi': 'em',
}

# What the converter remembers while it walks through the text.
state = {'line': None, 'notes': []}


def text(t):
    """A piece of text, labelled with the line it is on."""
    if not t:
        return ''
    if state['line'] is None or t.isspace():   # only spaces and line breaks: no label needed
        return html.escape(t)
    return f'<span class="t" data-line="{state["line"]}">{html.escape(t)}</span>'


def joined(t, following):
    """A word that runs on over the line break (<lb break="no"/>, week 6): no space before the break."""
    if t and following is not None and isinstance(following.tag, str) \
            and name(following) == 'lb' and following.get('break') == 'no':
        return t.rstrip()
    return t


def inner(el):
    """The text inside an element, then all its children, in order."""
    first = el[0] if len(el) else None
    return text(joined(el.text, first)) + ''.join(convert(child) for child in el)


def convert(el):
    """One TEI element, everything inside it, and the text that follows it, as HTML."""
    if not isinstance(el.tag, str):          # an XML comment: skip it, keep the text after it
        return text(joined(el.tail, el.getnext()))
    tag = name(el)
    if tag == 'lb':
        n = el.get('n')
        state['line'] = n
        every5 = ' every5' if n.isdigit() and int(n) % 5 == 0 else ''
        out = f'<span class="lb"><span class="ln{every5}">{n}</span></span>'
    elif tag == 'pb':
        out = f'<span class="pb">{side_label(el.get("n"))}</span>'
    elif tag == 's':
        n = el.get('n')
        out = f'<span class="s" id="s-{n}"><span class="sb"><span class="sn">{n}</span></span>{inner(el)}</span>'
    elif tag == 'note':
        out = note(el)
    elif tag == 'gap':                       # Whose Merrick: show where lines are left out
        out = '<div class="tei-gap" title="Lines outside the scope of this edition">[…]</div>'
    else:
        html_tag = MAP.get(tag, 'span')
        out = f'<{html_tag} class="tei-{tag}">{inner(el)}</{html_tag}>'
    return out + text(joined(el.tail, el.getnext()))


def note(el):
    """A note: a numbered button that opens it in place (a popover), and a footnote
    at the bottom of the page."""
    k = len(state['notes']) + 1
    line, state['line'] = state['line'], None   # a note is not part of a line
    content = inner(el)
    state['line'] = line
    # Whose Merrick: an author's footnote keeps its own number (n="1"); our glosses get a dagger
    mark = el.get('n') or ('†' if el.get('type') == 'gloss' else k)
    # in the list at the bottom: no line numbers, and no extra mark if the note carries its own (¹)
    plain = re.sub(r'<span class="lb"><span class="ln[^"]*">[^<]*</span></span>', '', content)
    state['notes'].append(('' if el.get('n') else mark, plain))
    return (f'<button class="note-ref" popovertarget="note-{k}">{mark}</button>'
            f'<span class="note-pop" id="note-{k}" popover>{content}</span>')


# --- 2. The facsimile (building_the_edition.ipynb, part 2) -------------------------------------------------
def facsimile(tree, letter):
    """One figure per side: the image, with the outline of every line over it.
    A TEI <zone points="x,y x,y ..."> has the same format as an SVG <polygon points>."""
    figures = []
    for surface in tree.iterfind('.//tei:surface', NS):
        side = side_label(surface.get(XML_ID, '').split('_')[-1])   # 'G_r' -> 'recto'
        image = surface.find('tei:graphic', NS).get('url')
        polygons = []
        for zone in surface.iterfind('tei:zone', NS):
            lb = tree.find(f'.//tei:lb[@facs="#{zone.get(XML_ID)}"]', NS)
            if lb is not None:
                polygons.append(f'<polygon points="{zone.get("points")}" data-line="{lb.get("n")}"/>')
        figures.append(f'''<figure class="facs">
      <img src="img/{image}" alt="Witness {letter}, {side}">
      <svg viewBox="0 0 {surface.get("lrx")} {surface.get("lry")}" fill="none">{"".join(polygons)}</svg>
      <figcaption>{side}</figcaption>
    </figure>''')
    return '\n    '.join(figures)


# --- 3. The synoptic view (building_the_edition.ipynb, part 3) ---------------------------------------------
SKIP = ('del', 'abbr', 'note', 'pc')   # left out of the reading text: what the scribe struck out, abbreviations, notes, line-end hyphens


def reading(el):
    """The text of an element as the scribe meant it, on one line."""
    return ' '.join(raw_reading(el).split())


def raw_reading(el):
    """The same, with its spaces and line breaks still as they are in the TEI."""
    parts = [el.text or '']
    for child in el:
        if isinstance(child.tag, str) and name(child) == 'lb' and child.get('break') == 'no':
            parts = [''.join(parts).rstrip()]           # a word runs on over the line break (week 6):
            parts.append((child.tail or '').lstrip())   # join its two halves, without a space
            continue
        if isinstance(child.tag, str) and name(child) not in SKIP:
            parts.append(raw_reading(child))
        parts.append(child.tail or '')
    return ''.join(parts)


def normalise(text):
    """Lowercase and drop punctuation, as in week 6: we compare words, not case or marks."""
    return ' '.join(re.sub(r'[^\w\s]', ' ', text.lower()).split())


def sentence_numbers(trees, base):
    """The numbers of the sentences, in order: from the list of the base text (week 5),
    or, without such a list, from the base witness itself."""
    if SENTENCES:
        return [row['n'] for row in csv.DictReader(open(SENTENCES, encoding='utf-8'), delimiter='\t')]
    return [s.get('n') for s in trees[base].iterfind('.//tei:s', NS)]


def marked(words, base_words):
    """The words of a reading, with <mark> around every word that differs from the base."""
    out = []
    matcher = difflib.SequenceMatcher(None, base_words, words, autojunk=False)
    for op, _, _, j1, j2 in matcher.get_opcodes():
        chunk = html.escape(' '.join(words[j1:j2]))
        if chunk:
            out.append(chunk if op == 'equal' else f'<mark>{chunk}</mark>')
    return ' '.join(out)


# --- 4. The pages ------------------------------------------------------------------------
def page(title, body, letters, current=''):
    """The frame of every page: head, menu, body, script."""
    tabs = ''
    for l in letters:
        here = ' class="current"' if l == current else ''
        tabs += f'<a href="{l}.html"{here}>{NAMES.get(l, l)}</a>'
    home = ' current' if current == 'index' else ''
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · {TITLE}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IM+Fell+English:ital@0;1&family=IM+Fell+English+SC&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;1,6..72,400&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
<header>
  <a class="brand{home}" href="index.html">Whose Merrick?</a>
  <nav class="witnesses">{tabs}</nav>
</header>
{body}
<script src="edition.js"></script>
</body>
</html>
'''


def witness_page(letter, tree, letters, figures=''):
    """The page of one witness: the facsimile left, the text right."""
    state['line'], state['notes'] = None, []
    text_html = convert(tree.find('.//tei:body', NS))
    notes = ''.join(f'<li style="list-style: none">{mark} {n}</li>'.replace('> ', '>') for mark, n in state['notes'])
    body = f'''<main class="witness lines">
  <section class="facs-col">
    {figures}
  </section>
  <section class="text-col">
    <h1>{NAMES.get(letter, letter)}</h1>
    <p class="hint">Point at a line to find it on the page; click it to scroll the image there.</p>
    <div class="text">{text_html}</div>
    <ol class="footnotes">{notes}</ol>
  </section>
</main>'''
    return page(NAMES.get(letter, letter), body, letters, current=letter)


def synopsis_page(trees, base=BASE, marks=MARKS):
    """One row per sentence, one column per witness, the base witness first."""
    if base not in trees:                 # no TEI file for the base (yet): take the first witness
        base = next(iter(trees))
    numbers = sentence_numbers(trees, base)
    readings = {letter: {s.get('n'): reading(s) for s in tree.iterfind('.//tei:s', NS)}
                for letter, tree in trees.items()}
    letters = [base] + [l for l in trees if l != base]
    boxes = ''
    for i, l in enumerate(letters):
        checked = ' checked' if i < 5 else ''   # the first five columns are shown when the page opens
        boxes += f'<label><input type="checkbox" value="{l}"{checked}> {l}</label>'
    head = ''.join(f'<th data-col="{l}">{l}</th>' for l in letters)
    rows = []
    for n in numbers:
        base_words = readings[base].get(n, '').split()
        cells = []
        for l in letters:
            words = readings[l].get(n)
            if words is None:
                cells.append(f'<td data-col="{l}" class="missing">(not in this witness)</td>')
            else:
                shown = marked(words.split(), base_words) if marks else html.escape(words)
                cells.append(f'<td data-col="{l}"><a href="{l}.html#s-{n}">{shown}</a></td>')
        rows.append(f'<tr><th>{n}</th>{"".join(cells)}</tr>')
    explain = f'<mark>Marked</mark> words differ from witness {base}.' if marks else ''
    body = f'''<main class="synopsis">
  <h1>Synoptic view</h1>
  <p>Every row is a sentence, numbered as in the base text. {explain}
     Click a reading to see it on its page.</p>
  <p class="boxes">Show: {boxes}</p>
  <div class="table-wrap">
    <table>
      <thead><tr><th>s</th>{head}</tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
</main>'''
    return page('Synoptic view', body, list(trees))


def version(s):
    """A sentence as it stands in the document: what the scribe struck out and added,
    abbreviations as written, a | where a line ends. The converter of section 1 does the work."""
    starts_on_new_line = len(s) and isinstance(s[0].tag, str) and name(s[0]) == 'lb' \
        and not (s.text or '').strip()
    before = s.xpath('preceding::tei:lb[1]', namespaces=NS)
    if starts_on_new_line or not before:
        state['line'] = None
    else:
        state['line'] = before[0].get('n')   # the sentence starts on a line that began before it
    return inner(s)                          # inner, not convert: <s> itself would bring a second id="s-…"


def alignment_page(trees, base=BASE):
    """One sentence at a time: the reading of every witness, word under word, as CollateX
    aligns it (week 6), and below it every version as it stands in the document.
    The links at the top and the arrows page through the sentences."""
    from collatex import Collation, collate   # only this page needs CollateX
    if base not in trees:
        base = next(iter(trees))
    numbers = sentence_numbers(trees, base)
    readings = {letter: {s.get('n'): reading(s) for s in tree.iterfind('.//tei:s', NS)}
                for letter, tree in trees.items()}
    elements = {letter: {s.get('n'): s for s in tree.iterfind('.//tei:s', NS)}
                for letter, tree in trees.items()}
    letters = [base] + [l for l in trees if l != base]
    state['notes'] = []                       # once for the page: every note gets its own number
    sections = []
    for i, n in enumerate(numbers):
        # every word twice: as the scribe wrote it ('t', shown) and normalised ('n', compared)
        present = [l for l in letters if readings[l].get(n)]
        witnesses = [{'id': l, 'tokens': [{'t': w, 'n': normalise(w) or w} for w in readings[l][n].split()]}
                     for l in present]
        if not witnesses:
            continue
        result = json.loads(collate(Collation.create_from_dict({'witnesses': witnesses}),
                                    output='json', segmentation=True))
        table = dict(zip(result['witnesses'], result['table']))   # siglum -> its row of cells
        width = len(result['table'][0])
        shown = {l: [' '.join(token['t'] for token in cell) if cell else '' for cell in table[l]] for l in present}
        first = present[0]                    # the base, unless the sentence is not in it
        rows = ''
        for l in letters:
            if l not in present:
                rows += (f'<tr data-col="{l}"><th><a href="{l}.html">{l}</a></th>'
                         f'<td class="missing" colspan="{width}">(not in this witness)</td></tr>')
                continue
            label = f'<th><a href="{l}.html#s-{n}">{l}</a></th>'
            cells = ''
            for c in range(width):
                differs = normalise(shown[l][c]) != normalise(shown[first][c])   # case and punctuation aside
                mark = ' class="var"' if differs else ''
                cells += f'<td{mark}>{html.escape(shown[l][c])}</td>'
            rows += f'<tr data-col="{l}">{label}{cells}</tr>'
        versions = ''
        for l in letters:
            if l in present:
                versions += (f'<div class="version" data-col="{l}"><a href="{l}.html#s-{n}">{l}</a>'
                             f'<span class="dipl">{version(elements[l][n])}</span></div>')
            else:
                versions += (f'<div class="version" data-col="{l}"><a href="{l}.html">{l}</a>'
                             f'<span class="missing">(not in this witness)</span></div>')
        before = f'<a href="#s-{numbers[i - 1]}">&larr; {numbers[i - 1]}</a>' if i > 0 else ''
        after = f'<a href="#s-{numbers[i + 1]}">{numbers[i + 1]} &rarr;</a>' if i + 1 < len(numbers) else ''
        sections.append(f'''<section class="sentence" id="s-{n}">
    <h2>Sentence {n} <span class="pager">{before} {after}</span></h2>
    <div class="table-wrap"><table><tbody>{rows}</tbody></table></div>
    <h3>The versions, as they stand in the documents</h3>
    {versions}
  </section>''')
    jump = ''.join(f'<a href="#s-{n}">{n}</a>' for n in numbers)
    boxes = ''.join(f'<label><input type="checkbox" value="{l}" checked> {l}</label>' for l in letters)
    body = f'''<main class="alignment">
  <h1>Sentence by sentence</h1>
  <p>One sentence at a time. The table shows what every witness reads, word under word, as CollateX
     aligns it; what the scribe struck out is left out. <mark>Coloured</mark> words differ from witness {base};
     capitals and punctuation do not count. Below the table, every version as it stands in the document:
     <span class="dipl"><del>struck out</del>, <ins>added</ins></span>, and a | where a line ends.
     Click a witness to read the sentence on its page.</p>
  <nav class="jump">Sentence: {jump}</nav>
  <p class="boxes">Show: {boxes}</p>
  {"".join(sections)}
</main>'''
    return page('Sentence by sentence', body, list(trees))


def index_page(letters):
    links = ''.join(f'<li><a href="{l}.html">{NAMES.get(l, l)}</a></li>' for l in letters)
    body = f'''<main class="intro">
  <h1>Whose Merrick?</h1>
  <p class="motto">Two accounts of one life, 1862–1884</p>
  <p class="motto">One life, two tellers</p>
  <p>In November 1884, a young man from Leicester was exhibited for twopence in an empty shop opposite the London Hospital. Visitors could buy a short pamphlet recounting his life. Among them was the surgeon Frederick Treves, who forty years later would write his own account of Joseph Merrick.</p>
  <p>This edition sets the two accounts side by side, focusing on Merrick's life up to the day Treves first saw him. Neither is Merrick unmediated. The pamphlet was sold at his exhibition, and others may have had a hand in it; the memoir is Treves's own. But only one of them is told in the first person.</p>
  <p>Read the two accounts together, follow the links between them, and explore how Merrick's voice is presented in each.</p>
  <p>Merrick was exhibited as "the Elephant Man". The edition uses that name, and words such as "creature" and "specimen", only where the sources use them, as evidence of how he was seen.</p>
  <ul class="list">{links}</ul>
</main>'''
    return page('Edition', body, letters, current='index')


def copy_assets(trees):
    """The stylesheet, the script, and every image that a TEI file names in a <graphic>."""
    (SITE / 'img').mkdir(parents=True, exist_ok=True)
    for asset in ('style.css', 'edition.js'):
        shutil.copy(ASSETS / asset, SITE / asset)
    for letter, tree in trees.items():
        for graphic in tree.iterfind('.//tei:graphic', NS):
            shutil.copy(IMAGES[letter] / graphic.get('url'), SITE / 'img')


# --- 5. Build -----------------------------------------------------------------------------
if __name__ == '__main__':
    trees = load_witnesses()
    if not trees:
        raise SystemExit(f'No witnesses in {WITNESSES}: every witness needs a folder K/ with K.xml in it.')
    letters = sorted(trees, key=lambda l: list(NAMES).index(l) if l in NAMES else 99)   # the pamphlet first
    if ALIGNMENT:
        try:
            import collatex   # only checks that it is there: the sentence-by-sentence page needs it
        except ImportError:
            print('CollateX is not installed (week 6: %pip install collatex): no sentence-by-sentence page.')
            ALIGNMENT = False
    shutil.rmtree(SITE, ignore_errors=True)
    copy_assets(trees)
    for letter, tree in trees.items():
        html_page = witness_page(letter, tree, letters, facsimile(tree, letter))
        (SITE / f'{letter}.html').write_text(html_page, encoding='utf-8')
    if ALIGNMENT:
        (SITE / 'alignment.html').write_text(alignment_page(trees), encoding='utf-8')
    (SITE / 'index.html').write_text(index_page(letters), encoding='utf-8')
    print(f'{len(letters)} texts and an index written to {SITE}')
