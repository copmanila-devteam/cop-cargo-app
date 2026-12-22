import {Application, Controller} from'./stimulus.js'
import {drawQrCode, isQrLibraryLoaded} from './invite-qr.js'

const app = Application.start();

const $ = window.$;

class Attendees extends Controller{

    static targets = ["table", 'attendeeForm', 'formMessages', 'copiderrors', 'firstnameerrors', 'middlenameerrors', 'lastnameerrors', 'mobileerrors', 'emailerrors', 'mobileContainer',

        "tableContainer",

        'inviteLink', 'inviteMessage', 'inviteActions', 'shareButton', 'qrToggle', 'qrPanel', 'qrCanvas', 'qrFullCanvas', 'qrModal', 'claimsCard', 'claimsList', 'approveAllButton',

    ]

    static values = {

        entriesUrl: String,

        inviteUrl: String,
        logoUrl: String,

        regenerateUrl: String,

        claimsUrl: String,

        approveAllUrl: String,

    }

    connect(){

        this.getAttendees()

        this._loadInviteQrLogo()
        this.loadInviteLink()

        this.loadClaims()
        this._startWatchingClaims()

    }

    // 1.24.20: ---- People who sign up through the invite link appear here without reloading the page ----

    disconnect(){
        clearInterval(this._claimsTimer);
        document.removeEventListener('visibilitychange', this._whenTabShown);
    }

    /** Asks for the waiting sign-ups every 20 seconds while the tab is in front, and at once when the leader comes back to it. */
    _startWatchingClaims(){
        const CHECK_EVERY_MS = 20000;
        this._claimsTimer = setInterval(() => { if (!document.hidden) this.loadClaims(); }, CHECK_EVERY_MS);
        this._whenTabShown = () => { if (!document.hidden) this.loadClaims(); };
        document.addEventListener('visibilitychange', this._whenTabShown);
    }


    _getCSRFToken() {

        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';

    }

    _clearFieldErrors(){

        [
            this.copiderrorsTarget,
            this.firstnameerrorsTarget,
            this.middlenameerrorsTarget,
            this.lastnameerrorsTarget,
        ].forEach(target => target.replaceChildren());

    }

    resetForm(){

        this.attendeeFormTarget.reset();
        this._clearFieldErrors();

    }

    prepareAddMember(){

        this.resetForm()
        this.formMessagesTarget.replaceChildren()

    }

    async addAttendee(event){

        event.preventDefault()
        this._clearFieldErrors();
        this.formMessagesTarget.replaceChildren();
        const form = event.currentTarget;
        const submitButton = form.querySelector('button[type="submit"]');
        if (submitButton) submitButton.disabled = true;

        const formData = {

            cop_id: form.elements.cop_id.value,

            first_name: form.elements.first_name.value,

            middle_name: form.elements.middle_name.value,

            last_name: form.elements.last_name.value,

            mobile: form.elements.mobile.value,

            email: form.elements.email.value,

        }

        try{

            const response = await fetch(this.entriesUrlValue, {

                method: 'POST',

                headers: {

                    'Content-Type':'application/json',

                    'X-Requested-With': 'XMLHttpRequest',

                    'X-CSRFToken': this._getCSRFToken(),

                },

                body: JSON.stringify(formData)

            });

            if (response.ok){

                this.getAttendees()

            }

            const data = await response.json();

            if (!response.ok) {

                this._showMessage(data['message'] || 'Unable to add member.', 'danger');
                return;

            }

            if (data['Status'] == 'Success'){

                this.resetForm();
                this._showMessage(data['message'], 'success');

                const modal = window.bootstrap?.Modal.getInstance(
                    this.element.querySelector('#addMemberModal')
                );
                modal?.hide();

                this.getAttendees();

            }

            else if (data['Status'] == 'Error Fields'){

                console.log(data['message'])

                const errorFields = data['message'];
                const errorTargets = {
                    cop_id: this.copiderrorsTarget,
                    first_name: this.firstnameerrorsTarget,
                    middle_name: this.middlenameerrorsTarget,
                    last_name: this.lastnameerrorsTarget,
                    mobile: this.mobileerrorsTarget,
                    email: this.emailerrorsTarget,
                };

                Object.entries(errorTargets).forEach(([field, target]) => {
                    (errorFields?.[field] || []).forEach(error => {
                        const item = document.createElement('li');
                        item.textContent = error['message'];
                        target.appendChild(item);
                    });
                });

            }

            else if (data['Status'] == 'Error'){

                this._showMessage(data['message'] || 'Unable to add member.', 'danger');

            }

        }

        catch(error){

            console.error('Unable to add member:', error);
            this._showMessage('Could not add member. Please try again.', 'danger');

        } finally {

            if (submitButton) submitButton.disabled = false;

        }

    }

    // 1.24.51: change the mobile number and email of a member already on the list
    openContactEditor(event){
        event.preventDefault();
        const member = this.membersById ? this.membersById.get(String(event.currentTarget.dataset.id)) : null;
        if (!member) return;
        const form = document.getElementById('editContactForm');
        form.dataset.memberId = member.id;
        document.getElementById('editContactName').textContent = `${member.first_name} ${member.last_name}`;
        form.elements.mobile.value = member.mobile || '';
        form.elements.email.value = member.email || '';
        document.getElementById('editContactError').textContent = '';
        window.bootstrap.Modal.getOrCreateInstance(document.getElementById('editContactModal')).show();
    }

    async saveContact(event){
        event.preventDefault();
        const form = event.currentTarget;
        const errorBox = document.getElementById('editContactError');
        const saveButton = form.querySelector('button[type="submit"]');
        errorBox.textContent = '';
        saveButton.disabled = true;
        try {
            const response = await fetch(`/attendees/${form.dataset.memberId}/contact/`, {
                method: 'PATCH',
                headers: {'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': this._getCSRFToken()},
                body: JSON.stringify({mobile: form.elements.mobile.value, email: form.elements.email.value}),
            });
            const answer = await response.json();
            if (answer['Status'] === 'Success') {
                window.bootstrap.Modal.getOrCreateInstance(document.getElementById('editContactModal')).hide();
                this.getAttendees();
            } else {
                errorBox.textContent = answer['message'] || 'Could not save. Try again.';
            }
        } catch (error) {
            errorBox.textContent = 'Could not reach the server. Check your connection and try again.';
        } finally {
            saveButton.disabled = false;
        }
    }

    async deleteAttendee(event){

        event.preventDefault()

        const id = event.currentTarget.dataset.id;

        try{

            const response = await fetch(`/attendees/${id}/delete/`,{

                method:"DELETE",

                headers:{

                    'Content-Type': 'application/json',

                    'X-Requested-With':'XMLHttpRequest',

                    'X-CSRFToken': this._getCSRFToken(),

                }

            });

            if (response.ok) {

                }

            const data = await response.json()

            if (data['Status'] == 'Success'){

                console.log(data['message'])

                this.getAttendees();

            }

            else if (data['Status'] == 'Error'){

                console.log(data['message'])

            }

        }catch(error){

            console.log(error)

        }

    }

    // Emmanuel Callado 2026-10-30: ---- Invite link + pending invitees ----

    _escape(value){

        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');

    }

    async _request(url, method = 'GET'){

        const response = await fetch(url, {

            method: method,

            headers: {

                'X-Requested-With': 'XMLHttpRequest',

                'X-CSRFToken': this._getCSRFToken(),

            }

        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {

            const error = new Error(data['message'] || 'Request failed');

            error.status = response.status;

            error.data = data;

            throw error;

        }

        return data;

    }

    _showMessage(text, kind, duration = 3000){

        // text comes from the server but is escaped anyway; fades out after 3 seconds
        const alert = $(`<div class="col-12"><div class="alert alert-${kind}" role="alert">${this._escape(text)}</div></div>`);

        $(this.formMessagesTarget).append(alert);

        setTimeout(() => alert.fadeOut(() => alert.remove()), duration);

    }

    async loadInviteLink(){

        try{

            const data = await this._request(this.inviteUrlValue);

            if (data['Status'] == 'Success'){

                this.inviteLinkTarget.value = data['url'];
                this._refreshInviteSharing();

            }

            else{

                this.inviteLinkTarget.placeholder = data['message'] || 'Invite link unavailable';

            }

        }catch(error){

            console.log(error)

            // Handle specific error cases with helpful messages
            if (error.status === 403) {

                this.inviteLinkTarget.placeholder = 'Only approved leaders can generate invite links.';

            } else if (error.data && error.data['message']) {

                this.inviteLinkTarget.placeholder = this._escape(error.data['message']);

            } else {

                // Emmanuel Callado 2026-10-30: was silent; a server error (non-JSON response) left the box blank with no hint
                this.inviteLinkTarget.placeholder = 'Could not load your link. Please refresh the page.';

            }

        }

    }

    // 1.24.11: ---- Share the invite link: Copy, Share, QR code ----

    /** Runs whenever the link is loaded or replaced, so the buttons and the QR code always match the link in the box. */
    _refreshInviteSharing(){
        if (!this.hasInviteActionsTarget) return;
        const hasInviteLink = Boolean(this.inviteLinkTarget.value);
        this.inviteActionsTarget.classList.toggle('d-none', !hasInviteLink);
        // Phones offer the share sheet (Messenger, Viber, SMS); most desktop browsers do not.
        this.shareButtonTarget.classList.toggle('d-none', typeof navigator.share !== 'function');
        this.qrToggleTarget.classList.toggle('d-none', !isQrLibraryLoaded());
        if (hasInviteLink && this._isInviteQrOpen()) this._drawInviteQr();
    }

    /** The CarGO logo goes in the middle of the QR code. Until it has loaded, or if it cannot load, the plain code is drawn. */
    _loadInviteQrLogo(){
        if (!this.hasLogoUrlValue || !this.logoUrlValue) return;
        this._inviteQrLogo = new Image();
        this._inviteQrLogo.onload = () => { if (this.inviteLinkTarget.value && this._isInviteQrOpen()) this._drawInviteQr(); };
        this._inviteQrLogo.src = this.logoUrlValue;
    }

    _isInviteQrOpen(){
        return !this.qrPanelTarget.classList.contains('d-none');
    }

    /** The small canvas is shown on the page; the large one is used for full screen and for the saved picture. */
    _drawInviteQr(){
        const inviteUrl = this.inviteLinkTarget.value;
        drawQrCode(this.qrCanvasTarget, inviteUrl, 480, this._inviteQrLogo);
        drawQrCode(this.qrFullCanvasTarget, inviteUrl, 1024, this._inviteQrLogo);
    }

    toggleInviteQr(){
        const willOpen = !this._isInviteQrOpen();
        if (willOpen) this._drawInviteQr();
        this.qrPanelTarget.classList.toggle('d-none', !willOpen);
        this.qrToggleTarget.textContent = willOpen ? 'Hide QR code' : 'Show QR code';
        this.qrToggleTarget.setAttribute('aria-expanded', String(willOpen));
    }

    async shareInviteLink(){
        try{
            await navigator.share({title: 'CarGO invite', text: 'Join my Go Group in CarGO:', url: this.inviteLinkTarget.value});
        }catch(error){
            // Closing the share sheet is not an error worth showing
            if (error.name !== 'AbortError') this._flashInviteMessage('Could not open sharing. Use Copy link instead.');
        }
    }

    saveInviteQr(){
        this._drawInviteQr();
        this.qrFullCanvasTarget.toBlob(pictureBlob => {
            const pictureUrl = URL.createObjectURL(pictureBlob);
            const downloadLink = document.createElement('a');
            downloadLink.href = pictureUrl;
            downloadLink.download = 'cargo-invite-qr.png';
            document.body.appendChild(downloadLink);
            downloadLink.click();
            downloadLink.remove();
            URL.revokeObjectURL(pictureUrl);
        }, 'image/png');
    }

    showInviteQrFullScreen(){
        this._drawInviteQr();
        window.bootstrap.Modal.getOrCreateInstance(this.qrModalTarget).show();
    }

    async copyInviteLink(){

        const input = this.inviteLinkTarget;

        input.select();

        input.setSelectionRange(0, 99999); // iOS needs the explicit range

        try{

            await navigator.clipboard.writeText(input.value);

            this._flashInviteMessage('Copied!');

        }catch(error){

            // Clipboard API refused: the text is already selected, so Ctrl+C / the phone's Copy menu still works
            this._flashInviteMessage('Press Ctrl+C to copy');

        }

    }

    _flashInviteMessage(text){

        this.inviteMessageTarget.textContent = text;

        clearTimeout(this._inviteMessageTimer);

        this._inviteMessageTimer = setTimeout(() => this.inviteMessageTarget.textContent = '', 2000);

    }

    async regenerateInviteLink(event){

        event.preventDefault();

        if (!confirm('Generate a new link? The current link will stop working.')) return;

        try{

            const data = await this._request(this.regenerateUrlValue, 'POST');

            if (data['Status'] == 'Success'){

                this.inviteLinkTarget.value = data['url'];
                this._refreshInviteSharing();

                this._flashInviteMessage('New link ready');

            } else {

                this._showMessage(data['message'] || 'Failed to regenerate link', 'danger');

            }

        }catch(error){

            console.log(error);

            let errorMsg = 'Could not regenerate link. Please try again.';

            if (error.status === 403) {

                errorMsg = 'Only approved leaders can regenerate invite links.';

            } else if (error.data && error.data['message']) {

                errorMsg = this._escape(error.data['message']);

            }

            this._showMessage(errorMsg, 'danger');

        }

    }

    async loadClaims(){

        try{

            const data = await this._request(this.claimsUrlValue);

            if (data['Status'] != 'Success') return;

            const claims = data['data_entries'];
            // The list is redrawn only when who is waiting has changed, so a button the leader is about to press does not move.
            const waitingNow = claims.map(claim => claim['id']).join(',');
            const hadFewerBefore = this._waitingClaimIds !== undefined && claims.some(claim => !this._waitingClaimIds.split(',').includes(String(claim['id'])));
            if (waitingNow === this._waitingClaimIds) return;
            this._waitingClaimIds = waitingNow;
            window.dispatchEvent(new CustomEvent('cargo:claims-changed', { detail: { waitingCount: claims.length } }));
            if (hadFewerBefore) this._showMessage('A new person signed up through your invite link. See Pending invitees.', 'success', 6000);

            this.claimsCardTarget.classList.toggle('d-none', claims.length === 0);

            // Emmanuel Callado 2026-10-30: the button is optional. A missing target used to throw here and leave the list empty.

            if (this.hasApproveAllButtonTarget){

                this.approveAllButtonTarget.classList.toggle('d-none', claims.length < 2);

            }

            this.claimsListTarget.innerHTML = claims.map(claim => `

                <li class="list-group-item px-0">

                    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">

                        <div>

                            <div class="fw-bold">${this._escape(claim.full_name)}</div>

                            <div class="small text-muted">

                                <span class="badge bg-light text-dark border">ID: ${this._escape(claim.cop_id)}</span>

                                ${claim.mobile ? `<a href="tel:${this._escape(claim.mobile)}">${this._escape(claim.mobile)}</a>` : ''}

                                ${claim.email ? `<a class="ms-1" href="mailto:${this._escape(claim.email)}">${this._escape(claim.email)}</a>` : ''}

                            </div>

                        </div>

                        <div class="d-flex gap-2">

                            <button class="btn btn-sm btn-success" data-id="${claim.id}" data-decision="approve" data-action="click->attendees#reviewClaim">Approve</button>

                            <button class="btn btn-sm btn-outline-secondary" data-id="${claim.id}" data-decision="decline" data-action="click->attendees#reviewClaim">Decline</button>

                        </div>

                    </div>

                </li>`).join('');

        }catch(error){

            console.log(error)

        }

    }

    async approveAll(event){

        event.preventDefault();

        const count = this.claimsListTarget.children.length;

        if (!confirm(`Approve all ${count} pending invitees?`)) return;

        const button = event.currentTarget;

        button.disabled = true; // no double clicks

        try{

            const data = await this._request(this.approveAllUrlValue, 'POST');

            // Skipped people are listed in the message, so keep it up longer than a normal toast
            this._showMessage(data['message'] || 'Something went wrong.', data['Status'] == 'Success' ? 'success' : 'danger', data['skipped'] ? 10000 : 3000);

            this.loadClaims();

            if (data['approved']){

                this.getAttendees();

            }

        }catch(error){

            console.log(error)

        }finally{

            button.disabled = false;

        }

    }

    async reviewClaim(event){

        event.preventDefault();

        const button = event.currentTarget;

        const {id, decision} = button.dataset;

        button.disabled = true; // no double clicks

        try{

            const data = await this._request(`/attendees/claims/${id}/${decision}/`, 'POST');

            this._showMessage(data['message'] || 'Something went wrong.', data['Status'] == 'Success' ? 'success' : 'danger');

            this.loadClaims();

            if (data['Status'] == 'Success' && decision == 'approve'){

                this.getAttendees();

            }

        }catch(error){

            console.log(error)

            button.disabled = false;

        }

    }

    async getAttendees(){

        try{

            const response = await fetch(this.entriesUrlValue, {

                method: 'GET',

                headers: {

                    'Content-Type':'application/json',

                    'X-Requested-With': 'XMLHttpRequest',

                    'Cache-Control': 'no-cache',

                }

            });

            const data = await response.json()

            if (data['Status'] == 'Success'){

                if ($.fn.DataTable.isDataTable(this.tableTarget)){

                    $(this.tableTarget).DataTable().clear().destroy();

                }

                $(this.mobileContainerTarget).empty()

                if (data['data_entries'] && data['data_entries'].length > 0){

                        $(this.tableContainerTarget).find('p').remove()

                        $(this.tableTarget).css('display','table');

                        this.membersById = new Map(data['data_entries'].map(member => [String(member.id), member]));
                        $(this.tableTarget).DataTable({

                            data: data['data_entries'],

                            paging:true,

                            searching: true,

                            info: true,

                            columns: [

                                {data: 'cop_id'},

                                {data: 'first_name'},

                                {data: 'middle_name'},

                                {data: 'last_name'},

                                {data: 'mobile', defaultContent: '', render: (mobile) => this._escape(mobile || '')},

                                {data: 'email', defaultContent: '', render: (email) => this._escape(email || '')},

                                {data: 'id',

                                render:(data) => `<a class="btn btn-outline-success me-1" data-id=${data} data-action="click->attendees#openContactEditor" href="#">Edit</a><a class="btn btn-danger" data-id=${data} data-action="click->attendees#deleteAttendee" href="#">Delete</a>`

                                }

                            ]

                        })

                    if (data['data_entries'] && data['data_entries'].length > 0){

                        data['data_entries'].forEach(person => {

                            const cardHtml = `

                                <div class="card mb-3 shadow-sm border-start border-success border-4">

                                    <div class="card-body p-3">

                                        <div class="d-flex justify-content-between align-items-center mb-2">

                                            <span class="badge bg-light text-dark border">ID: ${person.cop_id}</span>

                                            <div class="dropdown">

                                                <i class="bi bi-three-dots-vertical" data-bs-toggle="dropdown"></i>

                                                <ul class="dropdown-menu">

                                                    <!--<li><a class="dropdown-item" href="#" data-action="click->attendees#edit" data-id="${person.id}">Edit</a></li>-->

                                                    <li><a class="dropdown-item text-danger" href="#" data-action="click->attendees#deleteAttendee" data-id="${person.id}">Delete</a></li>

                                                </ul>

                                            </div>

                                        </div>

                                        

                                        <h6 class="mb-1 fw-bold">${person.first_name} ${person.last_name}</h6>

                                        <p class="text-muted small mb-0">Middle: ${person.middle_name || 'N/A'}</p>

                                        ${person.mobile ? `<p class="text-muted small mb-0">Mobile: <a href="tel:${this._escape(person.mobile)}">${this._escape(person.mobile)}</a></p>` : ''}

                                        ${person.email ? `<p class="text-muted small mb-0">Email: <a href="mailto:${this._escape(person.email)}">${this._escape(person.email)}</a></p>` : ''}

                                        

                                        <div class="d-flex gap-2 mt-3">

                                            <!--<button class="btn btn-sm btn-outline-primary flex-grow-1" 

                                                    data-action="click->attendees#edit" data-id="${person.id}">

                                                <i class="bi bi-pencil"></i> Edit

                                            </button>-->

                                            <button class="btn btn-sm btn-outline-success flex-grow-1" data-action="click->attendees#openContactEditor" data-id="${person.id}">
                                                <i class="bi bi-pencil"></i> Edit
                                            </button>
                                            <button class="btn btn-sm btn-outline-danger flex-grow-1" 

                                                    data-action="click->attendees#deleteAttendee" data-id="${person.id}">

                                                <i class="bi bi-trash"></i> Delete

                                            </button>

                                        </div>

                                    </div>

                                </div>

                            `;

                            $(this.mobileContainerTarget).append(cardHtml);

                        });

                    }

                    }

                    else{

                        $(this.tableTarget).css('display','none');

                        $(this.tableContainerTarget).addClass('text-center')

                        $(this.tableContainerTarget).append('<p>No data available</p>')

                    }

            }

            else if (data['Status'] == 'Error') {

            }

        }catch(error){

            console.log(error)

        }

    }

}

app.register('attendees', Attendees)
