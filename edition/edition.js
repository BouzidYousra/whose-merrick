// Whose Merrick? Everything the pages do, in plain JavaScript (the week 9 script of Text as Data).

// 1. Point at a line (in the text or on the image): light up both. (Week 7, part 3, steps 5 and 6.)
function highlight(line, on) {
  document.querySelectorAll(`[data-line="${line}"]`).forEach(el => el.classList.toggle('hl', on));
}

document.querySelectorAll('.witness [data-line]').forEach(el => {
  el.addEventListener('mouseenter', () => highlight(el.dataset.line, true));
  el.addEventListener('mouseleave', () => highlight(el.dataset.line, false));
});

// Click a line in the text: scroll the image to its outline.
document.querySelectorAll('.text [data-line]').forEach(el => {
  el.addEventListener('click', () => {
    const outline = document.querySelector(`polygon[data-line="${el.dataset.line}"]`);
    if (outline) outline.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });
});

// 2. Switch between lines (the document) and sentences (the text). (Week 7's button, with two classes.)
const button = document.querySelector('#switch');
if (button) {
  const witness = document.querySelector('.witness');
  button.addEventListener('click', () => {
    witness.classList.toggle('lines');
    witness.classList.toggle('sentences');
    if (witness.classList.contains('lines')) {
      button.textContent = 'Show the sentences (the text)';
    } else {
      button.textContent = 'Show the lines (the document)';
    }
  });
}

// 3. Synoptic view: show and hide the columns of the witnesses.
function showColumns() {
  document.querySelectorAll('.boxes input').forEach(box => {
    document.querySelectorAll(`[data-col="${box.value}"]`).forEach(cell => {
      cell.hidden = !box.checked;
    });
  });
}

document.querySelectorAll('.boxes input').forEach(box => box.addEventListener('change', showColumns));
showColumns();

// 4. Sentence by sentence: show only the sentence named in the address (alignment.html#s-3).
//    The links change the address; without JavaScript, all sentences are shown one below the other.
function showSentence() {
  const sentences = document.querySelectorAll('.sentence');
  const current = document.getElementById(location.hash.slice(1)) || sentences[0];
  sentences.forEach(sentence => { sentence.hidden = sentence !== current; });
  document.querySelectorAll('.jump a').forEach(link => {
    link.classList.toggle('current', link.hash === '#' + current.id);
  });
}

if (document.querySelector('.sentence')) {
  window.addEventListener('hashchange', showSentence);
  showSentence();
}