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
SLIP_SCRIPT = r"""<script>
// Editor's notes as printer's slips: pointing at the word shows the slip (mouse), a click or Enter pins it
// (and is how phones open it); a click elsewhere or Esc closes it
function slipOpen(c, on) {
  c.classList.toggle('open', on); c.setAttribute('aria-expanded', on);
  if (!on) { c.classList.remove('pinned'); return; }
  // keep the slip inside the screen (phones): slide it left or right if it sticks out
  const sl = c.querySelector('.slip'); sl.style.left = '';
  const r = sl.getBoundingClientRect(), pad = 10, vw = document.documentElement.clientWidth;
  if (r.right > vw - pad) sl.style.left = (sl.offsetLeft - (r.right - vw + pad)) + 'px';
  const r2 = sl.getBoundingClientRect();
  if (r2.left < pad) sl.style.left = (sl.offsetLeft + (pad - r2.left)) + 'px';
}
document.addEventListener('click', e => {
  if (e.target.closest('.slip')) return;
  const c = e.target.closest('.slp');
  document.querySelectorAll('.slp.open').forEach(x => { if (x !== c) slipOpen(x, false); });
  if (c) { const pin = !c.classList.contains('pinned'); slipOpen(c, pin); c.classList.toggle('pinned', pin); }
});
if (matchMedia('(hover: hover)').matches) {
  document.querySelectorAll('.slp').forEach(c => {
    let t;
    c.addEventListener('mouseenter', () => { clearTimeout(t); if (!c.classList.contains('open')) slipOpen(c, true); });
    c.addEventListener('mouseleave', () => { if (!c.classList.contains('pinned')) t = setTimeout(() => slipOpen(c, false), 300); });
  });
}
document.addEventListener('keydown', e => {
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('.slp')) { e.preventDefault(); e.target.click(); }
  if (e.key === 'Escape') document.querySelectorAll('.slp.open').forEach(x => slipOpen(x, false));
});
</script>"""


def page(title, body, letters, current=''):
    """The frame of every page: head, menu (the black bar of the interface), body, imprint, script."""
    def here(*names):
        return ' aria-current="page"' if current in names else ''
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
{INK_FILTERS}
<header><div class="bar">
  <a class="brand" href="index.html"{here('index')}>Whose Merrick?</a>
  <nav>
    <a href="sidebyside.html"{here('sbs')}>Side by side</a>
    <a href="{letters[0]}.html"{here(*letters)}>Page by page</a>
    <a href="timeline.html"{here('timeline')}>Timeline</a>
    <a href="about.html"{here('about')}>About</a>
  </nav>
</div></header>
<main>
{body}
</main>
<footer><div class="imprint">Whose Merrick? Two accounts of one life, 1862–1884<br>Edited by Yousra Bouzid · University of Antwerp · 2026–2027</div></footer>
<script src="edition.js"></script>
{SLIP_SCRIPT}
</body>
</html>
'''


# the hatching and the ink of the titles (SVG filters, used by the stylesheet)
INK_FILTERS = '''<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><pattern id="hatch" width="3" height="3" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="3" height="3" fill="#f4f3ef"/><line x1="0" y1="0" x2="0" y2="3" stroke="#1a1a1a" stroke-width="1.6"/></pattern></defs></svg>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="charcoal" x="-4%" y="-8%" width="108%" height="116%"><feTurbulence type="fractalNoise" baseFrequency="1.35" numOctaves="2" seed="11" result="n"/><feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -3.2 2.75" result="m"/><feComposite in="SourceGraphic" in2="m" operator="in" result="s"/><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="2" seed="3" result="t"/><feDisplacementMap in="s" in2="t" scale="2.2"/></filter><filter id="ink" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="3" result="t"/><feDisplacementMap in="SourceGraphic" in2="t" scale="1.8"/></filter></svg>'''


def witness_page(letter, tree, letters, figures=''):
    """The page of one witness: the facsimile left, the text right."""
    state['line'], state['notes'] = None, []
    text_html = convert(tree.find('.//tei:body', NS))
    notes = ''.join(f'<li style="list-style: none">{mark} {n}</li>'.replace('> ', '>') for mark, n in state['notes'])
    tabs = ''.join(f'<a href="{l}.html"{" class=\"on\"" if l == letter else ""}>{NAMES.get(l, l)}</a>' for l in letters)
    body = f'''<section class="view on" id="docs">
  <h2>Page by page</h2>
  <p class="question">Each account can also be read on its own, page by page: the pamphlet in Merrick's voice, or the memoir in Treves's.</p>
  <div class="doctabs">{tabs}</div>
  <p class="srcline">Point at a line to find it on the page; click it to scroll the image there.</p>
  <div class="witness by-line">
    <div class="facs-col">
      {figures}
    </div>
    <div class="text-col">
      <div class="text">{text_html}</div>
      <ol class="footnotes">{notes}</ol>
    </div>
  </div>
</section>'''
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
    """Home: the title, the two texts as plates, the motto, a strip of the timeline, and the introduction."""
    dots = ''.join(f'<circle cx="{20 + (e["y"] - 1860) * 860 / 30:.1f}" cy="20" r="5" fill="{ {"merrick": "#1a1a1a", "treves": "#f4f3ef", "both": "url(#hatch)"}[e["who"]] }" stroke="#1a1a1a" stroke-width="1.3"/>'
                   for e in EVENTS)
    ticks = ''.join(f'<line x1="{20 + (y - 1860) * 860 / 30:.1f}" y1="16" x2="{20 + (y - 1860) * 860 / 30:.1f}" y2="24" stroke="#4a4a4a"/>'
                    f'<text x="{20 + (y - 1860) * 860 / 30:.1f}" y="42" text-anchor="middle">{y}</text>' for y in (1860, 1884, 1890))
    body = f'''<section class="view on" id="home">
  <div class="hero">
    <h1><span class="stage"><span class="print">Whose Merrick?</span></span></h1>
    <div class="sub">Two accounts of one life, 1862–1884</div>
    <p class="question">Whose voice tells the life of Joseph Carey Merrick, and what does each teller leave out?</p>
  </div>
  <div class="facing">
    <figure>
      <a href="pamphlet.html"><span class="platewrap"><span class="plate straight"><span class="clip"><img src="img/pamphlet_01.jpg" alt="Cover of the 1884 pamphlet, The Life and Adventures of Joseph Carey Merrick"></span></span></span></a>
      <figcaption><b>In his voice</b>The pamphlet sold at his exhibition, 1884</figcaption>
    </figure>
    <div class="between">
      <span class="motto">One life, two tellers</span>
      <a class="btn" href="sidebyside.html">Read them side by side</a>
    </div>
    <figure>
      <a href="memoir.html"><span class="platewrap"><span class="plate"><img src="img/memoir_title.jpg" alt="Title page of Treves, The Elephant Man and Other Reminiscences, 1923"></span></span></a>
      <figcaption><b>In Treves's voice</b>The surgeon's memoir, written in 1923</figcaption>
    </figure>
  </div>
  <div class="strip">
    <a href="timeline.html" aria-label="Open the timeline"><svg viewBox="0 0 900 46" aria-label="Timeline strip 1860 to 1890">
      <line x1="20" y1="20" x2="737" y2="20" stroke="#1a1a1a" stroke-width="1.5"/>
      <line x1="737" y1="20" x2="880" y2="20" stroke="#b9b9b9" stroke-width="1.5" stroke-dasharray="4 4"/>
      <g font-family="Georgia" font-size="12" fill="#4a4a4a">{ticks}</g>
      <g>{dots}</g>
    </svg></a>
    <p>The years both texts cover · <a class="tl-link" href="timeline.html">Open the timeline</a></p>
  </div>
  <div class="about">
    <p>In November 1884, a young man from Leicester was exhibited for twopence in an empty shop opposite the London Hospital. Visitors could buy a short pamphlet recounting his life. Among them was the surgeon Frederick Treves, who forty years later would write his own account of Joseph Merrick.</p>
    <p>This edition sets the two accounts side by side, focusing on Merrick's life up to the day Treves first saw him. Neither is Merrick <span class="qlink slp" tabindex="0" role="button" aria-expanded="false">unmediated<span class="slip" role="note"><span class="lab">Editor’s note</span>The pamphlet's first-person narrator, its voice, is attributed to Merrick; whether he wrote or dictated the text cannot be confirmed, and this edition reads it as his.<a class="more" href="about.html#voice">See Editorial principles ›</a></span></span>. The pamphlet was sold at his exhibition, and others may have had a hand in it; the memoir is Treves's own. But only one of them is told in the first person.</p>
    <p>Read the two accounts together, follow the links between them, and explore how Merrick's voice is presented in each.</p>
    <p class="lang">Merrick was exhibited as "the Elephant Man". The edition uses that name, and words such as "creature" and "specimen", only where the sources use them, as evidence of how he was seen.</p>
  </div>
</section>
<script>{HOME_SCRIPT}</script>'''
    return page('Home', body, letters, current='index')


# the title is "struck" letter by letter, each with its own ink, at every visit (not with reduced motion)
HOME_SCRIPT = r'''
function titleAnim() {
  const pr = document.querySelector('.hero h1 .print'); if (!pr) return;
  const title = pr.textContent;      // one span per letter; the space gets class "sp" so phones can break the title there
  pr.innerHTML = [...title].map(c => c === ' ' ? '<span class="sp">&nbsp;</span>' : `<span>${c}</span>`).join('');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { pr.style.opacity = 1; return; }
  const ch = [...pr.children], per = 2.2 / ch.length; let s = 11;
  const r = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  ch.forEach((el, i) => { const o = (0.72 + r() * 0.22).toFixed(2), d = i * per + r() * 0.05;
    el.animate([{opacity: 0}, {opacity: 0, offset: .01}, {opacity: o, offset: .02}, {opacity: o}], {duration: 300, delay: d * 1000, fill: 'both'});
    el.animate([{opacity: o}, {opacity: 1}], {duration: 500, delay: (2.35 + r() * 0.2) * 1000, fill: 'forwards', composite: 'replace'}); });
}
document.fonts.ready.then(titleAnim);
'''


def copy_assets(trees):
    """The stylesheet, the script, and every image that a TEI file names in a <graphic>."""
    (SITE / 'img').mkdir(parents=True, exist_ok=True)
    for asset in ('style.css', 'edition.js'):
        shutil.copy(ASSETS / asset, SITE / asset)
    for letter, tree in trees.items():
        for graphic in tree.iterfind('.//tei:graphic', NS):
            shutil.copy(IMAGES[letter] / graphic.get('url'), SITE / 'img')


# --- 4b. Side by side (Whose Merrick) ----------------------------------------------------------------
# The two texts as reading text in two columns, with the three layers of the annotation:
# voice and themes (the @ana of <p> and <seg>, week 9 tutorial section 4) and the links (tei/links.xml).
LINKS_FILE = WITNESSES / 'links.xml'
VOICES = {'merrick': 'v-m', 'reported': 'v-mr', 'other': 'v-o'}
GLOSS_FRAMES = False   # True: in Side by side, a glossed word gets a corner frame and its own hover card; False: the dagger only, as in Page by page
RELATIONS = {'convergence': 'Convergence', 'divergence': 'Divergence',
             'contradiction': 'Contradiction', 'silence': 'Silence'}
SKIP_FW = {'header', 'pageNum', 'sig', 'advert', 'imprint'}   # running heads, page numbers, signature mark, back matter
LINE = '\u2028'      # a line break while we build the reading text; joined up at the end
NOBREAK = '\u2029'   # <lb break="no"/> (week 6): a word broken over two lines


def load_links(trees):
    """Every <linkGrp> of links.xml: its type, subtype, note and the xml:ids it joins, numbered in the
    order of the pamphlet (link 1 is the first passage a reader meets)."""
    order = {seg.get(XML_ID): i for i, seg in enumerate(trees['pamphlet'].iter('{*}seg', '{*}head', '{*}p'))
             if seg.get(XML_ID)}
    groups = []
    for grp in etree.parse(str(LINKS_FILE)).iterfind('.//tei:linkGrp', NS):
        targets = ' '.join(t.get('target') for t in grp if isinstance(t.tag, str) and t.get('target'))
        ids = [t.split('#')[1] for t in targets.split()]
        groups.append({'rel': grp.get('type'), 'kind': grp.get('subtype') or '',
                       'note': ' '.join(''.join(grp.find('tei:desc', NS).itertext()).split()),
                       'ids': ids})
    groups.sort(key=lambda g: min(order.get(i, 10**6) for i in g['ids']))
    for n, g in enumerate(groups, 1):
        g['n'] = str(n)
    return groups


def theme_labels(tree):
    """The labels of the theme categories in the header (not the voices): {'origins': 'Origins', ...}."""
    return {c.get(XML_ID): ' '.join(''.join(c.find('tei:catDesc', NS).itertext()).split())
            for c in tree.iterfind('.//tei:category', NS) if c.get(XML_ID) not in VOICES}


def ed_mark(note_el, mark):
    """A note as a small mark that opens a card: † for our glosses, the author's own number for a footnote.
    The mark is drawn by the stylesheet (::after), so the reading text around it stays one word."""
    words = html.escape(' '.join(''.join(note_el.itertext()).split()), quote=True)
    label = 'Footnote' if note_el.get('n') else 'Word explained'
    return f'<span class="ed" data-mark="{mark}" data-label="{label}" data-note="{words}"></span>'


def read(el, links_of, side):
    """One element as reading text: lines joined, page numbers kept as small markers."""
    if not isinstance(el.tag, str):
        return html.escape(el.tail or '')
    tag = name(el)
    tail = html.escape(el.tail or '')
    inside = lambda: html.escape(el.text or '') + ''.join(read(c, links_of, side) for c in el)
    if tag == 'lb':
        return (NOBREAK if el.get('break') == 'no' else LINE) + tail
    if tag == 'pb':
        n = el.get('n')
        if side == 'memoir' and n != 'title':      # the title page has its own label
            return f'<span class="pg">p. {n}</span>' + tail
        return tail
    if tag == 'fw':
        if el.get('type') in SKIP_FW:
            return tail
        label = {'cover': 'Cover', 'titlepage': 'Title page'}.get(el.get('type'), '')
        lines = inside().strip(LINE + ' \n').replace(LINE, ' / ')     # the lines of a cover or title page
        return f'<p class="share">[{label}] {lines}</p>' + tail
    if tag in ('add', 'expan'):      # later hands on the cover; the expansion is shown on the abbreviation
        return tail
    if tag == 'choice':
        abbr, expan = el.find('tei:abbr', NS), el.find('tei:expan', NS)
        return (f'<abbr data-full="{html.escape("".join(expan.itertext()), quote=True)}" tabindex="0">'
                f'{html.escape("".join(abbr.itertext()))}</abbr>' + tail)
    if tag == 'note':
        return ed_mark(el, el.get('n') or '†') + tail
    if tag == 'gap':
        return '<span class="gap">[ … ]</span>' + tail
    if tag in ('head', 'p', 'seg'):
        ana = (el.get('ana') or '').replace('#', '').split()
        voice = ' '.join(VOICES[a] for a in ana if a in VOICES)
        themes = ' '.join(a for a in ana if a not in VOICES)
        links = links_of.get(el.get(XML_ID), [])
        cls = (['sc'] if tag == 'head' else []) + ([voice] if voice else []) + (['seg'] if tag == 'seg' else [])
        if tag == 'p' and 'indent' in (el.get('rend') or '').split():     # first line indented, as printed
            cls.append('indent')
        attrs = f' class="{" ".join(cls)}"' if cls else ''
        if themes:
            attrs += f' data-themes="{themes}"'
        if links:
            attrs += (f' data-links="{" ".join("L" + g["n"] for g in links)}"'
                      f' data-rels="{" ".join(g["rel"] for g in links)}"')
        marks = ''.join(f'<sup class="lk" data-link="L{g["n"]}" data-rel="{g["rel"]}" '
                        f'title="Link {g["n"]} · {RELATIONS[g["rel"]]}{" (" + g["kind"] + ")" if g["kind"] else ""}">'
                        f'{g["n"]}</sup>' for g in links)
        if tag == 'seg':
            return f'<span{attrs}>{inside()}{marks}</span>' + tail
        return f'<p{attrs}>{inside()}{marks}</p>' + tail
    if tag == 'hi' and el.get('rend') in ('italic', 'smallcaps'):     # printed italics and small caps
        tags = ('<em>', '</em>') if el.get('rend') == 'italic' else ('<span class="sc">', '</span>')
        return tags[0] + inside() + tags[1] + tail
    return inside() + tail      # unclear, the drop-cap initial, and anything else: its text


def reading_text(tree, links_of, side):
    out = ''.join(read(c, links_of, side) for c in tree.find('.//tei:body', NS))
    # a word broken over two lines, <lb break="no"/>: joined, without its hyphen ("pro-" + "jected");
    # a hyphen at the end of any other line belongs to the word ("lullaby-" + "singing"): no space;
    # every other line end becomes a space
    page_no = r'(<span class="pg">[^<]*</span>)'      # a page number inside a broken word goes after it
    out = re.sub(r'-\s*((?:<[^>]+>)*)\s*' + page_no + r'\s*((?:<[^>]+>)*)\s*' + NOBREAK + r'\s*([^\s<]+)',
                 r'\1\3\4 \2', out)
    out = re.sub(r'-\s*((?:<[^>]+>)*)\s*' + NOBREAK + r'\s*', r'\1', out)
    out = re.sub(r'\s*' + NOBREAK + r'\s*', '', out)
    out = re.sub(r'-\s*((?:<[^>]+>)*)\s*' + page_no + r'\s*((?:<[^>]+>)*)\s*' + LINE + r'\s*([^\s<]+)',
                 r'-\1\3\4 \2', out)
    out = re.sub(r'-\s*((?:<[^>]+>)*)\s*' + LINE + r'\s*', r'-\1', out)
    out = out.replace(LINE, ' ')
    out = re.sub(r'\s+', ' ', out)
    out = re.sub(r'(<p[^>]*>) ', r'\1', out).replace(' </p>', '</p>')
    return out


SBS_SCRIPT = r'''
const LINKS = __LINKS__, THEMES = __THEMES__;
const sbs = document.getElementById('sbs'), note = document.getElementById('note');
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NAMES = {convergence: 'Convergence', divergence: 'Divergence', contradiction: 'Contradiction', silence: 'Silence'};
// scroll both columns to the first passage that matches
function show(h, offset) {     // scroll a column (not the page) so that h is in view
  const c = h.closest('.col'), cr = c.getBoundingClientRect();
  const top = h.getBoundingClientRect().top - cr.top + c.scrollTop - offset;
  c.scrollTo({top: Math.max(0, top), behavior: RM ? 'auto' : 'smooth'});
  if (cr.top > innerHeight * .5) window.scrollBy({top: cr.top - 90, behavior: RM ? 'auto' : 'smooth'});
}
function jumpTo(sel) {
  ['colP', 'colT'].forEach(id => { const h = document.getElementById(id).querySelector(sel); if (h) show(h, 80); });
}
function keyFilter(input, keys, attr, onClass, after) {
  input.addEventListener('change', () => {
    sbs.classList.toggle(onClass, input.checked);
    if (!input.checked) { sbs.removeAttribute(attr); keys.forEach(k => k.classList.remove('on')); }
    if (after) after();
  });
  keys.forEach(k => k.addEventListener('click', () => {
    k.classList.toggle('on');
    if (k.classList.contains('on')) setTimeout(() => jumpTo(k.dataset.sel), 30);
    const v = keys.filter(x => x.classList.contains('on')).map(x => x.dataset.v).join(' ');
    if (v) sbs.setAttribute(attr, v); else sbs.removeAttribute(attr);
    if (after) after(k);
  }));
}
// 1. Voice
keyFilter(document.getElementById('tgVoice'), [...document.querySelectorAll('.kv')], 'data-vf', 'voice-on');
// 2. Links: the key counts the links of each type
const kf = [...document.querySelectorAll('.kf')];
kf.forEach(k => { const n = Object.values(LINKS).filter(l => l.rel === k.dataset.v).length;
  k.insertAdjacentHTML('beforeend', '<span class="n"> · ' + n + '</span>'); });
// when Links is switched off, or the chosen link's type is filtered out, the chosen link and its note go too
// (also when you click off the type of the chosen link, even if that leaves no filter on)
function dropHiddenLink(k) {
  const rel = document.getElementById('noteRel').dataset.rel;
  if (!rel || !note.classList.contains('show')) return;
  const f = sbs.getAttribute('data-f');
  const offNow = k && k.dataset.v === rel && !k.classList.contains('on');
  if (offNow || !sbs.classList.contains('links-on') || (f && !f.split(' ').includes(rel))) { note.classList.remove('show'); clear(); }
}
keyFilter(document.getElementById('tgLinks'), kf, 'data-f', 'links-on', dropHiddenLink);
function clear() {
  document.querySelectorAll('.lit').forEach(x => { x.classList.remove('lit'); x.removeAttribute('data-lit'); });
  document.querySelectorAll('.silent.show').forEach(x => x.classList.remove('show'));
}
document.getElementById('noteX').onclick = () => { note.classList.remove('show'); clear(); };
document.querySelectorAll('.lk').forEach(s => s.addEventListener('click', e => {
  e.stopPropagation(); clear();
  const id = s.dataset.link, L = LINKS[id];
  const all = [...document.querySelectorAll('[data-links~="' + id + '"]')];
  all.forEach(x => { x.classList.add('lit'); x.dataset.lit = L.rel; });
  const here = s.closest('.col'), other = all.find(x => x.closest('.col') !== here);
  if (other) show(other, 120);
  else { const q = document.getElementById('sil-' + id); if (q) { q.classList.add('show'); show(q, 120); } }
  const r = document.getElementById('noteRel');
  r.textContent = 'Link ' + L.n + ' · ' + NAMES[L.rel] + (L.kind ? ' (' + L.kind + ')' : ''); r.dataset.rel = L.rel;
  document.getElementById('noteTxt').textContent = L.note;
  document.getElementById('noteTheme').textContent = L.themes.length ? 'Themes: ' + L.themes.map(t => THEMES[t]).join(', ') : '';
  note.classList.add('show');
}));
// words explained and footnotes
document.querySelectorAll('.ed').forEach(d => d.addEventListener('click', e => {
  e.stopPropagation(); clear();
  const r = document.getElementById('noteRel'); r.textContent = d.dataset.label; r.dataset.rel = '';
  const nt = document.getElementById('noteTxt'), c = d.dataset.note.indexOf(':');
  if (d.dataset.label === 'Word explained' && c > 0) { nt.textContent = ''; const b = document.createElement('b'); b.textContent = d.dataset.note.slice(0, c);
    nt.append(b, d.dataset.note.slice(c)); } else nt.textContent = d.dataset.note;
  document.getElementById('noteTheme').textContent = ''; note.classList.add('show');
}));
// 3. Themes: a tag after every passage, and a menu that shows only one theme
document.querySelectorAll('#sbs [data-themes]').forEach(p => {
  const tags = p.dataset.themes.split(' ').map(t => '<span class="ttag" data-th="' + t + '">' + THEMES[t] + '</span>').join('');
  p.insertAdjacentHTML(p.tagName === 'P' ? 'beforeend' : 'afterend', tags);
});
const sel = document.getElementById('thSel');
function setTh(id) {
  document.querySelectorAll('#sbs [data-themes]').forEach(p => p.classList.toggle('th-hit', !!id && p.dataset.themes.split(' ').includes(id)));
  document.querySelectorAll('.ttag').forEach(t => t.classList.toggle('on', t.dataset.th === id));
  sel.value = id;
  if (id) { sbs.dataset.th = id; const c = x => document.querySelectorAll('#' + x + ' .th-hit').length;
    document.getElementById('thCount').textContent = THEMES[id] + ': pamphlet ' + c('colP') + ' · memoir ' + c('colT'); setTimeout(() => jumpTo('.th-hit'), 30); }
  else { delete sbs.dataset.th; document.getElementById('thCount').textContent = ''; }
}
sel.addEventListener('change', () => setTh(sel.value));
document.querySelectorAll('.ttag').forEach(t => t.addEventListener('click', e => { e.stopPropagation(); setTh(sbs.dataset.th === t.dataset.th ? '' : t.dataset.th); }));
document.getElementById('tgThemes').addEventListener('change', e => { sbs.classList.toggle('themes-on', e.target.checked); if (!e.target.checked) setTh(''); });
// the memoir's page numbers lead to that page in Page by page
document.querySelectorAll('#colT .pg').forEach(p => { p.title = 'See this page of the memoir'; p.setAttribute('role', 'link');
  p.addEventListener('click', () => { location.href = 'memoir.html#page=' + encodeURIComponent(p.textContent.trim()); }); });
// a word explained: the word before the mark (the gloss starts with it, "pedlar's license: ...") is marked too,
// shows the start of the note when you point at it, and opens the card when you click it
{ const G = document.createElement('div'); G.id = 'gtip'; G.className = 'gtip'; G.setAttribute('aria-hidden', 'true'); document.body.append(G); }
if (__FRAMES__) document.querySelectorAll('.ed[data-label="Word explained"]').forEach(m => {
  let term = (m.dataset.note.split(':')[0] || '').trim(), prev = m.previousSibling;
  // a gloss on a whole passage ("Was I so tall…: ...") marks the opening words of that passage
  if (term.endsWith('…') && prev && prev.nodeType === 1) {
    term = term.slice(0, -1).trim();
    while (prev && !prev.textContent.includes(term)) prev = prev.previousSibling;   // skip the theme tag
    if (!prev) return;
    const tw = document.createTreeWalker(prev, NodeFilter.SHOW_TEXT); let n;
    while ((n = tw.nextNode()) && !n.textContent.includes(term));
    if (!n) return;
    const i = n.textContent.indexOf(term);
    n.splitText(i + term.length); prev = n; n.textContent = n.textContent.slice(0, i) + term;
  }
  if (!term || !prev || prev.nodeType !== 3) return;
  const t = prev.textContent;
  let end = t.trimEnd().length;                                    // "Bart." ends with the word itself,
  if (!t.slice(0, end).endsWith(term)) end = t.trimEnd().replace(/[.,;:!?]+$/, '').length;   // "twopence." with a full stop after it
  const start = end - term.length;
  if (start < 0 || t.slice(start, end) !== term) return;
  const w = document.createElement('span'); w.className = 'gw'; w.textContent = t.slice(start, end);
  const tip = m.dataset.note.length > 90 ? m.dataset.note.slice(0, 88).trimEnd() + '…' : m.dataset.note;
  w.addEventListener('mouseenter', () => { const G = document.getElementById('gtip'), b = document.createElement('b'); b.textContent = term;
    G.replaceChildren(b, tip.slice(term.length)); G.style.display = 'block';           // on the page body, so no column cuts it off
    const r = w.getClientRects()[0]; G.style.left = Math.max(8, Math.min(innerWidth - G.offsetWidth - 8, r.left)) + 'px'; G.style.top = (r.bottom + 6) + 'px'; });
  w.addEventListener('mouseleave', () => { document.getElementById('gtip').style.display = 'none'; });
  prev.textContent = t.slice(0, start); prev.after(w, document.createTextNode(t.slice(end)));
  w.addEventListener('click', e => { e.stopPropagation(); m.click(); });
});
// abbreviations: the full form in a small card while the mouse is over the word (or it has keyboard focus)
(() => { const T = document.createElement('div'); T.className = 'abtip'; T.setAttribute('role', 'tooltip'); document.body.append(T);
  const show = a => { T.textContent = a.dataset.full; T.style.display = 'block';
    const r = a.getBoundingClientRect(), w = T.offsetWidth;
    T.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px';
    T.style.top = (r.top - T.offsetHeight - 6) + 'px'; };
  const hide = () => { T.style.display = 'none'; };
  const ab = e => e.target.closest && e.target.closest('abbr[data-full]');
  document.addEventListener('mouseover', e => { const a = ab(e); a ? show(a) : hide(); });
  document.addEventListener('focusin', e => { const a = ab(e); a ? show(a) : hide(); });
  document.addEventListener('focusout', hide); addEventListener('scroll', hide, true);
})();
// sidebyside.html#L3 (from the timeline): switch on Links and open link 3
if (/^#L\d+$/.test(location.hash)) {
  const tg = document.getElementById('tgLinks');
  if (!tg.checked) tg.click();
  const n = document.querySelector('#colP .lk[data-link="' + location.hash.slice(1) + '"]') || document.querySelector('.lk[data-link="' + location.hash.slice(1) + '"]');
  if (n) setTimeout(() => n.click(), 200);
}
'''


def sbs_page(trees, letters):
    """Side by side: the pamphlet and the memoir as reading text, with Voice, Links and Themes."""
    groups = load_links(trees)
    links_of = {}
    for g in groups:
        for i in g['ids']:
            links_of.setdefault(i, []).append(g)
    themes = theme_labels(trees['pamphlet'])
    theme_of = {}
    for tree in trees.values():
        for el in tree.iter('{*}seg', '{*}p', '{*}head'):
            if el.get(XML_ID):
                theme_of[el.get(XML_ID)] = [a for a in (el.get('ana') or '').replace('#', '').split() if a in themes]
    data = {f'L{g["n"]}': {'n': g['n'], 'rel': g['rel'], 'kind': g['kind'], 'note': g['note'],
                           'themes': sorted({t for i in g['ids'] for t in theme_of.get(i, [])})} for g in groups}
    silences = ''.join(f'<p class="silent" id="sil-L{g["n"]}">Treves is silent here: the memoir has no passage on this.</p>'
                       for g in groups if g['rel'] == 'silence')
    options = ''.join(f'<option value="{k}">{v}</option>' for k, v in themes.items())
    script = SBS_SCRIPT.replace('__FRAMES__', 'true' if GLOSS_FRAMES else 'false').replace('__LINKS__', json.dumps(data)).replace('__THEMES__', json.dumps(themes))
    body = f'''<section class="view on" id="sbs">
  <h2>Side by side</h2>
  <p class="question">Read the two accounts side by side, then switch on <b>Voice</b>, <b>Links</b> or <b>Themes</b>.</p>
  <div class="layers">
    <div class="layer">
      <div class="lt"><label class="lbl"><input type="checkbox" id="tgVoice"> Voice</label>
      <p class="hint hv">Follow whose voice carries each passage: <span class="hm hm-m">Merrick speaking for himself</span>, <span class="hm hm-mr">Merrick as reported by Treves</span>, or <span class="hm hm-o">someone else</span>. Compare how much of each account is Merrick's own.<span class="howto"><span class="mani" aria-hidden="true">☛</span>Click one or more voices in the key to see only those passages. Click again to go back. Untick to hide Voice.</span></p></div>
      <span class="key voice"><button class="kv k-m" data-v="m" data-sel=".v-m" title="Merrick's first person">Merrick</button><button class="kv k-mr" data-v="mr" data-sel=".v-mr" title="Merrick as reported by Treves">Reported</button><button class="kv k-o" data-v="o" data-sel=".v-o" title="Other voices">Other</button></span>
    </div>
    <div class="layer">
      <div class="lt"><label class="lbl"><input type="checkbox" id="tgLinks"> Links</label>
      <p class="hint hl">Each number marks a moment both accounts tell, or one leaves untold. Click one to read the two passages together and see how they relate: they agree <span class="rl r-convergence">(Convergence)</span>, differ <span class="rl r-divergence">(Divergence)</span> or clash <span class="rl r-contradiction">(Contradiction)</span>, or one stays silent <span class="rl r-silence">(Silence)</span>.<span class="howto"><span class="mani" aria-hidden="true">☛</span>Click one or more types in the key to see only those links. Click again to go back. Untick to hide Links.</span></p></div>
      <span class="key links">{''.join(f'<button class="kf k-{r}" data-v="{r}" data-sel="[data-rels~={r}]">{label}</button>' for r, label in RELATIONS.items())}</span>
    </div>
    <div class="layer">
      <div class="lt"><label class="lbl"><input type="checkbox" id="tgThemes"> Themes</label>
      <p class="hint ht">See what each account says about a shared theme, and what one of them leaves out.<span class="howto"><span class="mani" aria-hidden="true">☛</span>Choose a theme tag to see only its passages. Untick to hide Themes.</span></p></div>
      <span class="key themes"><select id="thSel" aria-label="Theme"><option value="">All themes</option>{options}</select><span id="thCount" class="thc"></span></span>
    </div>
  </div>
  <div class="cols">
    <div class="col" id="colP">
      <h3>The pamphlet, 1884<small>told by Merrick, about himself</small></h3>
      {reading_text(trees['pamphlet'], links_of, 'pamphlet')}
    </div>
    <div class="col" id="colT">
      <h3>The memoir, 1923<small>told by Frederick Treves, about Merrick</small></h3>
      {silences}
      {reading_text(trees['memoir'], links_of, 'memoir')}
      <p class="endnote">The rest of this chapter lies outside the scope of this edition.</p>
    </div>
  </div>
  <div class="note" id="note" role="dialog"><span class="x" id="noteX">close</span><div class="rel" id="noteRel"></div><div id="noteTxt"></div><div class="share" id="noteTheme"></div></div>
</section>
<script>{script}</script>'''
    return page('Side by side', body, letters, current='sbs')


# --- 4c. Page by page: the book (StPageFlip) and the lines of each page --------------------------
PAGE_LABELS = {'cover': ('Cover', 'Cover'), 'advert': ('Advertisement', 'Advert'),
               'back': ('Back cover', 'Back cover'), 'title': ('Title page', 'Title page')}
SOURCES = {
    'pamphlet': 'The pamphlet: <i>The Life and Adventures of Joseph Carey Merrick</i> (Leicester, 1884), 8 pages. '
                'British Library copy, photographed from the facsimile held by Queen Mary University of London (200 dpi). '
                'Point at a line to find it on the page.',
    'memoir': 'The memoir: Frederick Treves, <i>The Elephant Man and Other Reminiscences</i> (London: Cassell, 1923), '
              'chapter 1, pages 1 to 9 and 15 to 17. Internet Archive scan. Shaded lines lie outside the scope of this edition. '
              'Point at a line to find it on the page.',
}
DAGGERS = ['\u2020', '\u2021', '\u2020\u2020', '\u2021\u2021']   # †, ‡, then doubled: the marks start again on every page
PAGEFLIP = 'https://cdn.jsdelivr.net/npm/page-flip@2.0.7/dist/js/page-flip.browser.js'   # StPageFlip, MIT licence


def page_label(n, letter):
    """'cover' -> 'Cover'; the pamphlet's unnumbered pages -> 'Page [1]'; the memoir's -> 'p. 1'."""
    if n in PAGE_LABELS:
        return PAGE_LABELS[n]
    return (f'Page [{n}]', f'[{n}]') if letter == 'pamphlet' else (f'p. {n}', f'p. {n}')


def page_lines(tree, letter):
    """The body, page by page and line by line, as printed: [{'n', 'surface', 'lines': [...], 'notes': [...]}]."""
    pages = []
    state = {'line': None, 'open': []}      # the line being written, and the inline elements still open

    def new_line(lb, cls):
        if state.pop('indent', False):          # the first line of a <p rend="indent">
            cls = (cls + ' indent').strip()
        line = {'n': lb.get('n'), 'facs': (lb.get('facs') or '').lstrip('#'), 'cls': cls, 'html': ''}
        pages[-1]['lines'].append(line)
        state['line'] = line
        line['html'] += ''.join(o for o, c in state['open'])        # reopen what the last line left open

    def write(s):
        if state['line'] is not None and s:
            state['line']['html'] += s

    def walk(el, cls):
        tag = name(el)
        tail = html.escape(el.tail or '')
        if tag == 'pb':
            pages.append({'n': el.get('n'), 'surface': (el.get('facs') or '').lstrip('#'), 'lines': [], 'notes': []})
            state['line'] = None
            write(tail)
            return
        if tag == 'lb':
            if state['line'] is not None:
                state['line']['html'] += ''.join(c for o, c in reversed(state['open']))
            new_line(el, cls)
            write(tail)
            return
        if tag == 'note' and el.get('type') == 'gloss':
            page = pages[-1]
            mark = DAGGERS[len(page['notes']) % len(DAGGERS)]
            text = ' '.join(''.join(el.itertext()).split())
            page['notes'].append({'mark': mark, 'text': html.escape(text), 'line': state['line']['facs'] if state['line'] else ''})
            write(f'<a class="ed" href="#note-{len(page["notes"])}" data-note="{len(page["notes"]) - 1}">{mark}</a>')
            write(tail)
            return
        if tag == 'gap':
            pages[-1]['lines'].append({'n': '', 'facs': '', 'cls': 'gapline', 'html': '[…]'})
            state['line'] = None
            write(tail)
            return
        if tag == 'choice':
            abbr, expan = el.find('tei:abbr', NS), el.find('tei:expan', NS)
            title = html.escape(''.join(expan.itertext())) if expan is not None else ''
            write(f'<abbr data-full="{title}" tabindex="0">{html.escape("".join(abbr.itertext())) if abbr is not None else ""}</abbr>')   # the full form shows in a small card on hover or focus
            write(tail)
            return
        wrap = {'hi': ('<span class="cap">', '</span>') if el.get('rend') == 'initial' else ('<span class="sc">', '</span>') if el.get('rend') == 'smallcaps' else ('<em>', '</em>'),
                'add': ('<ins title="Added later by hand">', '</ins>'),
                'unclear': ('<span class="unclear" title="Unclear in the print">', '</span>')}.get(tag)
        if tag == 'p' and 'indent' in (el.get('rend') or '').split():
            state['indent'] = True
        inner_cls = cls
        if tag == 'fw':
            inner_cls = 'fw'
        elif tag == 'head':
            inner_cls = 'head'
        elif tag == 'note':
            inner_cls = 'foot'
        if wrap:
            write(wrap[0])
            state['open'].append(wrap)
        write(html.escape(el.text or ''))
        for child in el:
            if isinstance(child.tag, str):
                walk(child, inner_cls)
        if wrap:
            state['open'].pop()
            write(wrap[1])
        write(tail)

    for child in tree.find('.//tei:body', NS):
        walk(child, '')
    for page in pages:
        for line in page['lines']:
            line['html'] = ' '.join(line['html'].split())
    return pages


def book_page(tree, letter, letters):
    """Page by page: the facsimile as a book that turns, the lines of the open page beside it."""
    surfaces = {s.get(XML_ID): s for s in tree.iterfind('.//tei:surface', NS)}
    used = {(lb.get('facs') or '').lstrip('#') for lb in tree.iter('{*}lb')}
    pages = []
    for p in page_lines(tree, letter):
        surface = surfaces[p['surface']]
        w, h = surface.get('lrx'), surface.get('lry')
        zones = [{'id': z.get(XML_ID), 'points': z.get('points'), 'in': z.get(XML_ID) in used}
                 for z in surface.iterfind('tei:zone', NS)]
        label, short = page_label(p['n'], letter)
        pages.append({'img': 'img/' + surface.find('tei:graphic', NS).get('url'), 'w': int(w), 'h': int(h),
                      'label': label, 'short': short, 'zones': zones, 'lines': p['lines'], 'notes': p['notes']})
    first = pages[0]
    data = {'pages': pages, 'w': first['w'], 'h': first['h']}
    on = ' class="on"'
    tabs = ''.join(f'<a href="{l}.html"{on if l == letter else ""}>{NAMES.get(l, l)}</a>' for l in letters)
    body = f'''<section class="view on" id="docs">
  <h2>Page by page</h2>
  <p class="question">Each account can also be read on its own, page by page: the pamphlet in Merrick's voice, or the memoir in Treves's.</p>
  <div class="doctabs">{tabs}</div>
  <p class="srcline">{SOURCES.get(letter, '')} <a class="teilink" href="../tei/{letter}.xml" download><svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 4v11M7 10.5l5 5 5-5M5 19.5h14"/></svg>TEI (XML)</a></p>
  <div class="docs">
    <div>
      <div class="bookwrap"><div id="book"></div><button class="mag" id="mag" aria-pressed="false" aria-label="Magnify the scan"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="5.8"/><path d="M15 15l4.5 4.5"/></svg></button><span class="magtip" id="magtip" aria-hidden="true">Magnify the scan</span></div>
      <div class="leaf"><button id="prev" aria-label="Previous page">‹</button><span id="plabel"></span><button id="next" aria-label="Next page">›</button></div>
    </div>
    <div class="tcol" id="tcol"><div class="lines" id="lines"></div><ol class="pnotes" id="pnotes"></ol></div>
  </div>
  <div class="thumbs" id="thumbs"></div>
  <details class="allnotes"><summary>All notes <span id="allcount"></span></summary><ol id="allnotes"></ol></details>
  <div class="note" id="note" role="dialog"><span class="x" id="noteX">close</span><div class="rel" id="noteRel"></div><div id="noteTxt"></div><div class="share" id="noteTheme"></div></div>
</section>
<script src="{PAGEFLIP}"></script>
<script>{BOOK_SCRIPT.replace('__DOC__', json.dumps(data, ensure_ascii=False))}</script>'''
    return page(f'{NAMES.get(letter, letter)}, page by page', body, letters, current=letter)


BOOK_SCRIPT = r'''
const DOC = __DOC__;
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
let cur = 0, pf = null;
const at = new URLSearchParams(location.hash.slice(1)).get('page');
if (at !== null) { const j = DOC.pages.findIndex(p => p.short === at || p.label === at); if (j >= 0) cur = j; }

// one page of the book: the scan, and over it the outline of every line (TEI <zone>), as in the week 9 edition
function pageEl(P, i) {
  const d = document.createElement('div'); d.className = 'page';
  const zones = P.zones.map(z => `<polygon class="${z.in ? 'zone' : 'oos'}" data-l="${z.id}" points="${z.points}"/>`).join('');
  d.innerHTML = `<div class="scan"><div class="fit" style="aspect-ratio:${P.w}/${P.h};--r:${(P.w / P.h).toFixed(4)}"><img src="${P.img}" alt="${P.label}"><svg viewBox="0 0 ${P.w} ${P.h}">${zones}</svg></div></div>`;
  return d;
}
const host = document.getElementById('book');
const els = DOC.pages.map(pageEl);
if (window.St) {
  pf = new St.PageFlip(host, {width: 500, height: Math.round(500 * DOC.h / DOC.w), size: 'stretch', minWidth: 260, maxWidth: 500,
    minHeight: Math.round(260 * DOC.h / DOC.w), maxHeight: Math.round(500 * DOC.h / DOC.w), usePortrait: true, showCover: false,
    maxShadowOpacity: .35, flippingTime: RM ? 1 : 900, useMouseEvents: true, clickEventForward: true, mobileScrollSupport: false,
    drawShadow: true, startPage: cur});
  pf.loadFromHTML(els);
  pf.on('flip', e => { cur = e.data; render(); });
} else {                     // no page turning (offline): one page at a time
  els.forEach((e, i) => { e.hidden = i !== cur; host.append(e); });
}
host.querySelectorAll('polygon.zone').forEach(z => {
  z.addEventListener('mouseenter', () => lite(z.dataset.l, true));
  z.addEventListener('mouseleave', () => lite(z.dataset.l, false));
  z.addEventListener('click', () => { const l = document.querySelector('#lines [data-l="' + z.dataset.l + '"]'); if (l) l.scrollIntoView({block: 'nearest'}); });
});

function lite(id, on) { document.querySelectorAll('#docs [data-l="' + id + '"]').forEach(x => x.classList.toggle('lit', on)); }

// the lines of the open page, with their line numbers (TEI <lb n>), and its notes below them
function render() {
  const P = DOC.pages[cur];
  document.getElementById('plabel').textContent = P.label + '  ·  ' + (cur + 1) + ' of ' + DOC.pages.length;
  const ln = document.getElementById('lines');
  ln.innerHTML = P.lines.map(l => `<div class="${l.cls}"${l.facs ? ` data-l="${l.facs}"` : ''}><span class="ln">${l.n}</span>${l.html}</div>`).join('')
    || '<p class="empty">No lines transcribed on this page.</p>';
  ln.querySelectorAll('[data-l]').forEach(x => {
    x.addEventListener('mouseenter', () => lite(x.dataset.l, true));
    x.addEventListener('mouseleave', () => lite(x.dataset.l, false));
    x.tabIndex = 0;                                   // a click or Enter on a line takes the eye to its outline
    x.addEventListener('click', e => { if (!e.target.closest('.ed, .slp')) toZone(x); });
    x.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target === x) { e.preventDefault(); toZone(x); } });
  });
  const notes = document.getElementById('pnotes');
  notes.innerHTML = P.notes.map((n, i) => `<li id="note-${i + 1}" data-n="${i}"><a class="mk" href="#" data-n="${i}">${n.mark}</a> ${n.text.replace(/^([^:]+):/, '<b>$1</b>:')}</li>`).join('');
  ln.querySelectorAll('.ed').forEach(a => a.addEventListener('click', e => { e.preventDefault(); goNote(+a.dataset.note); }));
  notes.querySelectorAll('li').forEach(li => li.addEventListener('click', e => { e.preventDefault(); goLine(+li.dataset.n); }));
  document.querySelectorAll('#thumbs figure').forEach((f, i) => f.classList.toggle('on', i === cur));
  document.getElementById('prev').disabled = cur === 0;
  document.getElementById('next').disabled = cur === DOC.pages.length - 1;
  alignStart();
  history.replaceState(null, '', '#page=' + encodeURIComponent(P.short));
}
// a mark in a line -> its note; a note -> the line it belongs to (in the text and on the page)
function flash(el) { if (!el) return; el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
function goNote(i) { const li = document.getElementById('note-' + (i + 1)); if (!li) return;
  li.scrollIntoView({block: 'nearest', behavior: RM ? 'auto' : 'smooth'}); flash(li); }
function goLine(i) { const n = DOC.pages[cur].notes[i]; if (!n) return;
  const line = document.querySelector('#lines [data-l="' + n.line + '"]');
  if (line) { line.scrollIntoView({block: 'center', behavior: RM ? 'auto' : 'smooth'}); flash(line); }
  document.querySelectorAll('#book polygon[data-l="' + n.line + '"]').forEach(flash); }

// a line -> its outline on the page: outlined, and scrolled into view (level with the line) if it is out of sight
// All notes (folded by default): every editor's note of this text; a click turns to its page and shows its line
(() => { const ol = document.getElementById('allnotes'); if (!ol) return;
  DOC.pages.forEach((P, pi) => P.notes.forEach((n, i) => {
    const li = document.createElement('li'); li.tabIndex = 0;
    li.innerHTML = `<span class="pg">${P.label}</span> ${n.text.replace(/^([^:]+):/, '<b>$1</b>:')}`;   // the word in bold, the definition as it is
    const go = () => { const same = pi === cur; turn(pi); document.getElementById('docs').scrollIntoView({behavior: RM ? 'auto' : 'smooth'});
      setTimeout(() => goLine(i), RM || same ? 60 : 1000); };
    li.addEventListener('click', go);
    li.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); go(); } });
    ol.append(li); }));
  document.getElementById('allcount').textContent = '(' + ol.children.length + ')';
  if (!ol.children.length) ol.closest('details').hidden = true;
})();

// Magnify (off by default): a round lens follows the mouse over the page and shows that spot 2.6 times larger
(() => { const b = document.getElementById('mag'); if (!b) return;
  const L = document.createElement('div'); L.className = 'loupe'; document.body.append(L); const Z = 2.6, R = 95;
  b.addEventListener('click', () => { const on = b.getAttribute('aria-pressed') !== 'true';
    b.setAttribute('aria-pressed', on); document.body.classList.toggle('magnify', on); if (!on) L.style.display = 'none';
    document.getElementById('magtip').textContent = on ? 'Stop magnifying' : 'Magnify the scan'; });
  // a click anywhere off the page (and off the button) turns Magnify off
  document.addEventListener('click', e => { if (b.getAttribute('aria-pressed') === 'true' && !(e.target.closest && (e.target.closest('#book') || e.target.closest('#mag')))) b.click(); });
  // pointing at the lens button never curls the page corner under it
  ['mousemove', 'mousedown', 'touchstart'].forEach(t => window.addEventListener(t, e => { if (e.target.closest && e.target.closest('#mag')) e.stopPropagation(); }, true));
  // while Magnify is on, the page does not curl or turn under the mouse: its events stop here, before the page-flip script sees them
  const onBook = e => document.body.classList.contains('magnify') && e.target.closest && e.target.closest('#book');
  ['mousedown', 'touchstart'].forEach(t => window.addEventListener(t, e => { if (onBook(e)) e.stopPropagation(); }, true));
  window.addEventListener('mousemove', e => { if (!document.body.classList.contains('magnify')) return;
    if (onBook(e)) e.stopPropagation();
    const img = e.target.closest && e.target.closest('#book .fit') && e.target.closest('.fit').querySelector('img');
    if (!img) { L.style.display = 'none'; return; }
    const r = img.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    Object.assign(L.style, {display: 'block', left: (e.clientX - R) + 'px', top: (e.clientY - R) + 'px',
      backgroundImage: `url("${img.src}")`, backgroundSize: `${r.width * Z}px ${r.height * Z}px`,
      backgroundPosition: `${R - x * Z}px ${R - y * Z}px`}); }, true);
})();

// abbreviations: the full form in a small card while the mouse is over the word (or it has keyboard focus)
(() => { const T = document.createElement('div'); T.className = 'abtip'; T.setAttribute('role', 'tooltip'); document.body.append(T);
  const show = a => { T.textContent = a.dataset.full; T.style.display = 'block';
    const r = a.getBoundingClientRect(), w = T.offsetWidth;
    T.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px';
    T.style.top = (r.top - T.offsetHeight - 6) + 'px'; };
  const hide = () => { T.style.display = 'none'; };
  const ab = e => e.target.closest && e.target.closest('abbr[data-full]');
  document.addEventListener('mouseover', e => { const a = ab(e); a ? show(a) : hide(); });
  document.addEventListener('focusin', e => { const a = ab(e); a ? show(a) : hide(); });
  document.addEventListener('focusout', hide); addEventListener('scroll', hide, true);
})();

function toZone(line) {
  const z = [...document.querySelectorAll('#book polygon[data-l="' + line.dataset.l + '"]')]
    .find(p => { const r = p.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
  if (!z) return;
  document.querySelectorAll('#book polygon.flash').forEach(p => p.classList.remove('flash'));
  z.classList.add('flash');
  const top = document.querySelector('header').getBoundingClientRect().bottom, vh = innerHeight, r = z.getBoundingClientRect();
  if (r.top >= top && r.bottom <= vh) return;
  const how = RM ? 'auto' : 'smooth', zc = (r.top + r.bottom) / 2;
  let dy = zc - (top + vh) / 2;
  dy = Math.max(-scrollY, Math.min(dy, document.documentElement.scrollHeight - vh - scrollY));
  scrollBy({top: dy, behavior: how});
  if (innerWidth > 620) { const lr = line.getBoundingClientRect(); tcol.scrollBy({top: (lr.top + lr.bottom) / 2 - zc, behavior: how}); }
}

function turn(j) {
  if (j < 0 || j >= DOC.pages.length || j === cur) return;
  if (!pf) { els[cur].hidden = true; els[j].hidden = false; cur = j; render(); return; }
  if (RM) { pf.turnToPage(j); cur = j; render(); }
  else if (Math.abs(j - cur) === 1) {
    if (j > cur) pf.flipNext();
    else if (pf.getOrientation() === 'portrait') { const r = pf.getBoundsRect(); pf.flipController.flip({x: r.left + r.pageWidth + 10, y: 1}); }
    else pf.flipPrev();
  } else pf.flip(j);
}
document.getElementById('prev').onclick = () => turn(cur - 1);
document.getElementById('next').onclick = () => turn(cur + 1);
document.getElementById('thumbs').innerHTML = DOC.pages.map((p, i) => `<figure data-p="${i}"><img src="${p.img}" alt=""><figcaption>${p.short}</figcaption></figure>`).join('');
document.querySelectorAll('#thumbs figure').forEach(f => f.onclick = () => turn(+f.dataset.p));
document.addEventListener('keydown', e => { if (e.target.closest('input, select, textarea')) return;
  if (e.key === 'ArrowRight') turn(cur + 1); if (e.key === 'ArrowLeft') turn(cur - 1); });
// the transcription starts level with the first written line on the scan (laptops only): its zone says how far down it is
function alignStart() {
  const ln = document.getElementById('lines'); ln.style.paddingTop = '';
  if (innerWidth <= 620) return;
  const P = DOC.pages[cur], first = P.lines.find(l => l.facs), z = first && P.zones.find(z => z.id === first.facs);
  const fit = [...document.querySelectorAll('#book .fit')].find(f => f.getBoundingClientRect().width > 0);
  if (!z || !fit) return;
  const top = Math.min(...z.points.split(' ').map(pt => +pt.split(',')[1])) / P.h, r = fit.getBoundingClientRect();
  ln.style.paddingTop = Math.max(0, r.top + top * r.height - ln.getBoundingClientRect().top - 4) + 'px';
}
// the transcription is as tall as the page beside it, and scrolls inside
const tcol = document.getElementById('tcol');
const fitHeight = () => { const h = host.getBoundingClientRect().height; if (h > 100 && innerWidth > 620) tcol.style.height = h + 'px'; else tcol.style.height = ''; alignStart(); };
new ResizeObserver(fitHeight).observe(host);
addEventListener('resize', fitHeight);
render();
'''


# --- 4d. Timeline: his life, and who tells it -------------------------------------------------
# The events and their years are the editor's (as in the interface). Each event points to a link in
# links.xml; the quotes are looked up in the TEI, so they are printed as transcribed.
# who: 'both', 'merrick' (Merrick only) or 'treves' (Treves only). Years in [brackets] are supplied by the editor.
EVENTS = [
    {'y': 1860, 'label': 'Birth', 'yr': '1860', 'title': 'Birth in Leicester', 'date': '5 August 1860', 'who': 'both', 'link': 3,
     'm': 'I first saw the light on the 5th of August, 1860 … Lee Street, Wharf Street, Leicester.',
     't': 'He was born, he believed, in or about Leicester.'},
    {'y': 1865, 'label': 'Onset', 'yr': '[1865]', 'title': 'The condition appears', 'date': 'at the age of 5 (c. 1865)', 'who': 'both', 'link': 6,
     'm': 'began to develop itself when at the age of 5 years.', 't': 'As an infant he must have been repellent'},
    {'y': 1871.85, 'label': "Mother's death", 'yr': '[1871–73]', 'anchor': 'end', 'dx': 4, 'title': "His mother's death",
     'date': 'at about 11 or 12 (c. 1871–73)', 'who': 'both', 'link': 8,
     'm': 'the death of my mother, peace to her, she was a good mother to me', 't': 'basely deserted him when he was very small'},
    {'y': 1872.15, 'label': 'School ends', 'yr': '[1871–73]', 'title': 'School', 'date': 'until about 11 or 12 (c. 1871–73)', 'who': 'merrick', 'link': 7,
     'm': 'I went to school like other children until I was about 11 or 12 years of age'},
    {'y': 1873.8, 'label': 'Cigar factory', 'yr': '[1873–74]', 'title': "Work at Freeman's cigar factory",
     'date': 'from about 13, for two years (c. 1873–75)', 'who': 'merrick', 'link': 13,
     'm': 'worked there about two years, but my right hand got too heavy'},
    {'y': 1875.8, 'label': 'Hawking', 'yr': '[1875–76]', 'title': "Pedlar's licence", 'date': 'after the factory (c. 1875–76 onwards)', 'who': 'merrick', 'link': 14,
     'm': 'my father got me a pedlar’s license to hawk the town'},
    {'y': 1881.4, 'label': 'Infirmary', 'yr': '[1881–84]', 'title': 'The infirmary, or the workhouse',
     'date': 'two or three years before the exhibition (c. 1881–84)', 'who': 'both', 'link': 16,
     'm': 'I then went into the infirmary at Leicester',
     't': 'his earliest clear memories were of the work-house'},
    {'y': 1883.1, 'label': 'Operation', 'yr': '[1883–84]', 'title': 'Operation on his face', 'date': 'at the end of his stay at the infirmary', 'who': 'merrick', 'link': 17,
     'm': 'having three or four ounces of flesh cut away'},
    {'y': 1884.3, 'label': 'Exhibited', 'yr': '[1884]', 'title': 'He chooses to be exhibited', 'date': '1884', 'who': 'both', 'link': 18,
     'm': 'so thought I, I’ll get my living by being ex', 't': 'as if he were a strange beast in a cage'},
    {'y': 1884.85, 'label': 'Treves', 'yr': '1884', 'title': 'Treves sees him on the Mile End Road', 'date': 'November 1884', 'who': 'treves', 'link': 1,
     't': 'The year, I might say, was 1884.'},
]


def plain(fragment):
    """The words of an HTML fragment, without tags or note marks, on one line."""
    fragment = re.sub(r'<span class="ed"[^>]*>.*?</span>|<sup[^>]*>.*?</sup>|<span class="pg">.*?</span>', '', fragment)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def find_quote(text, quote):
    """The quote as it stands in the transcription (case, spelling and quotation marks as in the TEI).
    The parts of a quote shortened with ' … ' are looked up one after the other."""
    fold = lambda s: s.lower().replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    t, found, start = fold(text), [], 0
    for part in [p.strip() for p in quote.split('…') if p.strip()]:
        i = t.find(fold(part), start)
        if i < 0:
            return None
        found.append(text[i:i + len(part)])
        start = i + len(part)
    return ' … '.join(found)


def timeline_page(trees, letters):
    links_of = {}
    texts = {w: plain(reading_text(trees[w], links_of, w)) for w in ('pamphlet', 'memoir')}
    groups = {g['n']: g for g in load_links(trees)}
    events = []
    for e in EVENTS:
        ev = dict(e)
        for key, w in (('m', 'pamphlet'), ('t', 'memoir')):
            if key in e:
                q = find_quote(texts[w], e[key])
                if q is None:
                    print(f'Timeline: quote not found in the {w}: "{e[key]}"')
                ev[key] = q or e[key]
        g = groups.get(e['link'])
        ev['rel'] = g['rel'] if g else ''
        events.append(ev)
    script = TIMELINE_SCRIPT.replace('__EVENTS__', json.dumps(events, ensure_ascii=False))
    legend = ''.join(f'<span><svg width="14" height="14" viewBox="0 0 14 14" style="vertical-align:-2px;margin-right:.35em">'
                     f'<circle cx="7" cy="7" r="5.6" fill="{fill}" stroke="#1a1a1a" stroke-width="1.4"/></svg>{label}</span>'
                     for fill, label in (('#1a1a1a', 'Merrick only'), ('#f4f3ef', 'Treves only'), ('url(#hatch)', 'both')))
    body = f'''<section class="view on" id="timeline">
  <h2>His life, and who tells it</h2>
  <p class="question">Each event is marked by who tells it. Dates follow the pamphlet's own count, from the birth year it gives, <span class="qlink slp" tabindex="0" role="button" aria-expanded="false">1860<span class="slip" role="note"><span class="lab">Editor’s note</span>Merrick's birth was registered in 1862, but the texts and the timeline keep the pamphlet's 1860; only the title uses the registered year.<a class="more" href="about.html#dates">See Editorial principles ›</a></span></span>. The hospital years lie outside this edition.</p>
  <div class="legend">{legend}</div>
  <div class="tl">
    <svg viewBox="0 0 1100 230" id="tlsvg" aria-label="Timeline of Merrick's life 1860 to 1890">
      <defs><linearGradient id="outfade" x1="0" x2="1"><stop offset="0" stop-color="#e7e6e1" stop-opacity="0"/><stop offset=".3" stop-color="#e7e6e1" stop-opacity="1"/></linearGradient></defs>
      <path d="M925.0,38.4 L929.4,39.4 L934.0,37.4 L939.6,42.5 L946.8,41.6 L951.7,40.2 L956.8,38.0 L961.3,38.3 L969.0,42.0 L976.2,41.8 L981.0,38.9 L987.5,41.4 L994.9,42.3 L999.2,40.6 L1005.9,40.0 L1010.6,39.8 L1015.0,42.6 L1022.5,40.3 L1027.7,42.5 L1034.0,42.3 L1041.3,40.1 L1047.0,40.6 L1052.7,38.0 L1055.9,42.0 L1059.8,46.2 L1058.6,52.7 L1057.6,58.8 L1055.0,64.2 L1057.9,69.0 L1056.8,73.8 L1058.2,78.9 L1058.4,85.9 L1055.5,92.1 L1059.7,96.5 L1056.2,101.4 L1058.8,107.9 L1059.1,113.2 L1059.8,119.0 L1055.5,125.8 L1056.3,133.7 L1059.9,141.5 L1055.2,146.7 L1057.9,153.8 L1056.9,161.5 L1058.5,168.8 L1057.8,173.6 L1058.1,178.1 L1058.3,186.0 L1056.0,187.3 L1051.3,191.7 L1045.9,188.7 L1041.5,192.9 L1035.8,188.2 L1031.5,187.3 L1026.9,191.1 L1022.3,187.2 L1016.3,188.5 L1008.3,187.7 L1002.2,191.6 L996.6,192.9 L990.7,188.5 L985.0,187.2 L979.3,188.5 L971.8,192.0 L965.8,187.2 L960.8,188.5 L955.9,188.4 L948.4,187.9 L944.2,192.6 L938.0,192.9 L932.4,192.4 L925.8,191.7 L925.0,190.0 Z" fill="url(#outfade)"/>
      <text x="996" y="64" text-anchor="middle" font-family="Georgia" font-size="13" fill="#7d7d7d" font-style="italic">outside this edition</text>
      <text x="996" y="82" text-anchor="middle" font-family="Georgia" font-size="11.5" fill="#7d7d7d">Brussels · London Hospital</text><text x="996" y="98" text-anchor="middle" font-family="Georgia" font-size="12" fill="#7d7d7d">death</text>
      <line x1="40" y1="120" x2="890" y2="120" stroke="#1a1a1a" stroke-width="1.5"/>
      <line x1="890" y1="120" x2="1060" y2="120" stroke="#a0a0a0" stroke-width="1.5" stroke-dasharray="5 5"/>
      <g id="ticks" font-family="Georgia" font-size="12" fill="#4a4a4a"></g>
      <g id="evs"></g>
    </svg>
  </div>
  <div class="evcard" id="evcard"><p class="question">Choose an event on the line.</p></div>
</section>
<script>{script}</script>'''
    return page('Timeline', body, letters, current='timeline')


TIMELINE_SCRIPT = r'''
const EVENTS = __EVENTS__;
const X = y => 40 + (y - 1860) * (1020 / 30);
const COL = {merrick: '#1a1a1a', treves: '#f4f3ef', both: 'url(#hatch)'};
document.getElementById('ticks').innerHTML = [1890].map(y => `<line x1="${X(y)}" y1="116" x2="${X(y)}" y2="124" stroke="#4a4a4a"/><text x="${X(y)}" y="142" text-anchor="middle">${y}</text>`).join('');
const evs = document.getElementById('evs');
EVENTS.forEach((e, i) => {
  const x = X(e.y), up = i % 2 === 0, ly = up ? 64 : 166;
  evs.insertAdjacentHTML('beforeend', `<g class="ev" data-i="${i}" tabindex="0" role="button" aria-label="${e.title}"><line x1="${x}" y1="120" x2="${x}" y2="${up ? 92 : 150}" stroke="#b9b9b9"/><circle cx="${x}" cy="120" r="7" fill="${COL[e.who]}" stroke="#1a1a1a" stroke-width="1.6"/><text x="${x + (e.dx || 0)}" y="${ly}" text-anchor="${e.anchor || 'middle'}" font-family="Georgia" font-size="12" fill="#1a1a1a">${e.label}<tspan x="${x + (e.dx || 0)}" dy="14" font-size="11" fill="#5a5a5a">${e.yr || ''}</tspan></text></g>`);
});
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
function show(i) {
  const e = EVENTS[i];
  const who = {merrick: 'told by Merrick only', treves: 'told by Treves only', both: 'told by both'}[e.who];
  const silent = e.who === 'merrick' ? '<p class="share">Treves is silent here.</p>' : '';
  document.getElementById('evcard').innerHTML = `<h3>${e.title}</h3><div class="who">${e.date} · ${who}</div>`
    + (e.m ? `<blockquote>Merrick: “${esc(e.m)}”</blockquote>` : '') + (e.t ? `<blockquote>Treves: “${esc(e.t)}”</blockquote>` : '') + silent
    + `<p><a class="btn" href="sidebyside.html#L${e.link}">Read the ${e.rel === 'silence' ? 'passage' : 'passages'}</a></p>`;
  document.querySelectorAll('.ev').forEach(g => g.classList.toggle('on', +g.dataset.i === i));
}
evs.addEventListener('click', ev => { const g = ev.target.closest('.ev'); if (g) show(+g.dataset.i); });
// a click anywhere else (not on an event, not in its card) brings back the whole line
document.addEventListener('click', ev => {
  if (ev.target.closest('.ev, #evcard')) return;
  document.querySelectorAll('.ev.on').forEach(g => g.classList.remove('on'));
  document.getElementById('evcard').innerHTML = '<p class="question">Choose an event on the line.</p>';
});
evs.addEventListener('keydown', ev => { const g = ev.target.closest('.ev'); if (g && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); show(+g.dataset.i); } });
'''


# --- 4e. About: the editor's text, as an open book --------------------------------------------------
ABOUT = '''<div class="aboutpage">
    <h2>About</h2>
    <div class="spread">
      <div class="abp abl">
    <h3>Scope</h3>
    <p>This edition sets two accounts of Joseph Carey Merrick's life side by side, from his birth to his meeting with his surgeon.</p>
    <p><b class="sc">The pamphlet.</b> <i>The Life and Adventures of Joseph Carey Merrick</i> (1884): the whole work, from its cover to its back pages.</p>
    <p><b class="sc">The memoir.</b> <i>The Elephant Man and Other Reminiscences</i> (1923): the first chapter, pages 1 to 17, with some passages omitted. The rest of the chapter and of the memoir is excluded.</p>
    <h3>Editorial Principles</h3>
    <p>Both texts are transcribed diplomatically: spelling, punctuation, spacing and errors as printed, with small capitals and italics marked. Nothing in the texts is corrected or checked against outside sources: the edition shows what each teller says, and within it dates follow the pamphlet.</p>
    <p id="dates">Merrick's birth was registered in 1862, but the texts and the timeline keep the pamphlet's 1860; only the title uses the registered year.</p>
    <p id="voice">The pamphlet's first-person narrator, its voice, is attributed to Merrick; whether he wrote or dictated the text cannot be confirmed, and this edition reads it as his.</p>
    <p>Later handwritten marks are recorded as additions; the library stamp and the pointing hand in the advertisement are described, not transcribed. Ornaments, rules, frames and display type faces are not encoded; the facsimiles show them.</p>
    <h3>Use of AI</h3>
    <p>Claude (Anthropic) wrote the interface code to the editor's design, and drafted the glosses and notes, which the editor checked. The transcription, encoding, links and argument are the editor's own. Details in <a class="qlink" href="https://github.com/BouzidYousra/whose-merrick/blob/main/ai-use.md">ai-use.md</a>.</p>
      </div>
      <div class="abp abr">
    <h3>Sources and Rights</h3>
    <p>Both texts are in the public domain. The pamphlet facsimiles are shown with permission of Queen Mary University of London Library Services; the memoir facsimiles are in the public domain.</p>
    <p><b class="sc">The pamphlet.</b> <i>The Life and Adventures of Joseph Carey Merrick</i> (Leicester, 1884). Facsimiles: Queen Mary University of London Library Services, WZ308.E1 MER, a facsimile of the British Library copy. Transcription: by hand, from the facsimiles.</p>
    <p><b class="sc">The memoir.</b> Frederick Treves, <i>The Elephant Man and Other Reminiscences</i> (London: Cassell and Company, 1923). Facsimiles: Internet Archive. Transcription: automatic text recognition in eScriptorium (McCATMuS model), corrected by hand against the facsimiles.</p>
    <p>What this edition adds, its encoding, links and notes, is shared under CC BY 4.0; the code under MIT. Third-party material keeps its own licence: the typefaces IM Fell English and Newsreader (SIL Open Font License) and the page-turning library StPageFlip (MIT).</p>
    <h3>Acknowledgements</h3>
    <p>With thanks to Queen Mary University of London Library Services for the scan of the pamphlet and permission to show it, and to the British Library, whose copy it reproduces.</p>
    <h3>Colophon</h3>
    <p>Edited by Yousra Bouzid, as the final project for Text as Data (Prof. Mike Kestemont and Dr. Sofie Moors), MA in Digital Text Analysis, University of Antwerp, 2026–2027.</p>
    <p class="citehead">How to cite</p>
    <p class="share">Bouzid, Yousra (ed.). <i>Whose Merrick? Two accounts of one life, 1862–1884</i>. Digital edition, 2026. <a class="qlink" href="https://doi.org/10.5281/zenodo.25770979">doi.org/10.5281/zenodo.25770979</a>.<br>Source: <a class="qlink" href="https://github.com/BouzidYousra/whose-merrick">github.com/BouzidYousra/whose-merrick</a>.</p>
      </div>
    </div>
  </div>'''


def about_page(letters):
    body = f'''<section class="view on" id="about">
  {ABOUT}
</section>
<script>
// about.html#voice, #dates (from the home page and the timeline): show the sentence for a moment
const t = document.getElementById(location.hash.slice(1));
if (t) {{
  t.classList.add('flash');
  // where it lands on the screen is set in style.css (scroll-margin-top)
}}
</script>'''
    return page('About', body, letters, current='about')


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
        html_page = book_page(tree, letter, letters)
        (SITE / f'{letter}.html').write_text(html_page, encoding='utf-8')
    if ALIGNMENT:
        (SITE / 'alignment.html').write_text(alignment_page(trees), encoding='utf-8')
    (SITE / 'sidebyside.html').write_text(sbs_page(trees, letters), encoding='utf-8')
    (SITE / 'timeline.html').write_text(timeline_page(trees, letters), encoding='utf-8')
    (SITE / 'about.html').write_text(about_page(letters), encoding='utf-8')
    (SITE / 'index.html').write_text(index_page(letters), encoding='utf-8')
    print(f'Home, side by side, page by page ({len(letters)} texts), timeline and about written to {SITE}')
