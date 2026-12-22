/** Shared by the user guide and the sign-in help: shows why a step matters, its instructions, questions and the zoomed picture. */
window.CargoGuideStep = (function () {
  'use strict';

  /** Writes text into an element. Words between ** and ** become bold. No HTML from the text is used. */
  function writeTextWithBold(element, text) {
    element.textContent = '';
    String(text || '').split('**').forEach((part, partIndex) => {
      if (!part) return;
      const isBold = partIndex % 2 === 1;
      const node = isBold ? document.createElement('strong') : document.createTextNode(part);
      if (isBold) node.textContent = part;
      element.appendChild(node);
    });
  }

  /** A made-up situation that shows why the step matters, always labelled as an example. */
  function showWhy(step, whyElement) {
    if (!whyElement) return;
    whyElement.textContent = '';
    whyElement.hidden = !step.why;
    if (!step.why) return;
    const heading = document.createElement('strong');
    heading.textContent = 'Why this matters (example)';
    const story = document.createElement('p');
    writeTextWithBold(story, step.why);
    whyElement.append(heading, story);
  }

  /** One question that opens to its answer. Returns the element so a caller can add to it. */
  function createQuestion(entry) {
    const question = document.createElement('details');
    question.className = 'guide-question';
    const summary = document.createElement('summary');
    summary.textContent = entry.question;
    const answer = document.createElement('p');
    writeTextWithBold(answer, entry.answer);
    question.append(summary, answer);
    return question;
  }

  /** Fills the intro line, the case, the numbered instructions and the note of one step. */
  function showStepText(step, introElement, instructionList, noteElement, whyElement) {
    writeTextWithBold(introElement, step.caption);
    showWhy(step, whyElement);
    instructionList.textContent = '';
    (step.instructions || []).forEach((instruction) => {
      const listItem = document.createElement('li');
      writeTextWithBold(listItem, instruction);
      instructionList.appendChild(listItem);
    });
    writeTextWithBold(noteElement, step.note);
    noteElement.hidden = !step.note;
  }

  /** On a tall phone screen a wide picture is shown taller than the screen is wide, and can be moved sideways. */
  function fitZoomedPicture(zoomView, zoomImage) {
    const isWidePicture = zoomImage.naturalWidth > zoomImage.naturalHeight;
    const isTallScreen = window.innerHeight > window.innerWidth;
    zoomView.classList.toggle('is-wide-picture', isWidePicture && isTallScreen);
  }

  return { showStepText, createQuestion, fitZoomedPicture };
})();
