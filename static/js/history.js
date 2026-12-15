import {Application, Controller} from'./stimulus.js'

const app = Application.start();

const $ = window.$;

const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character]));
const plainText = (value) => escapeHtml(value);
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
                                <a href="${escapeHtml(booking.confirmation_url)}" class="card mb-3 shadow-sm border-start border-success border-4 text-decoration-none text-reset">
                                    <div class="card-body p-3">
                                        <div class="d-flex justify-content-between align-items-center mb-2">
                                            <span class="badge bg-light text-dark border">Plate Number: ${escapeHtml(booking.plate_number || 'N/A')}</span>
                                        </div>
                                        <h6 class="mb-1 fw-bold">${escapeHtml(booking.service_schedule)}</h6>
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
