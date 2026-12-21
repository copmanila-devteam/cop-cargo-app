/*
 * 1.24.34: the Invite Members and Add Members buttons of the Trip page open windows on the same page,
 * so a half-filled trip is not left behind.
 *   Invite Members: the leader's invite link with Copy, Share (phones) and a QR code with the CarGO logo.
 *   Add Members: saves a new member to the leader's list (same address and checks as the CarGO Members page),
 *                then lists and selects them for this trip.
 */
import {drawQrCode, isQrLibraryLoaded} from './invite-qr.js';

const csrfToken = () => document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
const passengersController = () => window.Stimulus?.getControllerForElementAndIdentifier(document.querySelector('[data-controller~="passengers"]'), 'passengers');

// ---------- Invite Members ----------
const inviteModal = document.getElementById('trip-invite-modal');
if (inviteModal) {
    const linkBox = document.getElementById('trip-invite-link');
    const copyButton = document.getElementById('trip-invite-copy');
    const shareButton = document.getElementById('trip-invite-share');
    const saveButton = document.getElementById('trip-invite-save');
    const qrCanvas = document.getElementById('trip-invite-qr');
    const errorText = document.getElementById('trip-invite-error');
    const statusText = document.getElementById('trip-invite-status');
    const logo = new Image();
    let inviteUrl = '';
    const drawCode = () => { if (inviteUrl && isQrLibraryLoaded()) drawQrCode(qrCanvas, inviteUrl, 480, logo); };
    logo.onload = drawCode;
    logo.src = inviteModal.dataset.logoUrl;

    inviteModal.addEventListener('show.bs.modal', async () => {
        if (inviteUrl) return;
        errorText.classList.add('d-none');
        try {
            const response = await fetch(inviteModal.dataset.inviteUrl, {headers: {'X-Requested-With': 'XMLHttpRequest'}});
            const answer = await response.json();
            if (!response.ok || !answer.url) throw new Error(answer.message || 'Your invite link could not be loaded.');
            inviteUrl = answer.url;
            linkBox.value = inviteUrl;
            copyButton.disabled = false;
            saveButton.disabled = !isQrLibraryLoaded();
            shareButton.classList.toggle('d-none', typeof navigator.share !== 'function');
            drawCode();
        } catch (problem) {
            linkBox.value = '';
            errorText.textContent = problem.message || 'Your invite link could not be loaded. Try again.';
            errorText.classList.remove('d-none');
        }
    });
    copyButton.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(inviteUrl); } catch (problem) { linkBox.select(); document.execCommand('copy'); }
        statusText.textContent = 'Link copied. Paste it in a message to your members.';
    });
    shareButton.addEventListener('click', async () => {
        try { await navigator.share({title: 'CarGO invite', text: 'Join my Go Group in CarGO:', url: inviteUrl}); } catch (problem) { /* closed by the person */ }
    });
    saveButton.addEventListener('click', () => {
        const downloadLink = document.createElement('a');
        downloadLink.href = qrCanvas.toDataURL('image/png');
        downloadLink.download = 'cargo-invite-qr.png';
        downloadLink.click();
    });
}

// ---------- Add Members ----------
const memberModal = document.getElementById('new-member-modal');
const memberForm = document.getElementById('new-member-form');
if (memberModal && memberForm) {
    const saveButton = document.getElementById('new-member-save');
    const generalError = document.getElementById('new-member-error');
    const fieldValue = name => memberForm.elements[name].value.trim();
    const clearErrors = () => {
        memberForm.querySelectorAll('[data-error-for]').forEach(errorLine => { errorLine.textContent = ''; });
        generalError.textContent = '';
    };
    const showFieldError = (name, message) => {
        const errorLine = memberForm.querySelector(`[data-error-for="${name}"]`);
        if (errorLine) errorLine.textContent = message; else generalError.textContent = message;
    };

    // What was typed is kept: closing the window, Cancel, or reloading the page does not lose it. It is cleared only after a save.
    const DRAFT_KEY = 'cargo-new-member-draft';
    const DRAFT_FIELDS = ['cop_id', 'first_name', 'middle_name', 'last_name', 'mobile', 'email'];
    const saveDraft = () => {
        try { sessionStorage.setItem(DRAFT_KEY, JSON.stringify(Object.fromEntries(DRAFT_FIELDS.map(name => [name, memberForm.elements[name].value])))); } catch (problem) { /* storage is a convenience only */ }
    };
    const clearDraft = () => { try { sessionStorage.removeItem(DRAFT_KEY); } catch (problem) { /* ignore */ } };
    try {
        const draft = JSON.parse(sessionStorage.getItem(DRAFT_KEY) || '{}');
        DRAFT_FIELDS.forEach(name => { if (draft[name]) memberForm.elements[name].value = draft[name]; });
    } catch (problem) { /* ignore a broken draft */ }
    memberForm.addEventListener('input', saveDraft);
    memberModal.addEventListener('shown.bs.modal', () => memberForm.elements.first_name.focus());
    memberModal.addEventListener('hidden.bs.modal', clearErrors);

    memberForm.addEventListener('submit', async event => {
        event.preventDefault();
        clearErrors();
        const member = {cop_id: fieldValue('cop_id'), first_name: fieldValue('first_name'), middle_name: fieldValue('middle_name'), last_name: fieldValue('last_name'),
                        mobile: fieldValue('mobile'), email: fieldValue('email')};
        let hasMissing = false;
        if (!member.first_name) { showFieldError('first_name', 'Enter the first name.'); hasMissing = true; }
        if (!member.last_name) { showFieldError('last_name', 'Enter the last name.'); hasMissing = true; }
        if (member.cop_id && !/^\d{1,6}$/.test(member.cop_id)) { showFieldError('cop_id', 'COP ID is up to 6 digits.'); hasMissing = true; }
        if (member.email && !memberForm.elements.email.checkValidity()) { showFieldError('email', 'Enter a valid email address.'); hasMissing = true; }
        if (hasMissing) { memberForm.querySelector('[data-error-for]:not(:empty)')?.previousElementSibling?.focus(); return; }

        saveButton.disabled = true;
        try {
            const response = await fetch(memberModal.dataset.saveUrl, {
                method: 'POST',
                headers: {'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken(), 'Content-Type': 'application/json'},
                body: JSON.stringify(member),
            });
            const answer = await response.json();
            if (answer.Status === 'Error Fields') {
                Object.entries(answer.message || {}).forEach(([name, problems]) => showFieldError(name, problems.map(problem => problem.message).join(' ')));
                return;
            }
            if (answer.Status !== 'Success') { generalError.textContent = answer.message || 'The member could not be saved.'; return; }

            // The saved list on this page is the data the members list is drawn from; add the new member and draw it again.
            const listData = document.getElementById('attendees-data');
            const savedMembers = JSON.parse(listData.textContent || '[]');
            savedMembers.push({cop_id: member.cop_id ? Number(member.cop_id) : null, first_name: member.first_name, middle_name: member.middle_name, last_name: member.last_name});
            listData.textContent = JSON.stringify(savedMembers);
            const passengers = passengersController();
            if (passengers) {
                passengers.renderMemberPicker();
                passengers.renderPassengerCard(member.first_name, member.middle_name, member.last_name, member.cop_id);
                passengers.syncMemberPicker();
            }
            memberForm.reset();
            clearDraft();
            window.bootstrap?.Modal.getInstance(memberModal)?.hide();
        } catch (problem) {
            generalError.textContent = 'The member could not be saved. Check your connection and try again.';
        } finally {
            saveButton.disabled = false;
        }
    });
}
