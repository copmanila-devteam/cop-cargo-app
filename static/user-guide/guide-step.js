/** Shared by the user guide and the sign-in help: shows the instructions of a step, and the zoomed picture. */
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

  /** Fills the intro line, the numbered instructions and the note of one step. */
  function showStepText(step, introElement, instructionList, noteElement) {
    writeTextWithBold(introElement, step.caption);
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

  return { showStepText, fitZoomedPicture };
})();
