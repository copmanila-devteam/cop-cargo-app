import {Application, Controller} from'./stimulus.js'

const app = Application.start();

const $ = window.$;

const STATUS_COLORS = { pending: '#d97706', approved: '#2563eb', released: '#059669', rejected: '#dc2626' };
const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character]));
const plainText = (value) => escapeHtml(value);
const pesoAmount = (amount) => Number(amount || 0).toLocaleString('en-PH', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const statusBadge = (booking) => `<span class="badge" style="background:${STATUS_COLORS[booking.status] || '#64748b'}; white-space: normal; text-align: left;">${escapeHtml(booking.status_label)}</span>`;
const approversText = (booking) => `Campus Pastor: ${booking.pastor_approver || 'Pending'} | Cashier: ${booking.cashier_released ? 'Released' : 'Pending'}`;
const approversHtml = (booking) => `Campus Pastor: <b>${escapeHtml(booking.pastor_approver || 'Pending')}</b><br>Cashier: <b>${booking.cashier_released ? 'Released' : 'Pending'}</b>`;
const voucherHtml = (code) => code ? `<span class="badge bg-success">${escapeHtml(code)}</span>` : '<span class="text-muted">Not yet available</span>';

class BookingHistory extends Controller{

    static targets = ["table", 'mobileContainer',
        "tableContainer",
    ]
    static values = {

        entriesUrl: String,
    }

    connect(){

        this.getHistoryData()

    }

    async getHistoryData(){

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

            if (data['status'] == 'success'){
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
                            order: [],
                            // The whole row opens the trip's confirmation
                            createdRow: (row, booking) => {
                                row.style.cursor = 'pointer';
                                row.title = 'View trip confirmation';
                                row.addEventListener('click', clickEvent => { if (!clickEvent.target.closest('a')) window.location.href = booking.confirmation_url; });
                            },
                            columns: [
                                { data: 'reference', render: (reference, type, booking) => type === 'display' ? `<a href="${escapeHtml(booking.confirmation_url)}" class="fw-bold">${escapeHtml(reference)}</a>` : reference },
                                { data: 'status_label', render: (label, type, booking) => type === 'display' ? statusBadge(booking) : label },
                                { data: 'pastor_approver', render: (name, type, booking) => type === 'display' ? approversHtml(booking) : approversText(booking) },
                                { data: 'voucher_code', render: (code, type) => type === 'display' ? voucherHtml(code) : code },
                                { data: 'origin', render: plainText },
                                { data: 'destination', render: plainText },
                                { data: 'date_time_arrived', render: plainText },
                                { data: 'service_schedule', render: plainText },
                                { data: 'vehicle', render: plainText },
                                { data: 'plate_number', render: plainText },
                                { data: 'subsidy_amount', render: amount => pesoAmount(amount) },
                                { data: 'amount_released', render: amount => pesoAmount(amount) },
                            ]
                        })

                    if (data['data_entries'] && data['data_entries'].length > 0){

                        data['data_entries'].forEach(booking => {
                            const cardHtml = `
                                <a href="${escapeHtml(booking.confirmation_url)}" class="card mb-3 shadow-sm border-start border-4 text-decoration-none text-reset" style="border-color: ${STATUS_COLORS[booking.status] || '#64748b'} !important;">
                                    <div class="card-body p-3">
                                        <div class="d-flex justify-content-between align-items-center mb-2 gap-2 flex-wrap">
                                            <span class="badge bg-light text-dark border">Ref. No. ${escapeHtml(booking.reference)}</span>
                                            ${statusBadge(booking)}
                                        </div>
                                        <h6 class="mb-1 fw-bold">${escapeHtml(booking.service_schedule)}</h6>
                                        <p class="text-muted small mb-0">${approversHtml(booking)}</p>
                                        <p class="text-muted small mb-0">Voucher: ${voucherHtml(booking.voucher_code)}</p>
                                        <p class="text-muted small mb-0">Plate Number: ${escapeHtml(booking.plate_number || 'N/A')}</p>
                                        <p class="text-muted small mb-0">Vehicle: ${escapeHtml(booking.vehicle || 'N/A')}</p>
                                        <p class="text-muted small mb-0">Origin: ${escapeHtml(booking.origin || 'N/A')}</p>
                                        <p class="text-muted small mb-0">Destination: ${escapeHtml(booking.destination || 'N/A')}</p>
                                        <p class="text-muted small mb-0">Time Arrived: ${escapeHtml(booking.date_time_arrived || 'N/A')}</p>
                                        <p class="text-muted small mb-0">Subsidy Amount: ${pesoAmount(booking.subsidy_amount)}</p>
                                        <p class="text-muted small mb-0">Amount Released: ${pesoAmount(booking.amount_released)}</p>
                                    </a>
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
            else if (data['status'] == 'error') {

            }

        }catch(error){

            console.log(error)
        }
    }
}

app.register('history', BookingHistory)
