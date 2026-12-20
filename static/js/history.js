import {Application, Controller} from'./stimulus.js'

const app = Application.start();

const $ = window.$;

const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character]));
const plainText = (value) => escapeHtml(value);
// Trip History cells. Arrival is the date with the time on a second line; a voucher shows its code once released.
const arrivalCell = (booking) => booking.arrival_date ? `${escapeHtml(booking.arrival_date)}<br>${escapeHtml(booking.arrival_time)}` : escapeHtml(booking.date_time_arrived || '');
const voucherCell = (voucherCode) => voucherCode ? `<span class="badge bg-success-subtle text-success-emphasis border font-monospace">${escapeHtml(voucherCode)}</span>` : '<span class="badge bg-warning-subtle text-warning-emphasis border">Unreleased</span>';
const viewButton = (confirmationUrl) => `<a href="${escapeHtml(confirmationUrl)}" class="btn btn-sm btn-outline-success">View</a>`;
const pesoAmount = (amount) => Number(amount || 0).toLocaleString('en-PH', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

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
                                // Sorting uses the full date and time, not the text shown
                                { data: 'arrival_date', render: (arrivalDate, type, booking) => (type === 'sort' || type === 'type' ? booking.arrival_sort_key : arrivalCell(booking)) },
                                { data: 'origin', render: plainText },
                                { data: 'service_schedule', render: plainText },
                                { data: 'voucher_code', render: voucherCell },
                                { data: 'confirmation_url', orderable: false, searchable: false, render: viewButton },
                            ]
                        })

                    if (data['data_entries'] && data['data_entries'].length > 0){

                        data['data_entries'].forEach(booking => {
                            const cardHtml = `
                                <div class="card mb-3 shadow-sm">
                                    <div class="card-body p-3">
                                        <div class="text-muted small">Arrival Time</div>
                                        <div class="fw-bold fs-5 mb-2">${arrivalCell(booking)}</div>
                                        <div class="d-flex justify-content-between border-top py-2"><span class="text-muted">Origin</span><span class="fw-semibold text-end">${escapeHtml(booking.origin || 'N/A')}</span></div>
                                        <div class="d-flex justify-content-between border-top py-2"><span class="text-muted">Service Schedule</span><span class="fw-semibold text-end">${escapeHtml(booking.service_schedule || 'N/A')}</span></div>
                                        <div class="d-flex justify-content-between align-items-center border-top py-2"><span class="text-muted">Voucher</span>${voucherCell(booking.voucher_code)}</div>
                                        <a href="${escapeHtml(booking.confirmation_url)}" class="btn btn-outline-success w-100 mt-2">View</a>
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
            else if (data['status'] == 'error') {

            }

        }catch(error){

            console.log(error)
        }
    }
}

app.register('history', BookingHistory)
