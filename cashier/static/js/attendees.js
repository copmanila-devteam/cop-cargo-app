import {Application, Controller} from'./stimulus.js'


const app = Application.start()


const $ = window.$;


class Attendees extends Controller{


    static targets = ["table", 'attendeeForm', 'formMessages', 'copiderrors', 'firstnameerrors', 'middlenameerrors', 'lastnameerrors', 'mobileerrors', 'emaierrors', 'mobileContainer',

        "tableContainer",

        'inviteLink', 'inviteMessage', 'claimsCard', 'claimsList', 'approveAllButton',

    ]

    static values = {



        entriesUrl: String,

        inviteUrl: String,

        regenerateUrl: String,

        claimsUrl: String,

        approveAllUrl: String,

    }




    connect(){



        this.getAttendees()

        this.loadInviteLink()

        this.loadClaims()

    }



    _getCSRFToken() {

        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';

    }





    resetForm(){



        this.attendeeFormTarget.reset()

    }





    async addAttendee(e){

        e.preventDefault()



        const formData = {

            cop_id: $('#id_cop_id').val() ,

            first_name: $('#id_first_name').val(),

            middle_name: $('#id_middle_name').val(),

            last_name: $('#id_last_name').val(),

            mobile: $('#id_mobile').val(),

            email: $('#id_email').val(),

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



            if (data['Status'] == 'Success'){






                this.resetForm();

                $(this.formMessagesTarget).append(`<div class="col-12" id="success-message">
                                   <div class="alert alert-success" role="alert">
                                        ${data['message']}
                                    </div>
                                </div>`);
                setTimeout(() => $(this.formMessagesTarget).empty(), 1000)








                this.getAttendees();






            }
            else if (data['Status'] == 'Error Fields'){
                console.log(data['message'])


                const errorFields = data['message']
                if (errorFields && errorFields['cop_id']){

                    $(this.copiderrorsTarget).empty();



                    errorFields['cop_id'].forEach((data, i) => {
                        $(this.copiderrorsTarget).append(`<li style="color:red">${data['message']}</li>`)
                    });
                    setTimeout(()=>  $(this.copiderrorsTarget).empty() ,1000)
                }


                if (errorFields && errorFields['first_name']){
                    $(this.firstnameerrorsTarget).empty()


                    errorFields['first_name'].forEach((data, i) => {
                        $(this.firstnameerrorsTarget).append(`<li style="color:red">${data['message']}</li>`)
                    });
                    setTimeout(()=>  $(this.firstnameerrorsTarget).empty() ,1000)
                }


                if (errorFields && errorFields['middle_name']){
                     $(this.middlenameerrorsTarget).empty()
                    errorFields['middle_name'].forEach((data, i) => {
                        $(this.middlenameerrorsTarget).append(`<li style="color:red">${data['message']}</li>`)
                    });
                    setTimeout(()=>  $(this.middlenameerrorsTarget).empty() ,1000)
                }


                if (errorFields && errorFields['last_name']){
                    $(this.lastnameerrorsTarget).empty()
                    errorFields['last_name'].forEach((data, i) => {
                        $(this.lastnameerrorsTarget).append(`<li style="color:red">${data['message']}</li>`)
                    });
                    setTimeout(()=>  $(this.lastnameerrorsTarget).empty() ,1000)
                }
            }
            else if (data['Status'] == 'Error'){




                 $(this.formMessagesTarget).append(`<div class="col-12" id="success-message">
                                   <div class="alert alert-danger" role="alert">
                                        ${data['message']}
                                    </div>
                                </div>`);
                setTimeout(() => $("#success-message").fadeOut(), 1000)



            }



        }
        catch(error){
            console.log(error)



        }





    }







    async deleteAttendee(e){

        e.preventDefault()
        const id = e.currentTarget.dataset.id;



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

        return response.json();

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

                // Display expiration period
                const expiresAt = data['expires_at'];
                if (this.hasExpiresAtTarget) {

                    if (expiresAt) {

                        this.expiresAtTarget.textContent = expiresAt;

                        this.inviteExpiryTarget.classList.remove('d-none');

                    } else {

                        this.expiresAtTarget.textContent = 'Never';

                    }

                }

            }

            else{

                this.inviteLinkTarget.placeholder = data['message'] || 'Invite link unavailable';

            }

        }catch(error){

            console.log(error)

            // Emmanuel Callado 2026-10-30: was silent; a server error (non-JSON response) left the box blank with no hint
            this.inviteLinkTarget.placeholder = 'Could not load your link. Please refresh the page.';

        }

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





    async regenerateInviteLink(e){

        e.preventDefault();

        if (!confirm('Generate a new link? The current link will stop working.')) return;

        try{

            const data = await this._request(this.regenerateUrlValue, 'POST');

            if (data['Status'] == 'Success'){

                this.inviteLinkTarget.value = data['url'];

                this._flashInviteMessage('New link ready');

            }

        }catch(error){

            console.log(error)

        }

    }





    async loadClaims(){

        try{

            const data = await this._request(this.claimsUrlValue);

            if (data['Status'] != 'Success') return;
            const claims = data['data_entries'];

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

                                <a href="tel:${this._escape(claim.mobile)}">${this._escape(claim.mobile)}</a> &middot;

                                <a href="mailto:${this._escape(claim.email)}">${this._escape(claim.email)}</a>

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





    async approveAll(e){

        e.preventDefault();

        const count = this.claimsListTarget.children.length;

        if (!confirm(`Approve all ${count} pending invitees?`)) return;

        const button = e.currentTarget;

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







    async reviewClaim(e){

        e.preventDefault();

        const button = e.currentTarget;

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
                                {data: 'id',
                                render:(data) => `<a class="btn btn-danger" data-id=${data} data-action="click->attendees#deleteAttendee" href="#">Delete</a>`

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

                                        <div class="d-flex gap-2 mt-3">
                                            <!--<button class="btn btn-sm btn-outline-primary flex-grow-1"
                                                    data-action="click->attendees#edit" data-id="${person.id}">
                                                <i class="bi bi-pencil"></i> Edit
                                            </button>-->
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

// --- Invite Link Controller (async regeneration with optimistic UI) ---
Stimulus.register("invite-link", class extends Controller {
    static targets = ["urlInput", "regenerateBtn", "status", "expiresAt", "inviteExpiry"]

    static values = {
        inviteUrl: String,
        regenerateUrl: String,
    }

    connect() {
        this._pollTimer = null
    }

    disconnect() {
        if (this._pollTimer) clearTimeout(this._pollTimer)
    }

    _getCSRFToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || ''
    }

    async regenerate(e) {
        e.preventDefault()
        if (!confirm('Generate a new link? The current link will stop working.')) return

        this.regenerateBtnTarget.disabled = true
        this.statusTarget.textContent = 'Generating...'
        this.statusTarget.className = 'text-muted small'

        try {
            const response = await fetch(this.regenerateUrlValue, {
                method: 'POST',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': this._getCSRFToken(),
                }
            })
            const data = await response.json()

            if (data.Status === 'Success' || data.status === 'success') {
                // Optimistic UI update — instant
                this.urlInputTarget.value = data.url

                if (data.pending) {
                    this.statusTarget.textContent = 'Link ready (syncing...)'
                    this.statusTarget.className = 'text-warning small'
                    this._pollUntilConfirmed(data.url)
                } else {
                    this.statusTarget.textContent = 'Link ready'
                    this.statusTarget.className = 'text-success small'
                    this._updateExpiryDisplay(data.expires_at)
                }
            } else {
                this.statusTarget.textContent = data.message || 'Failed to regenerate'
                this.statusTarget.className = 'text-danger small'
            }
        } catch (err) {
            this.statusTarget.textContent = 'Connection error — try again'
            this.statusTarget.className = 'text-danger small'
        } finally {
            this.regenerateBtnTarget.disabled = false
        }
    }

    async _pollUntilConfirmed(expectedUrl, attempts = 0) {
        if (attempts >= 15) {  // Max 15 seconds
            this.statusTarget.textContent = 'Sync delayed — refresh to verify'
            this.statusTarget.className = 'text-warning small'
            return
        }

        this._pollTimer = setTimeout(async () => {
            try {
                const response = await fetch(this.inviteUrlValue, {
                    headers: { 'X-Requested-With': 'XMLHttpRequest' }
                })
                const data = await response.json()
                if (data.Status === 'Success' && data.url === expectedUrl) {
                    this.statusTarget.textContent = 'Link confirmed'
                    this.statusTarget.className = 'text-success small'
                    this._updateExpiryDisplay(data.expires_at)
                } else {
                    this._pollUntilConfirmed(expectedUrl, attempts + 1)
                }
            } catch (err) {
                this._pollUntilConfirmed(expectedUrl, attempts + 1)
            }
        }, 1000)
    }

    _updateExpiryDisplay(expiresAt) {
        if (this.hasExpiresAtTarget) {
            if (expiresAt) {
                this.expiresAtTarget.textContent = expiresAt
                this.inviteExpiryTarget.classList.remove('d-none')
            } else {
                this.expiresAtTarget.textContent = 'Never'
                this.inviteExpiryTarget.classList.remove('d-none')
            }
        }
    }
})