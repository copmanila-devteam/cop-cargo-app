(function () {
  'use strict';

  const STEPS_FILE_URL = '/user-guide/steps.json';
  const GUIDE_CACHE_NAME = 'cargo-guide-v4';
  const GUIDE_PAGE_FILE_URLS = [
    '/user-guide/',
    '/static/user-guide/guide.css',
    '/static/user-guide/guide-step.js',
    '/static/user-guide/guide.js',
    STEPS_FILE_URL,
  ];

  const roleButtonsBox = document.getElementById('guide-roles');
  const stepListBox = document.getElementById('guide-steps');
  const saveOfflineButton = document.getElementById('save-guide-offline');
  const saveStatusText = document.getElementById('guide-save-status');
  const stepModal = document.getElementById('guide-modal');
  const modalTitle = document.getElementById('guide-modal-title');
  const modalImage = document.getElementById('guide-modal-image');
  const modalCaption = document.getElementById('guide-modal-caption');
  const modalInstructions = document.getElementById('guide-modal-instructions');
  const modalNote = document.getElementById('guide-modal-note');
  const modalWhy = document.getElementById('guide-modal-why');
  const greetingText = document.getElementById('guide-greeting');
  const tabsBox = document.getElementById('guide-tabs');
  const stepsTabButton = document.getElementById('guide-tab-steps');
  const faqTabButton = document.getElementById('guide-tab-faq');
  const faqBox = document.getElementById('guide-faq');
  const faqSearchInput = document.getElementById('guide-faq-search');
  const faqListBox = document.getElementById('guide-faq-list');
  const faqNoMatchText = document.getElementById('guide-faq-none');
  const previousStepButton = document.getElementById('guide-previous-step');
  const nextStepButton = document.getElementById('guide-next-step');
  const closeStepButton = document.getElementById('guide-close-step');
  const modalScrollBox = document.getElementById('guide-modal-scroll');
  const showMeLink = document.getElementById('guide-show-me');
  const backToAppLink = document.getElementById('guide-back');
  const zoomInButton = document.getElementById('guide-zoom-in');
  const zoomView = document.getElementById('guide-zoom');
  const zoomImage = document.getElementById('guide-zoom-image');
  const zoomCloseButton = document.getElementById('guide-zoom-close');

  // Zoom in: shows the step picture as large as the screen allows, for people who need bigger pictures.
  function openZoomView() {
    zoomImage.src = modalImage.src;
    zoomImage.alt = modalImage.alt;
    zoomView.hidden = false;
    window.CargoGuideStep.fitZoomedPicture(zoomView, zoomImage);
    zoomView.scrollTo(0, 0);
    zoomCloseButton.focus();
  }

  function closeZoomView() {
    zoomView.hidden = true;
    zoomInButton.focus();
  }

  // Back to CarGO returns to the page the person came from, when it is a page of this site.
  if (backToAppLink && document.referrer) {
    try {
      const previousPage = new URL(document.referrer);
      if (previousPage.origin === window.location.origin && !previousPage.pathname.startsWith('/user-guide')) {
        backToAppLink.href = previousPage.pathname + previousPage.search;
      }
    } catch (badAddress) { /* keep the home page */ }
  }

  let guideRoles = [];
  let guideReader = null;
  let stepsOfSelectedRole = [];
  let currentStepIndex = 0;
  let buttonThatOpenedModal = null;

  async function loadGuideRoles() {
    if (guideRoles.length === 0) {
      const response = await fetch(STEPS_FILE_URL, { credentials: 'same-origin' });
      const guideData = await response.json();
      guideRoles = guideData.roles;
      guideReader = guideData.reader || null;
    }
    return guideRoles;
  }

  // "Hi Ana. Leader, Marikina." Parts that are not known are left out.
  function showGreeting() {
    if (!guideReader) return;
    const hello = guideReader.first_name ? `Hi ${guideReader.first_name}.` : 'Hi.';
    const roleAndCampus = [guideReader.role, guideReader.campus].filter(Boolean).join(', ');
    greetingText.textContent = roleAndCampus ? `${hello} ${roleAndCampus}.` : hello;
    greetingText.hidden = false;
  }

  function showTab(tabName) {
    const isFaq = tabName === 'faq';
    stepListBox.hidden = isFaq;
    faqBox.hidden = !isFaq;
    stepsTabButton.setAttribute('aria-current', String(!isFaq));
    faqTabButton.setAttribute('aria-current', String(isFaq));
  }

  function showRoleQuestions(role) {
    faqSearchInput.value = '';
    faqNoMatchText.hidden = true;
    faqListBox.textContent = '';
    (role.faq || []).forEach((entry) => {
      const question = window.CargoGuideStep.createQuestion(entry);
      const stepIndex = role.steps.findIndex((step) => step.id === entry.step_id);
      if (stepIndex >= 0) {
        const showStepButton = document.createElement('button');
        showStepButton.type = 'button';
        showStepButton.className = 'guide-open-step';
        showStepButton.textContent = 'Show me the step';
        showStepButton.addEventListener('click', () => openStepModal(stepIndex, showStepButton));
        question.appendChild(showStepButton);
      }
      faqListBox.appendChild(question);
    });
  }

  function filterQuestions() {
    const wanted = faqSearchInput.value.trim().toLowerCase();
    let shownCount = 0;
    Array.from(faqListBox.children).forEach((question) => {
      const answerText = `${question.querySelector('summary').textContent} ${question.querySelector('p').textContent}`;
      question.hidden = !answerText.toLowerCase().includes(wanted);
      if (!question.hidden) shownCount += 1;
    });
    faqNoMatchText.hidden = shownCount > 0;
  }

  function showRoleSteps(roleIndex) {
    const selectedRole = guideRoles[roleIndex];
    showRoleQuestions(selectedRole);
    stepsOfSelectedRole = selectedRole.steps;
    stepListBox.innerHTML = '';

    const roleHeading = document.createElement('h2');
    roleHeading.textContent = selectedRole.name;
    stepListBox.appendChild(roleHeading);
    if (selectedRole.intro) {
      const roleIntro = document.createElement('p');
      roleIntro.textContent = selectedRole.intro;
      stepListBox.appendChild(roleIntro);
    }

    if (stepsOfSelectedRole.length === 0) {
      const noStepsNote = document.createElement('p');
      noStepsNote.textContent = 'Steps for this role are being added.';
      stepListBox.appendChild(noStepsNote);
      return;
    }

    stepsOfSelectedRole.forEach((step, stepIndex) => {
      const stepRow = document.createElement('div');
      stepRow.className = 'guide-step-row';

      const stepLabel = document.createElement('span');
      stepLabel.textContent = `${stepIndex + 1}. ${step.title}`;

      const showStepButton = document.createElement('button');
      showStepButton.type = 'button';
      showStepButton.className = 'guide-open-step';
      showStepButton.textContent = 'Show';
      showStepButton.setAttribute('aria-label', `Show step ${stepIndex + 1}: ${step.title}`);
      showStepButton.addEventListener('click', () => openStepModal(stepIndex, showStepButton));

      stepRow.append(stepLabel, showStepButton);
      stepListBox.appendChild(stepRow);
    });
  }

  function renderRoleButtons() {
    guideRoles.forEach((role, roleIndex) => {
      const roleButton = document.createElement('button');
      roleButton.type = 'button';
      roleButton.textContent = role.name;
      roleButton.addEventListener('click', () => {
        roleButtons().forEach((button) => button.setAttribute('aria-current', 'false'));
        roleButton.setAttribute('aria-current', 'true');
        showRoleSteps(roleIndex);
      });
      roleButtonsBox.appendChild(roleButton);
    });
  }

  function roleButtons() {
    return Array.from(roleButtonsBox.querySelectorAll('button'));
  }

  function openStepModal(stepIndex, openingButton) {
    buttonThatOpenedModal = openingButton;
    currentStepIndex = stepIndex;
    stepModal.hidden = false;
    renderCurrentModalStep();
    closeStepButton.focus();
  }

  // Phones get the picture taken on a phone, so the screen shown matches the one in their hand.
  function pictureFor(step) {
    const isPhoneScreen = window.matchMedia('(max-width: 575.98px)').matches;
    return isPhoneScreen && step.phoneImage ? step.phoneImage : step.image;
  }

  function renderCurrentModalStep() {
    const currentStep = stepsOfSelectedRole[currentStepIndex];
    modalTitle.textContent = `Step ${currentStepIndex + 1} of ${stepsOfSelectedRole.length}: ${currentStep.title}`;
    modalImage.src = pictureFor(currentStep);
    modalImage.alt = currentStep.title;
    window.CargoGuideStep.showStepText(currentStep, modalCaption, modalInstructions, modalNote, modalWhy);
    showShowMeLink(currentStep.link);
    // Back and Next start each step at the top, so the caption and picture are in view.
    if (modalScrollBox) modalScrollBox.scrollTop = 0;
    stepModal.scrollTop = 0;
    previousStepButton.disabled = currentStepIndex === 0;
    nextStepButton.disabled = currentStepIndex === stepsOfSelectedRole.length - 1;
  }

  function moveToStep(stepChange) {
    currentStepIndex += stepChange;
    renderCurrentModalStep();
    modalTitle.focus({ preventScroll: true });
  }

  // Show me opens the page the step is about. Only pages of this site are allowed.
  function showShowMeLink(stepLink) {
    if (!showMeLink) return;
    const isPageOfThisSite = typeof stepLink === 'string' && stepLink.startsWith('/') && !stepLink.startsWith('//');
    showMeLink.hidden = !isPageOfThisSite;
    if (isPageOfThisSite) showMeLink.href = stepLink;
  }

  function closeStepModal() {
    stepModal.hidden = true;
    if (buttonThatOpenedModal) {
      buttonThatOpenedModal.focus();
    }
  }

  async function saveGuideForOffline() {
    if (!('caches' in window)) {
      saveStatusText.textContent = 'This browser cannot save the guide. It still works while you are online.';
      return;
    }
    saveOfflineButton.disabled = true;
    saveStatusText.textContent = 'Saving the guide...';
    try {
      const roles = await loadGuideRoles();
      const stepImageUrls = roles.flatMap((role) => role.steps.flatMap((step) => [step.image, step.phoneImage].filter(Boolean)));
      const allFileUrls = [...GUIDE_PAGE_FILE_URLS, ...stepImageUrls];
      const guideCache = await caches.open(GUIDE_CACHE_NAME);
      await guideCache.addAll(allFileUrls);
      saveStatusText.textContent = `The guide is saved. ${allFileUrls.length} files are available offline.`;
    } catch (error) {
      saveStatusText.textContent = 'The guide could not be saved. Check your connection and try again.';
    } finally {
      saveOfflineButton.disabled = false;
    }
  }

  stepsTabButton.addEventListener('click', () => showTab('steps'));
  faqTabButton.addEventListener('click', () => showTab('faq'));
  faqSearchInput.addEventListener('input', filterQuestions);
  previousStepButton.addEventListener('click', () => moveToStep(-1));
  nextStepButton.addEventListener('click', () => moveToStep(1));
  closeStepButton.addEventListener('click', closeStepModal);
  zoomImage.addEventListener('load', () => window.CargoGuideStep.fitZoomedPicture(zoomView, zoomImage));
  zoomInButton.addEventListener('click', openZoomView);
  modalImage.addEventListener('click', openZoomView);
  zoomCloseButton.addEventListener('click', closeZoomView);
  // A press on the dark background also closes the zoomed picture.
  zoomView.addEventListener('click', (clickEvent) => { if (clickEvent.target === zoomView) closeZoomView(); });
  document.addEventListener('keydown', (keyboardEvent) => {
    if (keyboardEvent.key !== 'Escape') return;
    if (!zoomView.hidden) { closeZoomView(); return; }
    if (!stepModal.hidden) closeStepModal();
  });
  saveOfflineButton.addEventListener('click', saveGuideForOffline);

  loadGuideRoles()
    .then(() => {
      showGreeting();
      renderRoleButtons();
      tabsBox.hidden = false;
      // One role only: its name is already the heading, so no role buttons are needed.
      roleButtonsBox.hidden = guideRoles.length < 2;
      if (guideRoles.length > 0) {
        roleButtons()[0].click();
      }
    })
    .catch(() => {
      stepListBox.textContent = 'The guide could not be loaded. Check your connection and try again.';
    });
})();
