/**
 * "Report an issue" button (Report a problem before 1.24.33) at the top of a page (templates/partials/report_problem.html).
 * A press takes a picture of the page as the person sees it, then opens the dialog. The report reaches the System Admin's
 * Issues page: under the sender's name when signed in, or with who they say they are when sent from the sign-in page.
 * The screenshot library (html2canvas, 200 KB) is fetched only on the first press.
 */
(function () {
    'use strict';

    // Signed in: /reports/api/issues/report/. Sign-in page: the address that needs no sign-in (set by the template).
    const REPORT_URL = document.currentScript.dataset.reportUrl || '/reports/api/issues/report/';
    const SCREENSHOT_LIBRARY_URL = document.currentScript.dataset.screenshotLibrary;
    // The server refuses pictures over 1.5 MB. 1280 px wide at this JPEG quality stays far below that.
    const MAX_SCREENSHOT_WIDTH = 1280;
    const JPEG_QUALITY = 0.7;

    const openButton = document.getElementById('report-problem-open');
    const dialog = document.getElementById('report-problem-dialog');
    if (!openButton || !dialog) return;
    const form = document.getElementById('report-problem-form');
    const screenshotBox = document.getElementById('report-problem-screenshot-box');
    const noScreenshotNote = document.getElementById('report-problem-no-screenshot');
    const preview = document.getElementById('report-problem-preview');
    const includeScreenshot = document.getElementById('report-problem-include');
    const categoryField = document.getElementById('report-problem-category');
    const subjectField = document.getElementById('report-problem-subject');
    const messageField = document.getElementById('report-problem-message');
    const resultLine = document.getElementById('report-problem-result');
    const sendButton = document.getElementById('report-problem-send');
    const openButtonLabel = openButton.querySelector('.report-problem-label');

    // Present only on the sign-in page, where the person says who they are.
    const contactFields = {
        email: document.getElementById('report-problem-email'), cop_id: document.getElementById('report-problem-cop-id'),
        first_name: document.getElementById('report-problem-first-name'), last_name: document.getElementById('report-problem-last-name'),
        website: document.getElementById('report-problem-website'),
    };

    /** What the person typed about themselves; empty when signed in. */
    function contactDetails() {
        const details = {};
        Object.keys(contactFields).forEach(function (name) { if (contactFields[name]) details[name] = contactFields[name].value.trim(); });
        return details;
    }

    let screenshotDataUrl = '';
    let libraryLoading = null;
    let haveCategoriesLoaded = false;

    function loadScreenshotLibrary() {
        if (window.html2canvas) return Promise.resolve();
        if (!libraryLoading) {
            libraryLoading = new Promise(function (resolve, reject) {
                const libraryScript = document.createElement('script');
                libraryScript.src = SCREENSHOT_LIBRARY_URL;
                libraryScript.onload = resolve;
                libraryScript.onerror = function () { libraryLoading = null; reject(new Error('The screenshot library did not load.')); };
                document.head.appendChild(libraryScript);
            });
        }
        return libraryLoading;
    }

    /** A JPEG data URL of the part of the page that is on screen now. */
    async function takeScreenshot() {
        await loadScreenshotLibrary();
        const pixelScale = Math.min(window.devicePixelRatio || 1, MAX_SCREENSHOT_WIDTH / window.innerWidth);
        const canvas = await window.html2canvas(document.documentElement, {
            x: window.scrollX, y: window.scrollY, width: window.innerWidth, height: window.innerHeight,
            windowWidth: window.innerWidth, windowHeight: window.innerHeight,
            scale: pixelScale, logging: false, useCORS: true,
            ignoreElements: function (element) { return element.id === 'cargo-loader'; },
        });
        return canvas.toDataURL('image/jpeg', JPEG_QUALITY);
    }

    function showResult(text, isError) {
        resultLine.textContent = text;
        resultLine.className = 'small mb-3 ' + (isError ? 'text-danger' : 'text-success');
    }

    /** A short confirmation at the bottom of the page, shown after the window closes. */
    function showSentNotice(text) {
        const notice = document.createElement('div');
        notice.setAttribute('role', 'status');
        notice.textContent = text;
        notice.style.cssText = 'position:fixed;left:16px;right:16px;bottom:20px;z-index:2000;max-width:420px;margin:0 auto;padding:14px 18px;'
            + 'border-radius:12px;background:#15211c;color:#fff;font:600 14px/1.4 Inter,system-ui,sans-serif;text-align:center;box-shadow:0 8px 24px rgba(0,0,0,.25)';
        document.body.appendChild(notice);
        window.setTimeout(function () { notice.remove(); }, 5000);
    }

    function loadCategories() {
        if (haveCategoriesLoaded) return;
        fetch(REPORT_URL, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
            .then(function (response) { return response.json(); })
            .then(function (answer) {
                if (!Array.isArray(answer.categories) || !answer.categories.length) return;
                categoryField.textContent = '';
                answer.categories.forEach(function (categoryName) {
                    const choice = document.createElement('option');
                    choice.textContent = categoryName;
                    categoryField.appendChild(choice);
                });
                haveCategoriesLoaded = true;
            })
            .catch(function () { /* "Other" stays as the only choice; the report can still be sent */ });
    }

    async function openReport() {
        openButton.disabled = true;
        if (openButtonLabel) openButtonLabel.textContent = 'Taking a picture…';
        try {
            screenshotDataUrl = await takeScreenshot();
        } catch (error) {
            screenshotDataUrl = '';
        }
        openButton.disabled = false;
        if (openButtonLabel) openButtonLabel.textContent = 'Report an issue';
        preview.src = screenshotDataUrl || '';
        screenshotBox.hidden = !screenshotDataUrl;
        noScreenshotNote.hidden = Boolean(screenshotDataUrl);
        includeScreenshot.checked = Boolean(screenshotDataUrl);
        showResult('', false);
        sendButton.disabled = false;
        loadCategories();
        dialog.showModal();
        subjectField.focus();
    }

    function sendReport(event) {
        event.preventDefault();
        sendButton.disabled = true;
        showResult('Sending…', false);
        fetch(REPORT_URL, {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': form.querySelector('[name=csrfmiddlewaretoken]').value },
            body: JSON.stringify(Object.assign(contactDetails(), {
                category: categoryField.value, subject: subjectField.value, message: messageField.value, page: window.location.href,
                screenshot: includeScreenshot.checked ? screenshotDataUrl : '',
            })),
        }).then(function (response) { return response.json().then(function (body) { return { isOk: response.ok, body: body }; }); })
            .then(function (answer) {
                if (!answer.isOk) { showResult(answer.body.error || 'Could not send the report.', true); sendButton.disabled = false; return; }
                subjectField.value = '';
                messageField.value = '';
                showResult('', false);
                dialog.close();
                showSentNotice('Report sent. The System Admin will look into it.');
            })
            .catch(function () { showResult('Could not reach the server. Check your connection and try again.', true); sendButton.disabled = false; });
    }

    openButton.addEventListener('click', openReport);
    form.addEventListener('submit', sendReport);
    document.getElementById('report-problem-cancel').addEventListener('click', function () { dialog.close(); });
})();
