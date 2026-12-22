import json
import math
import uuid
import threading
from bson import ObjectId
from datetime import datetime
from django.http import JsonResponse
from pymongo import MongoClient
from django.views.generic import TemplateView
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse
from pymongo.errors import ConnectionFailure, OperationFailure
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from datetime import datetime, timedelta, date
from ops_reports.server_settings import setting_value
from .forms import InviteClaimForm, CashierEntryForm, PassengerForm, ReportFilterForm, ReportDateRangeFilterForm, area_priority, campus_is
from .models import LeaderInvite, InviteClaim, Cashier, Attendees, Matrix, ServiceSchedule, CashierImage, Voucher, CargoDetails, LeadersAttendees, Campus, Event
from Account.auth import Usertype
from .release_notes_data import RELEASES
from .voucher_visibility import visible_voucher_code
from .calendar_weeks import calendar_week_range, export_period_title, week_number_from_name
from .access import access_denied_page, may_open_role_page, wrong_role_response
from Account.models import UserType
from django.contrib.auth.decorators import login_required
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction # Required to fix your error
from django.core.cache import cache
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone
from decimal import Decimal
from django.db.models import Count, Q, F
from django.db.models.functions import Lower
from django.utils.decorators import method_decorator
from django.utils import timezone as django_timezone
from django.http import HttpResponse
from django.core.exceptions import MultipleObjectsReturned
from datetime import date
import calendar
from .helpers import get_image_hash
from openpyxl.worksheet.table import Table, TableStyleInfo
import openpyxl
import secrets
from .remarks_views import REMARK_EXPORT_HEADERS, get_role_remarks, latest_role_remarks_for, remark_export_cells
from .remarks_views import latest_account_decisions, read_decision_remark, record_account_decision, save_decision_remark
from ops_reports.permissions import has_permission
from .utils import schedules_for_campus, event_for_campus, days_until, WEEKDAY_CODES
import logging

logger = logging.getLogger(__name__)

# Characters that could end a <script> block or start an HTML entity, written as JSON unicode escapes.
SCRIPT_TAG_UNSAFE_CHARACTERS = {'<': '\\u003c', '>': '\\u003e', '&': '\\u0026', '\u2028': '\\u2028', '\u2029': '\\u2029'}


def json_for_script_tag(value):
    """JSON that is safe inside <script type="application/json">: a name like '</script>' cannot break out of the tag."""
    serialized = json.dumps(value, cls=DjangoJSONEncoder)
    for unsafe_character, escaped in SCRIPT_TAG_UNSAFE_CHARACTERS.items():
        serialized = serialized.replace(unsafe_character, escaped)
    return serialized



def page_404_view(request, exception):

    return render(request, 'error_pages/404_page.html', status=404)


def page_500_view(request):

    return render(request, 'error_pages/500_page.html', status=500)


def page_503_view(request):

    return render(request, 'error_pages/503_page.html', status=503)


@login_required(login_url='login-cargo')
def report_issue_page(request):
    """Leaders report a problem inside CarGO (it reaches the System Admin). Every other role goes to the IT request form."""
    if request.user.type != 'LE':
        return redirect(setting_value("IT_REQUEST_FORM_URL"))
    from ops_reports.issues_views import REPORT_CATEGORIES

    return render(request, 'report_issue.html', {'categories': REPORT_CATEGORIES})


def release_notes(request):
    """Display release notes / changelog for the application."""
    from django.utils import timezone
    from datetime import date

    # Hardcoded release notes for now - could be moved to a model or markdown file later
    releases = RELEASES

    context = {
        'releases': releases,
        'current_date': timezone.now().date(),
    }
    return render(request, 'release_notes.html', context)


def special_event_label(event):
    """The event's name with "Special Event: " in front, unless it already starts that way."""
    return event.name if event.name.lower().startswith('special event') else f"Special Event: {event.name}"


@login_required
def get_schedules(request):
    try:
        campus_id = int(request.GET.get('campus_id'))
    except (TypeError, ValueError):
        return JsonResponse([], safe=False)

    # Chronological from today: today's schedules first, then the next days', each by time.
    today = timezone.localdate()
    schedules = sorted(
        schedules_for_campus(campus_id),
        key=lambda schedule: (days_until(schedule.days, today), schedule.time),
    )

    # 1.24.35: each schedule is labelled with the Event running on the date it next falls on, so an event later this
    # week (e.g. a Thursday service seen on Monday) shows before its day. Before, only an event running today was shown.
    data = []
    for schedule in schedules:
        next_service_day = today + timedelta(days=days_until(schedule.days, today))
        event = event_for_campus(campus_id, next_service_day)
        data.append({
            'id': schedule.id,
            'name': f"{special_event_label(event)} | {schedule}" if event else str(schedule),
            'is_special': bool(event),
            'date': next_service_day.isoformat(),
        })

    return JsonResponse(data, safe=False)


def filter_by_service_type(queryset, request):
    """Reporting filter for approvers: ?service_type=special|regular and/or ?event=<event id>"""
    service_type = request.GET.get('service_type')
    if service_type == 'special':
        queryset = queryset.filter(event__isnull=False)
    elif service_type == 'regular':
        queryset = queryset.filter(event__isnull=True)

    event_id = request.GET.get('event')
    if event_id and event_id.isdigit():
        queryset = queryset.filter(event_id=int(event_id))

    return queryset


def service_event_options():
    """Events for the approvers' Regular / Special Event filter: dated events or ones with submitted trips"""
    # 'event' is the reverse name of Cashier.event
    return list(
        Event.objects.filter(Q(start_date__isnull=False) | Q(event__isnull=False))
        .distinct()
        .order_by(F('start_date').desc(nulls_last=True), 'name')
        .values('id', 'name')
    )


def booking_history_row(booking, voucher_code):
    """One Trip History line for the leader: the trip, where it stands, who approved it and its voucher."""
    pastor_approved = booking.approved_by_id is not None
    released = pastor_approved and booking.completed
    if booking.rejected:
        status, status_label = 'rejected', 'Rejected'
    elif released:
        status, status_label = 'released', 'Released by the cashier'
    elif pastor_approved:
        status, status_label = 'approved', 'Approved by the Campus Pastor, for release at the cashier'
    else:
        status, status_label = 'pending', 'Waiting for Campus Pastor approval'
    pastor_name = (booking.approved_by.get_full_name() or str(booking.approved_by)) if pastor_approved else ''
    local_arrival = booking.time_arrived.astimezone() if booking.time_arrived else None
    return {
        'reference': booking.pk,
        'confirmation_url': reverse('trip-confirmation', args=[booking.pk]),
        'origin': booking.start_location.name if booking.start_location else '',
        'destination': booking.campus.name if booking.campus else '',
        'service_schedule': str(booking.service_schedule) if booking.service_schedule else '',
        'vehicle': booking.vehicle.name if booking.vehicle else '',
        'plate_number': booking.plate_num,
        'date_time_arrived': booking.time_arrived.astimezone().strftime('%B %d, %Y %I:%M:%S %p') if booking.time_arrived else '',
        # Trip History shows the arrival on two lines: the date, then the time
        'arrival_date': local_arrival.strftime('%b %d, %Y') if local_arrival else '',
        'arrival_time': local_arrival.strftime('%I:%M %p').lstrip('0') if local_arrival else '',
        'arrival_sort_key': local_arrival.strftime('%Y-%m-%dT%H:%M:%S') if local_arrival else '',
        'subsidy_amount': float(booking.subsidy_amount),
        'amount_released': float(booking.amount_released),
        'status': status,
        'status_label': status_label,
        'pastor_approver': pastor_name,
        'cashier_released': released,
        # The voucher is shown only once both the Campus Pastor and the cashier have approved the trip
        'voucher_code': voucher_code if released and voucher_code else '',
    }


TRIP_STATUS_COLORS = {'pending': '#d97706', 'approved': '#2563eb', 'released': '#059669', 'rejected': '#dc2626'}


@login_required(login_url='login-cargo')
@require_GET
def trip_confirmation(request, trip_id):
    """The confirmation of one of the leader's own trips, opened from Trip History."""
    booking = get_object_or_404(
        Cashier.objects.select_related('start_location', 'campus', 'vehicle', 'service_schedule', 'approved_by', 'leader'),
        pk=trip_id, leader=request.user)
    voucher = Voucher.objects.filter(cashier=booking).first()
    trip = booking_history_row(booking, voucher.voucher_code if voucher else None)
    summary = saved_trip_summary(booking, CargoDetails.objects.filter(cashier=booking).count(), CashierImage.objects.filter(cashier=booking).count())
    rows = [
        ('Reference no.', summary['reference']),
        ('Group leader', summary['leader']),
        ('Origin', summary['origin']),
        ('Campus', summary['campus']),
        ('Service schedule', summary['schedule']),
        ('Vehicle', summary['vehicle']),
        ('Plate number', summary['plate_number']),
        ('CarGO members', summary['member_count']),
        ('Photos attached', summary['photo_count']),
        ('Rental rate', f"P {summary['rental_rate']}"),
        ('Remarks', summary['remarks']),
        ('Campus Pastor', trip['pastor_approver'] or 'Pending'),
        ('Cashier', 'Released' if trip['cashier_released'] else 'Pending'),
        ('Voucher', trip['voucher_code'] or 'Not yet available'),
    ]
    return render(request, 'trip_confirmation.html', {
        'trip': trip, 'summary': summary, 'rows': rows, 'status_color': TRIP_STATUS_COLORS[trip['status']]})


class BookingHistoryView(LoginRequiredMixin, TemplateView):

    template_name = 'booking_history.html'

    login_url ='login-cargo'


    def dispatch(self, request, *args, **kwargs):

        user = self.request.user


        if user.is_authenticated:

            if user.type != 'LE':

                return wrong_role_response(self.request)

        else:

            return render(request, 'error_pages/404_page.html')


        return super().dispatch(request, *args, **kwargs)


    def get(self, request, *args, **kwargs):

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':

            try:

                user = self.request.user

                # Every trip of the leader is listed, with where it stands, so a new booking shows up right away
                bookings = list(Cashier.objects.filter(leader=user)
                                .select_related('start_location', 'campus', 'vehicle', 'service_schedule', 'approved_by')
                                .order_by('-time_arrived'))
                voucher_codes = dict(Voucher.objects.filter(cashier__in=bookings).values_list('cashier_id', 'voucher_code'))
                booking_data = [booking_history_row(booking, voucher_codes.get(booking.pk)) for booking in bookings]

                return JsonResponse({'status':'success','data_entries':booking_data})

            except Exception as error:

                return JsonResponse({'status':'error', 'message':str(error)})

        else:

            return render(request, self.template_name)


class AttendeeView(LoginRequiredMixin, TemplateView):
    template_name='attendees.html'
    login_url = 'login-cargo'

    def dispatch(self, request, *args, **kwargs):

        user = self.request.user

        if user.is_authenticated:
            if user.type != 'LE':
                return wrong_role_response(self.request)
            # Emmanuel Callado: Invite link is only available for approved (active) leaders
            if not user.is_active_leader:
                return render(request, 'error_pages/404_page.html')

        else:
            return render(request, 'error_pages/404_page.html')


        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            try:
                user = self.request.user
                data_items = LeadersAttendees.objects.filter(leader=user)
                attendees = [
                    {   'id': item.attendee.id,
                        'cop_id':item.attendee.cop_id if item.attendee.cop_id is not None else 'N/A',
                        'first_name': item.attendee.first_name,
                        'middle_name': item.attendee.middle_name,
                        'last_name': item.attendee.last_name,
                        'mobile': item.attendee.mobile,
                        'email': item.attendee.email,
                    }
                for item in data_items
                ]
                return JsonResponse({'Status':'Success','data_entries':attendees})
            except Exception as error:
                return JsonResponse({'Status':'Error','message':str(error)})
        else:
            form = PassengerForm()
            return render(request, self.template_name, {'form': form})

    def patch(self, request, *args, **kwargs):
        """1.24.51: change the mobile number and email of one of this leader's own members."""
        from .forms import MemberContactForm
        link = LeadersAttendees.objects.filter(attendee_id=self.kwargs.get('id'), leader=request.user).select_related('attendee').first()
        if link is None:
            return JsonResponse({'Status': 'Error', 'message': 'Member not found.'}, status=404)
        try:
            contact_details = json.loads(request.body or b'{}')
        except ValueError:
            contact_details = None
        if not isinstance(contact_details, dict):
            return JsonResponse({'Status': 'Error', 'message': 'The details could not be read. Try again.'}, status=400)
        form = MemberContactForm({'mobile': str(contact_details.get('mobile') or ''), 'email': str(contact_details.get('email') or '')})
        if not form.is_valid():
            first_problem = next(iter(form.errors.values()))[0]
            return JsonResponse({'Status': 'Error', 'message': first_problem}, status=400)
        member = link.attendee
        changed_fields = [field_name for field_name in ('mobile', 'email') if getattr(member, field_name) != form.cleaned_data[field_name]]
        if changed_fields:
            member.mobile, member.email = form.cleaned_data['mobile'], form.cleaned_data['email']
            member.save(update_fields=['mobile', 'email'])
            # The audit log says which details changed, never the number or the address itself
            from ops_reports.audit import record_audit
            record_audit('update_member_contact', 'Attendees', member.pk, None, {'member': str(member), 'changed': changed_fields}, actor=request.user)
        return JsonResponse({'Status': 'Success', 'message': 'Saved.', 'mobile': member.mobile, 'email': member.email})

    def delete(self, request, *args, **kwargs):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            try:
                id = int(self.kwargs.get('id'))
                # Emmanuel Callado 2026-10-30: only remove the member from THIS leader's list. It used to delete the
                # Attendees row for any id, so one leader could delete another leader's member.
                links = LeadersAttendees.objects.filter(attendee_id=id, leader=request.user)
                if not links.exists():
                    return JsonResponse({'Status': 'Error', 'message': 'Member not found.'})
                attendee = links.first().attendee
                links.delete()
                # Nobody else lists them, so free the unique COP ID like the old delete did
                if not attendee.leaders_attendees.exists():
                    attendee.delete()
                return JsonResponse({'Status': 'Success', 'message':"Deleted successful"})

            except Exception as error:
                print(error)
                return JsonResponse({'Status':'Error', 'message':str(error)})
        else:
            form = PassengerForm()
            return render(request, self.template_name, {'form': form})

    def post(self, request, *args, **kwargs):

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            data = json.loads(request.body)

            post_data = {
                'cop_id':int(data.get('cop_id').strip()) if data.get('cop_id').strip() != '' else None,
                'first_name': data.get('first_name').strip(),
                'middle_name':data.get('middle_name').strip(),
                'last_name':data.get('last_name').strip(),
                'mobile': (data.get('mobile') or '').strip(),
                'email': (data.get('email') or '').strip(),
            }


            form = PassengerForm(post_data)
            if form.is_valid():
                try:
                    cop_id = form.cleaned_data.get('cop_id')
                    first_name = form.cleaned_data.get('first_name')
                    middle_name = form.cleaned_data.get('middle_name')
                    last_name = form.cleaned_data.get('last_name')

                    new_entry = Attendees(cop_id=cop_id, first_name=first_name, middle_name=middle_name, last_name=last_name,
                                          mobile=form.cleaned_data.get('mobile') or '', email=form.cleaned_data.get('email') or '')
                    new_entry.save()

                    if LeadersAttendees.objects.filter(leader=self.request.user,attendee__first_name=new_entry.first_name, attendee__middle_name=new_entry.middle_name,attendee__last_name=new_entry.last_name).exists():
                        return JsonResponse({'Status':'Error', 'message':f'You already added {new_entry.first_name} {new_entry.last_name}'})

                    data_entry = LeadersAttendees(leader=self.request.user,attendee=new_entry)
                    data_entry.save()
                    return JsonResponse({'Status':'Success', 'message':f"{first_name} {last_name} is successfully added"})
                except Exception as error:
                    print(error)
                    return JsonResponse({'Status':'Error', 'message':str(error)})
            else:
                return JsonResponse({'Status':'Error Fields', 'message':form.errors.get_json_data()})
        else:
            form = PassengerForm()
            return render(request, self.template_name, {'form': form})


# Emmanuel Callado 2026-10-30: ---- Go Group invite link ----
# Flow: leader shares /invite/<uuid>/ -> invitee fills the public form -> saved as a PENDING InviteClaim ->
# leader approves it on the Attendees page -> Attendees + LeadersAttendees are created. CargoView is untouched
# because it already books from the leader's LeadersAttendees roster.
MAX_PENDING_CLAIMS_PER_INVITE = 100
MAX_SUBMITS_PER_INVITE_PER_HOUR = 30
CONTINUE_TOKEN_TTL_SECONDS = 1800  # 30 minutes
# 1.24.20: one sign-up may carry other people (family, friends). They share the mobile number and email of the person signing up.
MAX_EXTRA_PEOPLE_PER_SIGN_UP = 9
EXTRA_PEOPLE_UNREADABLE = 'The other people could not be read. Add them again.'


def extra_people_forms(request, invite, main_form):
    """
    A checked form for each other person sent with a sign-up: (forms, error text, person to outline).
    Each one passes the same checks as a single sign-up (names, COP ID, already waiting, already a member).
    One problem refuses the whole sign-up, so nobody is saved half-way.
    """
    try:
        people = json.loads(request.POST.get('extra_people') or '[]')
    except ValueError:
        return [], EXTRA_PEOPLE_UNREADABLE, None
    if not isinstance(people, list) or any(not isinstance(person, dict) for person in people):
        return [], EXTRA_PEOPLE_UNREADABLE, None
    if len(people) > MAX_EXTRA_PEOPLE_PER_SIGN_UP:
        return [], f'You can add at most {MAX_EXTRA_PEOPLE_PER_SIGN_UP} other people at a time. Send the rest in a second sign-up.', None
    main_person = main_form.cleaned_data

    def name_key(details):
        return tuple(str(details.get(part) or '').strip().lower() for part in ('first_name', 'middle_name', 'last_name'))

    names_seen = {name_key(main_person)}
    cop_ids_seen = {main_person.get('cop_id')} - {None}
    checked_forms = []
    for position, person in enumerate(people, start=2):
        person_form = InviteClaimForm({
            'cop_id': str(person.get('cop_id') or '').strip(), 'first_name': str(person.get('first_name') or '').strip(),
            'middle_name': str(person.get('middle_name') or '').strip(), 'last_name': str(person.get('last_name') or '').strip(),
            'mobile': str(person.get('mobile') or '').strip(), 'email': str(person.get('email') or '').strip(),
        }, invite=invite)
        if not person_form.is_valid():
            field_name, messages = next(iter(person_form.errors.items()))
            field_label = f'{person_form.fields[field_name].label}: ' if field_name in person_form.fields else ''
            invalid_fields = [field_name] if field_name in person_form.fields else person_form.fields_to_highlight
            return [], f'Person {position}: {field_label}{messages[0]}', {'position': position, 'fields': invalid_fields}
        cop_id = person_form.cleaned_data.get('cop_id')
        if name_key(person_form.cleaned_data) in names_seen or (cop_id is not None and cop_id in cop_ids_seen):
            return [], f'Person {position}: this person is listed twice.', {'position': position, 'fields': ['first_name', 'last_name']}
        names_seen.add(name_key(person_form.cleaned_data))
        if cop_id is not None:
            cop_ids_seen.add(cop_id)
        checked_forms.append(person_form)
    waiting = invite.claims.filter(status=InviteClaim.Status.PENDING).count()
    if waiting + 1 + len(checked_forms) > MAX_PENDING_CLAIMS_PER_INVITE:
        return [], 'This group has too many sign-ups waiting. Ask your leader to confirm them first, or add fewer people.', None
    return checked_forms, '', None


def outline_invalid_fields(form):
    """Red border on every field of the sign-up that needs fixing."""
    for field_name in [*form.errors, *form.fields_to_highlight]:
        if field_name in form.fields:
            attributes = form.fields[field_name].widget.attrs
            if 'is-invalid' not in attributes.get('class', ''):
                attributes['class'] = f"{attributes.get('class', '')} is-invalid".strip()


OTHER_CAMPUS_REFUSAL = 'This record belongs to another campus.'
ALL_CAMPUS_ROLES = ('ACNT', 'ADMIN', 'MGMT')
MAIN_CAMPUS_NAMES = ('Campus Main', 'Main Campus')  # both spellings are in use


def may_act_on_campus(user, campus_id):
    """1.24.76: the same campus limits as the lists. A Campus Pastor is always limited to their own campus."""
    if user.is_superuser or user.type in ALL_CAMPUS_ROLES:
        return True
    if user.type != 'PTR' and user.campus is not None and user.campus.name in MAIN_CAMPUS_NAMES:
        return True
    return campus_id is not None and campus_id == user.campus_id


def _is_active_leader(user):
    return user.is_authenticated and user.type == 'LE' and user.is_active_leader


def _get_client_ip(request):
    """Extract client IP, handling proxies."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '')


def invite_view(request, token):
    """Public page behind a leader's invite link. No login: it only stores a pending claim for the leader to review."""
    # An unknown token (e.g. the leader regenerated the link) gets the same friendly page as an expired one
    invite = LeaderInvite.objects.select_related('leader').filter(token=token).first()
    if invite is None or not invite.is_valid():
        return render(request, 'invite/invite_expired.html', status=410)

    context = {'leader': invite.leader}

    # "Add another person" uses a one-time continue token (not session keyed by invite.pk)
    # This prevents PII leakage when multiple people use the same link on a shared device.
    continue_token = request.GET.get('continue')
    initial = {}
    if continue_token:
        token_key = f'invite-continue:{continue_token}'
        stored = cache.get(token_key)
        if stored:
            initial = stored
            # One-time use: delete after reading
            cache.delete(token_key)
    form = InviteClaimForm(request.POST or None, invite=invite, initial=initial)

    if request.method == 'POST':
        # Honeypot: people never see this field, bots fill it. Answer as if it worked and store nothing.
        # Check both form data and JSON body for API calls.
        honeypot = request.POST.get('website') or (request.content_type == 'application/json' and json.loads(request.body or '{}').get('website'))
        if honeypot:
            return render(request, 'invite/invite_done.html', context)

        # Throttled per invite link + client IP (behind proxy, visitors share IP)
        client_ip = _get_client_ip(request)
        throttle_key = f'invite-submits:{invite.pk}:{client_ip}'
        submits = cache.get(throttle_key, 0)
        pending_count = invite.claims.filter(status=InviteClaim.Status.PENDING).count()
        if submits >= MAX_SUBMITS_PER_INVITE_PER_HOUR or pending_count >= MAX_PENDING_CLAIMS_PER_INVITE:
            context.update({'form': form, 'throttled': True})
            return render(request, 'invite/invite_form.html', context, status=429)

        # 1.24.20: the people added on the same form are checked before anyone is saved
        extra_forms, extra_people_error, invalid_person = extra_people_forms(request, invite, form) if form.is_valid() else ([], '', None)
        if extra_people_error:
            form.add_error(None, extra_people_error)
            context['extra_people_json'] = request.POST.get('extra_people') or '[]'
            context['invalid_person'] = invalid_person
        elif form.is_valid():
            with transaction.atomic():
                claim = form.save(commit=False)
                claim.invite = invite
                claim.save()
                for extra_form in extra_forms:
                    extra_claim = extra_form.save(commit=False)
                    extra_claim.invite = invite
                    extra_claim.save()
            context['extra_count'] = len(extra_forms)
            cache.set(throttle_key, submits + 1, 3600)

            # Store contact info in a one-time continue token (cache, not session)
            continue_token = secrets.token_urlsafe(16)
            cache.set(
                f'invite-continue:{continue_token}',
                {'mobile': claim.mobile, 'email': claim.email},
                CONTINUE_TOKEN_TTL_SECONDS
            )
            # Redirect with continue token instead of ?another=1
            context['submitted_name'] = claim.full_name
            context['continue_url'] = f"{request.path}?continue={continue_token}"
            return render(request, 'invite/invite_done.html', context)

        # A refused sign-up keeps the people already typed and outlines what to fix
        context.setdefault('extra_people_json', request.POST.get('extra_people') or '[]')
        outline_invalid_fields(form)

    context['form'] = form
    return render(request, 'invite/invite_form.html', context)


@require_GET
def validate_continue_token(request, token):
    """Validate a continue token and return contact data (one-time use)."""
    continue_token = request.GET.get('continue')
    if not continue_token:
        return JsonResponse({'status': 'error', 'message': 'Missing continue token'}, status=400)
    token_key = f'invite-continue:{continue_token}'
    stored = cache.get(token_key)
    if not stored:
        return JsonResponse({'status': 'error', 'message': 'Invalid or expired token'}, status=404)
    # One-time use
    cache.delete(token_key)
    return JsonResponse({'status': 'success', 'data': stored})


@login_required
@require_GET
def my_invite_link(request):
    if not _is_active_leader(request.user):
        return JsonResponse({'Status': 'Error', 'message': 'Only approved leaders have an invite link.'}, status=403)
    try:
        # Get or create the invite with explicit defaults
        invite, created = LeaderInvite.objects.get_or_create(
            leader=request.user,
            defaults={
                'token': uuid.uuid4(),
                'is_active': True,
                'expires_at': None,
            }
        )
        if not created and not invite.is_valid():
            # Fix an existing but invalid invite
            invite.is_active = True
            invite.expires_at = None
            invite.save(update_fields=['is_active', 'expires_at'])
        expires_display = None
        if invite.expires_at:
            expires_display = invite.expires_at.strftime('%Y-%m-%d %H:%M')
        return JsonResponse({'Status': 'Success', 'url': request.build_absolute_uri(reverse('invite', args=[invite.token])), 'expires_at': expires_display})
    except Exception as error:
        logger.exception('Failed to generate invite link')
        return JsonResponse({'Status': 'Error', 'message': 'Could not generate invite link. Please try again.'}, status=500)


@login_required
@require_POST
def regenerate_invite(request):
    """Regenerate invite link asynchronously — returns immediately, swaps token in background."""
    if not _is_active_leader(request.user):
        return JsonResponse({'Status': 'Error', 'message': 'Only approved leaders have an invite link.'}, status=403)
    try:
        # Get or create the invite with explicit defaults
        invite, created = LeaderInvite.objects.get_or_create(
            leader=request.user,
            defaults={
                'token': uuid.uuid4(),
                'is_active': True,
                'expires_at': None,
            }
        )
        old_token = invite.token
        new_token = uuid.uuid4()
        new_url = request.build_absolute_uri(reverse('invite', args=[new_token]))

        if not created:
            # Background swap: don't block the response
            def swap_token():
                try:
                    with transaction.atomic():
                        invite.refresh_from_db()
                        # Only swap if no concurrent regeneration happened
                        if invite.token == old_token:
                            invite.token = new_token
                            invite.save(update_fields=['token'])
                            # Invalidate old token in cache (if any cached lookups exist)
                            cache.delete(f'invite-token:{old_token}')
                except Exception:
                    logger.exception('Async token swap failed for invite %s', invite.pk)

            threading.Thread(target=swap_token, daemon=True).start()
        else:
            # New invite — token already set, just ensure cache knows
            cache.set(f'invite-token:{new_token}', invite.pk, 86400)

        return JsonResponse({
            'Status': 'Success',
            'url': new_url,
            'pending': not created,  # True if background swap in progress
        })
    except Exception as error:
        logger.exception('Failed to regenerate invite link')
        return JsonResponse({'Status': 'Error', 'message': 'Could not regenerate invite link. Please try again.'}, status=500)


@login_required
@require_GET
def pending_claims(request):
    if not _is_active_leader(request.user):
        return JsonResponse({'Status': 'Error', 'message': 'Not allowed.'}, status=403)
    claims = InviteClaim.objects.filter(invite__leader=request.user, status=InviteClaim.Status.PENDING)
    return JsonResponse({'Status': 'Success', 'data_entries': [
        {
            'id': claim.id,
            'cop_id': claim.cop_id if claim.cop_id is not None else 'N/A',
            'full_name': claim.full_name,
            'mobile': claim.mobile,
            'email': claim.email,
        } for claim in claims
    ]})


def _approve_claim(leader, claim):
    """Turn one pending claim into Attendees + LeadersAttendees. Returns (ok, message); nothing is saved when ok is False."""
    # CargoView finds passengers by name, so a same-name member on the roster would break booking
    if LeadersAttendees.objects.filter(
            leader=leader,
            attendee__first_name=claim.first_name,
            attendee__middle_name=claim.middle_name,
            attendee__last_name=claim.last_name).exists():
        return False, f'{claim.full_name} is already one of your members.'

    # Same rule as PassengerForm: one COP ID belongs to one Attendees row, and that row to one leader
    attendee = Attendees.objects.filter(cop_id=claim.cop_id).first() if claim.cop_id is not None else None
    if attendee is not None and attendee.leaders_attendees.exclude(leader=leader).exists():
        return False, f'{claim.full_name}: COP ID {claim.cop_id} is already registered under another leader.'

    with transaction.atomic():
        if attendee is None:
            attendee = Attendees.objects.create(
                cop_id=claim.cop_id,
                first_name=claim.first_name,
                middle_name=claim.middle_name,
                last_name=claim.last_name,
                mobile=claim.mobile,
                email=claim.email,
            )
        if not LeadersAttendees.objects.filter(leader=leader, attendee=attendee).exists():
            LeadersAttendees.objects.create(leader=leader, attendee=attendee)
        claim.attendee = attendee
        claim.status = InviteClaim.Status.SELECTED
        claim.save(update_fields=['attendee', 'status'])

    return True, f'{claim.full_name} was added to your members.'


@login_required
@require_POST
def approve_claim(request, claim_id):
    if not _is_active_leader(request.user):
        return JsonResponse({'Status': 'Error', 'message': 'Not allowed.'}, status=403)
    # Scoped to this leader's own pending claims, so one leader can't act on another's
    claim = get_object_or_404(InviteClaim, pk=claim_id, invite__leader=request.user, status=InviteClaim.Status.PENDING)
    ok, message = _approve_claim(request.user, claim)
    return JsonResponse({'Status': 'Success' if ok else 'Error', 'message': message})


@login_required
@require_POST
def approve_all_claims(request):
    """Emmanuel Callado 2026-10-30: one click for a whole group. Claims that fail a check are skipped and reported."""
    if not _is_active_leader(request.user):
        return JsonResponse({'Status': 'Error', 'message': 'Not allowed.'}, status=403)
    approved, skipped = 0, []
    for claim in InviteClaim.objects.filter(invite__leader=request.user, status=InviteClaim.Status.PENDING):
        ok, message = _approve_claim(request.user, claim)
        if ok:
            approved += 1
        else:
            skipped.append(message)

    message = f'{approved} added to your members.'
    if skipped:
        message += f' {len(skipped)} skipped: ' + ' '.join(skipped)
    return JsonResponse({'Status': 'Error' if skipped and not approved else 'Success',
                         'message': message, 'approved': approved, 'skipped': len(skipped)})


@login_required
@require_POST
def decline_claim(request, claim_id):
    if not _is_active_leader(request.user):
        return JsonResponse({'Status': 'Error', 'message': 'Not allowed.'}, status=403)
    claim = get_object_or_404(InviteClaim, pk=claim_id, invite__leader=request.user, status=InviteClaim.Status.PENDING)
    claim.status = InviteClaim.Status.DECLINED
    claim.save(update_fields=['status'])
    return JsonResponse({'Status': 'Success', 'message': f'{claim.full_name} was declined.'})


def saved_trip_summary(cashier, member_count, photo_count):
    """Details shown on the "Trip saved" screen right after a booking is stored."""
    schedule = cashier.service_schedule
    schedule_label = f"{schedule.get_days_display()} {schedule.time.strftime('%I:%M %p')}" if schedule else ''
    return {
        'reference': cashier.pk,
        'saved_at': timezone.localtime(cashier.time_arrived).strftime('%b %d, %Y, %I:%M %p') if cashier.time_arrived else '',
        'leader': cashier.leader.get_full_name() or str(cashier.leader),
        'origin': str(cashier.start_location or ''),
        'campus': str(cashier.campus or ''),
        'schedule': schedule_label,
        'vehicle': str(cashier.vehicle or ''),
        'plate_number': cashier.plate_num,
        'member_count': member_count,
        'photo_count': photo_count,
        'rental_rate': f'{cashier.subsidy_amount:,.2f}',
        'remarks': cashier.remarks,
    }


class CargoView(LoginRequiredMixin, TemplateView):
    template_name = 'cargo_form.html'
    login_url = 'login-cargo'

    def dispatch(self, request, *args, **kwargs):
        user = self.request.user

        if user.is_authenticated:
            if user.type not in ['LE']:
                return wrong_role_response(self.request)

        else:
            return render(request, 'error_pages/404_page.html')

        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        # Fetch matrix data for dynamic price display
        matrix_data = list(Matrix.objects.select_related('city', 'campus', 'vehicle').values(
            'id', 'city_id', 'campus_id', 'vehicle_id', 'peso_price'
        ))

        # Get all attendees associated with this leader from LeadersAttendees
        leader_attendees = Attendees.objects.filter(
            leaders_attendees__leader=request.user
        ).distinct().values('id', 'first_name', 'middle_name', 'last_name', 'cop_id').order_by('first_name', 'last_name')

        context = {
            'form': CashierEntryForm(),
            'passenger_form': PassengerForm(),
            'matrix_prices_json': json_for_script_tag(matrix_data),
            'leader_attendees_json': json_for_script_tag(list(leader_attendees)),
        }
        return render(request, self.template_name, context)


    def post(self, request, *args, **kwargs):
        data_post = request.POST.copy()
        data_post['plate_num'] = ''.join(data_post['plate_num'].strip().split())

        form = CashierEntryForm(data_post, request.FILES)
        files = request.FILES.getlist('photos')
        passengers_raw = request.POST.get('passengers_data', '[]')

        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'

        try:
            passengers_data = json.loads(passengers_raw)

        except json.JSONDecodeError:
            passengers_data = []

        # Validation Logic
        if form.is_valid():
            if not passengers_data:
                error_msg = 'Please add at least one passenger.'
                if is_ajax: return JsonResponse({'status': 'error', 'message': error_msg}, status=400)
                messages.error(request, error_msg)

            elif not files:
                error_msg = 'Please upload at least one photo or receipt.'
                if is_ajax: return JsonResponse({'status': 'error', 'message': error_msg}, status=400)
                messages.error(request, error_msg)

            # The booking is dated today and the 15-minute rule is checked against today,
            # so the schedule must be today's, e.g. a Friday service can't be booked on Sunday
            elif form.cleaned_data['service_schedule'].days != WEEKDAY_CODES[date.today().weekday()]:
                schedule = form.cleaned_data['service_schedule']
                error_msg = f"The {schedule.get_days_display()} {schedule.time.strftime('%I:%M %p')} schedule can only be booked on {schedule.get_days_display()}. Please pick one of today's schedules."
                if is_ajax: return JsonResponse({'status': 'error', 'message': error_msg}, status=400)
                messages.error(request, error_msg)

            else:
                try:
                    with transaction.atomic():

                        cashier = form.save(commit=False)

                        cashier.leader = request.user
                        cashier.date = date.today()
                        # The Event running on this campus today, if any; regular services leave this empty
                        cashier.event = event_for_campus(cashier.campus_id, cashier.date)
                        now = timezone.now()
                        cashier.time_arrived = now

                        sched_time = cashier.service_schedule.time
                        scheduled_datetime = timezone.make_aware(
                            datetime.combine(cashier.date, sched_time)
                        )

                        grace_threshold = scheduled_datetime - timedelta(minutes=15)

                        try:
                            matrix_entry = Matrix.objects.get(
                                city=cashier.start_location,
                                campus=cashier.campus,
                                vehicle=cashier.vehicle
                            )
                            vehicle_price = Decimal(str(matrix_entry.peso_price))
                        except Matrix.DoesNotExist:
                            vehicle_price = Decimal('0.00')


                        try:
                            total_members = LeadersAttendees.objects.filter(leader=self.request.user).count()

                        except LeadersAttendees.DoesNotExist:
                            total_members = 0


                        now = now.replace(second=0, microsecond=0)

                        grace_threshold = grace_threshold.replace(second=0, microsecond=0)

                        if now > grace_threshold:
                            diff = now - grace_threshold
                            minutes_late = int(diff.total_seconds() // 60)
                            cashier.subsidy_amount = Decimal('0.00')
                            cashier.amount_released = Decimal('0.00')
                            status_note = f"(LATE - {minutes_late} mins)"
                        elif total_members < len(passengers_data):
                            cashier.subsidy_amount = vehicle_price
                            cashier.amount_released = vehicle_price * Decimal('0.30')
                            status_note = ""
                        else:
                            cashier.subsidy_amount = vehicle_price
                            cashier.amount_released = vehicle_price * Decimal('0.5')
                            status_note = ""

                        if status_note:
                            cashier.remarks = f"{status_note} {cashier.remarks}".strip()


                        data_cashier_images = []

                        for image in files:

                            img_hash = get_image_hash(image)


                            image.seek(0)

                            is_exists = CashierImage.objects.filter(hash=img_hash, cashier__leader=self.request.user).exists()

                            if is_exists:

                                return JsonResponse({'status': 'error','message':'Duplicate Entry. You already submitted this entry'}, status=400)

                            else:

                                data_cashier_images.append(CashierImage(cashier=cashier, image=image, hash=get_image_hash(image)))


                        # Process passengers - Create/Get Attendees and LeadersAttendees
                        cargo_details_to_create = []

                        for passenger in passengers_data:
                            cop_id_value = None if not passenger.get('cop_id') or passenger['cop_id'].strip() == '' else passenger['cop_id'].strip()


                            try:

                                leader_attendee = LeadersAttendees.objects.get(attendee__first_name=passenger['first_name'].strip(), attendee__middle_name=passenger['middle_name'].strip(), attendee__last_name=passenger['last_name'].strip(), leader=request.user
                                )
                            except MultipleObjectsReturned:
                                error_msg = f"{passenger['first_name'].strip()} {passenger['last_name'].strip()} has a duplicate"
                                return JsonResponse({'status':'error', 'message':error_msg}, status=400)


                            cargo_details_to_create.append(
                                CargoDetails(
                                    cashier=cashier,
                                    cargo=leader_attendee
                                )
                            )
                        cashier.save()

                        CashierImage.objects.bulk_create(data_cashier_images)
                        CargoDetails.objects.bulk_create(cargo_details_to_create)


                    success_msg = 'Record stored! ' + ('Late arrival detected - no subsidy applied.' if now > grace_threshold else 'Subsidy applied.')
                    if is_ajax :
                        return JsonResponse({'status': 'success', 'message': success_msg, 'summary': saved_trip_summary(cashier, len(passengers_data), len(files))})


                    messages.success(request, success_msg)
                    return redirect('cashier_entry')

                except Exception as error:
                    logger.exception('Trip entry could not be saved for user %s', request.user.pk)
                    error_msg = f'Database Error: {str(error)}'
                    if is_ajax: return JsonResponse({'status': 'error', 'message': error_msg}, status=500)
                    messages.error(request, error_msg)
        else:
            # Form Field Validation Errors
            if is_ajax:
                return JsonResponse({
                    'status': 'error',
                    'message': 'Please correct the errors in the form.',
                    'errors': form.errors
                }, status=400)
            messages.error(request, 'Please correct the errors in the form.')

        # Fallback context
        leader_attendees = Attendees.objects.filter(
            leaders_attendees__leader=request.user
        ).distinct().values('id', 'first_name', 'middle_name', 'last_name', 'cop_id').order_by('first_name', 'last_name')

        matrix_data = list(Matrix.objects.select_related('city', 'campus', 'vehicle').values(
            'id', 'city_id', 'campus_id', 'vehicle_id', 'peso_price'
        ))

        context = {
            'form': form,
            'passenger_form': PassengerForm(),
            'passengers_json': passengers_raw,
            'leader_attendees_json': json_for_script_tag(list(leader_attendees)),
            'matrix_prices_json': json_for_script_tag(matrix_data),
        }
        return render(request, self.template_name, context)


class VoucherView(LoginRequiredMixin, TemplateView):
    template_name = "vouchers.html"
    login_url = "login-cargo"


    def dispatch(self, request, *args, **kwargs):

        user = self.request.user

        if user.is_authenticated:

            if user.type not in ['LE']:

                return wrong_role_response(self.request)

        else:

            return render(request, 'error_pages/404_page.html')

        return super().dispatch(request, *args, **kwargs)


    def get(self, request,*args, **kwargs):
        if request.headers.get('X-Requested-With') == "XMLHttpRequest":
            data_list = Voucher.objects.filter(cashier__leader=self.request.user).order_by('-cashier__time_arrived')
            json_data_list = []
            for data in data_list:
                service_schedule_data = None
                if data.cashier.service_schedule:
                    service_schedule_data = {
                        'id': data.cashier.service_schedule.id,
                        'day': data.cashier.service_schedule.get_days_display(),
                        'time': data.cashier.service_schedule.time.strftime('%H:%M:%S'),
                        'campus': {'name': data.cashier.service_schedule.campus.name} if data.cashier.service_schedule.campus else None
                    }
                json_data_list.append( {
                    'service_schedule': service_schedule_data,
                    'event': data.cashier.event.name if data.cashier.event else None,
                    'arrival_time':data.cashier.time_arrived.isoformat() if data.cashier.time_arrived else None,
                    'voucher':data.voucher_code,
                })


            return JsonResponse({'status':'success','data_entries':json_data_list})
        else:
            return render(request, self.template_name)


@login_required
@require_POST

def reject_cashier(request, id):

    if not has_permission(request.user, 'approve_bookings'):
        return JsonResponse({'success': False, 'message': 'You are not allowed to reject bookings.'}, status=403)
    # 1.24.14: a rejection must say why, so the leader and the cashier can see the reason
    decision_remark, remark_error = read_decision_remark(request, is_required=True)
    if remark_error:
        return JsonResponse({'success': False, 'message': remark_error}, status=400)

    try:

        cashier = Cashier.objects.get(id=id)

        if not may_act_on_campus(request.user, cashier.campus_id):
            return JsonResponse({'success': False, 'message': OTHER_CAMPUS_REFUSAL}, status=403)

        cashier.rejected = True

        if cashier.approved_by is None:
            save_decision_remark(cashier, request.user, decision_remark)

            cashier.save()

            return JsonResponse({'success': True, 'message': 'Trip rejected successfully.'})

        else:

            return JsonResponse({'success': True, 'message': 'This booking is already approved'})

    except Cashier.DoesNotExist:

        return JsonResponse({'success': False, 'message': 'Record not found'})

    except Exception as error:

        return JsonResponse({'success': False, 'message': str(error)}, status=500)


@login_required(login_url="login-cargo")
@require_http_methods(["POST"])
def add_passenger(request):
    passenger_form = PassengerForm(request.POST)

    if passenger_form.is_valid():
        passenger_data = {
            'first_name': passenger_form.cleaned_data['first_name'],
            'middle_name': passenger_form.cleaned_data['middle_name'],
            'last_name': passenger_form.cleaned_data['last_name'],
        }

        # Using .get() is safer to avoid KeyErrors
        passengers = request.session.get('passengers', [])
        passengers.append(passenger_data)

        request.session['passengers'] = passengers
        request.session.modified = True

        return JsonResponse({
            'success': True,
            'passengers': passengers
        })
    else:
        return JsonResponse({
            'success': False,
            'errors': passenger_form.errors
        })


@login_required(login_url="login-cargo")
@require_http_methods(["POST"])
def remove_passenger(request, index):
    """AJAX view to remove passenger from session"""
    if 'passengers' in request.session:
        try:
            request.session['passengers'].pop(index)
            request.session.modified = True
            return JsonResponse({
                'success': True,
                'passengers': request.session['passengers']
            })
        except IndexError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid index'
            })

    return JsonResponse({'success': False, 'error': 'No passengers in session'})


@login_required

@require_POST

def verify_voucher(request, cashier_id):

    # Release is done at the cashier (Finance) or by the Accountant, never by the booking leader
    if not has_permission(request.user, 'release_vouchers'):
        return JsonResponse({'status': 'error', 'message': 'You are not allowed to release vouchers.'}, status=403)

    try:

        data = json.loads(request.body)

        voucher_input = data.get('voucher_code', '').strip()


        cashier = Cashier.objects.get(id=cashier_id)

        if not may_act_on_campus(request.user, cashier.campus_id):
            return JsonResponse({'status': 'error', 'message': OTHER_CAMPUS_REFUSAL}, status=403)

        voucher = Voucher.objects.filter(cashier=cashier, voucher_code__iexact=voucher_input).first()


        if voucher:

            cashier.completed = True  # ✅ This sets completed to True

            cashier.save()

            return JsonResponse({'status': 'success', 'message': 'Voucher verified and marked as completed.'})

        else:

            return JsonResponse({'status': 'error', 'message': 'Invalid voucher code. Please try again.'}, status=400)


    except Cashier.DoesNotExist:

        return JsonResponse({'status': 'error', 'message': 'Entry not found.'}, status=404)

    except Exception as error:

        return JsonResponse({'status': 'error', 'message': str(error)}, status=500)


class CashierView(LoginRequiredMixin, View):
    login_url = 'login-cargo'

    def dispatch(self, request, *args, **kwargs):

        user = self.request.user
        if user.is_authenticated:
            # Note: Assuming Usertype is a mapping defined elsewhere in your code
            if not may_open_role_page(user, ['FI'], 'release_vouchers'):
                return wrong_role_response(self.request)
            # Cashiers land on the reports too. Only the plain page address moves: the classic page stays open at /?classic=1
            # (the link in the reports sidebar), and its own data calls and the export form are left alone.
            is_plain_page_visit = (
                request.method == 'GET'
                and request.path == reverse('cashier')
                and 'classic' not in request.GET
                and request.headers.get('X-Requested-With') != 'XMLHttpRequest'
            )
            if is_plain_page_visit:
                return redirect(Usertype[user.type])

        else:
            # If the user is not authenticated, you might want to redirect them to the login page or show a 404 page. Adjust this as needed.
            if not user.is_authenticated:
                redirect_url = reverse('login-cargo')  # Assuming 'login-cargo' is the name of your login URL
            else:
                return render(request, 'error_pages/404_page.html', status=404)

        return super().dispatch(request, *args, **kwargs)


    def get(self, request, id=None, *args, **kwargs):
            
            
        if id:

            return self.get_cashier_detail(request, id)


        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            # Campus id added by John Cedric Ureta
            campus_id = kwargs.get('campus_id')
          
            
            # Filter by campus_id or get all cashier list conditon updated
            # Updated by John Cedric Ureta
            if campus_id:
             
                return self.get_cashier_list(request, campus_id) # Get cashier list by specific campus
            else:
                return self.get_cashier_list(request) # Get All cashier list 


        form = ReportDateRangeFilterForm()

        return render(request, 'cashier_list.html', {'form': form})


    def post(self, request, id=None, *args, **kwargs):

        form = ReportDateRangeFilterForm(request.POST)


        if form.is_valid():


            start_date = form.cleaned_data.get('start_date')

            end_date = form.cleaned_data.get('end_date')

            user = self.request.user


            start_date_format = start_date.strftime('%B %d, %Y')

            end_date_format = end_date.strftime('%B %d, %Y')

            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


            response['Content-Disposition'] = f'attachment; filename="Cashier Report {start_date_format} - {end_date_format}.xlsx"'


            cashier_data = Cashier.objects.filter(Q(date__gte=start_date) & Q(date__lte=end_date),approved_by__isnull=False).order_by('-time_arrived') if user.campus.name == 'Campus Main' else Cashier.objects.filter(Q(date__gte=start_date) & Q(date__lte=end_date), approved_by__isnull=False ,campus=user.campus).order_by('-time_arrived')


            workbook = openpyxl.Workbook()

            worksheet = workbook.active

            worksheet.title = 'Cashier'


            headers = ['Leader Name', 'Origin','Campus', 'Service Schedule', 'Date & Time Arrived', 'Vehicle Type','Number of Members','Subsidy Amount','Amount Released', *REMARK_EXPORT_HEADERS]

            worksheet.append(headers)


            role_remarks = latest_role_remarks_for(cashier_data)
            for row_num, cashier in enumerate(cashier_data, start=2):

                num_members = CargoDetails.objects.filter(cashier=cashier).count()

                time_arrived = cashier.time_arrived.astimezone()

                worksheet.append(

                    [

                        f'{cashier.leader.first_name} {cashier.leader.last_name}',

                        cashier.start_location.name,

                        cashier.campus.name,

                        str(cashier.service_schedule),

                        time_arrived.strftime('%B %d, %Y %I:%M %p'),

                        cashier.vehicle.name,

                        num_members,

                        cashier.subsidy_amount,

                        cashier.amount_released,

                        *remark_export_cells(cashier, role_remarks),

                    ])

                worksheet.cell(row=row_num, column=8).number_format = '0.00'

                worksheet.cell(row=row_num, column=9).number_format = '0.00'


            tab = Table(displayName="ProjectTable", ref=f"A1:{openpyxl.utils.get_column_letter(worksheet.max_column)}{worksheet.max_row}")

            style = TableStyleInfo(name="TableStyleMedium9", showFirstColumn=False,

                           showLastColumn=False, showRowStripes=True, showColumnStripes=False)


            tab.tableStyleInfo = style

            worksheet.add_table(tab)

            workbook.save(response)

            return response


    def get_cashier_list(self, request, campus_id=0):
        try:
            user = self.request.user
            from django.db.models import Count

            base_qs = (
                Cashier.objects
                .select_related(
                    'leader', 'campus', 'subsidy_type', 'vehicle',
                    'start_location', 'approved_by', 'service_schedule', 'event'
                )
                .prefetch_related('images')  # leader removed from here
                .annotate(image_count=Count('images'))
                .filter(approved_by__isnull=False)
                .order_by('-time_arrived')
            )

            # Non-main users are locked to their own campus; Main Campus can pick one from the dropdown (campus_id)
            if user.campus.name != "Main Campus":
                base_qs = base_qs.filter(campus=user.campus)
            elif campus_id:
                base_qs = base_qs.filter(campus__id=campus_id)

            base_qs = filter_by_service_type(base_qs, request)

            # Evaluate queryset once
            cashiers = list(base_qs)

            viewer_may_verify = has_permission(self.request.user, 'release_vouchers')
            # Bulk fetch vouchers — no more N+1
            cashier_ids = [cashier_row.id for cashier_row in cashiers]
            voucher_map = {
                voucher.cashier_id: voucher.voucher_code
                for voucher in Voucher.objects.filter(cashier_id__in=cashier_ids)
            }

            data = []
            for row_number, cashier in enumerate(cashiers, start=1):
                is_late = False
                if cashier.time_arrived and cashier.service_schedule:
                    sched_dt = datetime.combine(cashier.date, cashier.service_schedule.time)
                    threshold_time = sched_dt + timedelta(minutes=15)
                    arrival = cashier.time_arrived
                    if timezone.is_aware(arrival):
                        arrival = timezone.make_naive(arrival)
                    is_late = arrival > threshold_time

                data_date_time_arrived = cashier.time_arrived.astimezone()
                data.append({
                    'id': cashier.id,
                    'row_num': row_number,
                    'leader': {
                        'id': cashier.leader.id,
                        'first_name': cashier.leader.first_name,
                        'last_name': cashier.leader.last_name,
                    } if cashier.leader else None,
                    'date': cashier.date.isoformat() if cashier.date else None,
                    'campus': {
                        'id': cashier.campus.id,
                        'name': cashier.campus.name
                    } if cashier.campus else None,
                    'vehicle': {
                        'id': cashier.vehicle.id,
                        'name': cashier.vehicle.name,
                        'price': float(cashier.vehicle.peso_price)
                    } if cashier.vehicle else None,
                    'subsidy_amount': float(cashier.subsidy_amount),
                    'date_time_arrived': data_date_time_arrived.strftime('%B %d, %Y %I:%M:%S %p'),
                    'amount_released': float(cashier.amount_released),
                    'voucher': visible_voucher_code(voucher_map.get(cashier.id, 'N/A'), cashier.completed, viewer_may_verify),
                    'is_late': is_late,
                    'remarks': cashier.remarks,
                    'service_schedule': str(cashier.service_schedule) if cashier.service_schedule else None,
                    'event': cashier.event.name if cashier.event else None,
                    'image_count': cashier.image_count,  # from annotation
                    'completed': cashier.completed,
                })
            return JsonResponse({'status': 'success', 'count': len(data), 'data': data})
        except Exception as error:
            return JsonResponse({'status': 'error', 'message': str(error)}, status=500)


    def get_cashier_detail(self, request, id):

        """Unchanged detailed view logic..."""

        # (This remains largely as you provided but ensures consistency with calculations)

        try:

            cashier = Cashier.objects.select_related(

                'leader', 'start_location','campus', 'subsidy_type', 'vehicle',

                'start_location', 'approved_by', 'service_schedule'

            ).prefetch_related('leader', 'images').get(id=id)


            cargo_items = CargoDetails.objects.filter(cashier=cashier, cargo__leader=cashier.leader)

            try:

                voucher = Voucher.objects.get(cashier=cashier)

                voucher = voucher.voucher_code

            except Exception as error:

                voucher = 'N/A'


            is_late = False

            if cashier.time_arrived and cashier.service_schedule:

                sched_dt = datetime.combine(cashier.date, cashier.service_schedule.time)

                threshold = sched_dt - timedelta(minutes=15)

                arrival = timezone.make_naive(cashier.time_arrived) if timezone.is_aware(cashier.time_arrived) else cashier.time_arrived

                if arrival > threshold:

                    is_late = True


            service_schedule_data = None

            if cashier.service_schedule:

                service_schedule_data = {

                    'id': cashier.service_schedule.id,

                    'day': cashier.service_schedule.get_days_display(),

                    'time': cashier.service_schedule.time.strftime('%H:%M:%S'),

                    'campus': {'name': cashier.service_schedule.campus.name} if cashier.service_schedule.campus else None

                }


            detail_data = {

                'id': cashier.id,

                'leader': {'first_name': cashier.leader.first_name, 'last_name': cashier.leader.last_name} if cashier.leader else None,

                'date': cashier.date.isoformat() if cashier.date else None,

                'start_location': {'name': cashier.start_location.name} if cashier.start_location else None,

                'campus': {'name': cashier.campus.name} if cashier.campus else None,

                'vehicle': {'name': cashier.vehicle.name} if cashier.vehicle else None,

                'subsidy_type': {'name': cashier.subsidy_type.name} if cashier.subsidy_type else None,

                'service_schedule': service_schedule_data,
                'event': cashier.event.name if cashier.event else None,

                'plate_num': cashier.plate_num,

                'subsidy_amount': float(cashier.subsidy_amount),

                'amount_released': float(cashier.amount_released),

                'is_late': is_late,

                'rejected': cashier.rejected,

                'voucher': visible_voucher_code(voucher, cashier.completed, has_permission(self.request.user, 'release_vouchers')),

                'remarks': cashier.remarks,

                'time_arrived': cashier.time_arrived.isoformat() if cashier.time_arrived else None,

                'images': [{'url': request.build_absolute_uri(img.image.url), 'uploaded_at': img.uploaded_at.isoformat()} for img in cashier.images.all()],

                'users': [

                    {

                        'first_name': cargo_item.cargo.attendee.first_name,

                        'middle_name': cargo_item.cargo.attendee.middle_name,

                        'last_name': cargo_item.cargo.attendee.last_name,

                        'cop_id':'N/A' if cargo_item.cargo.attendee.cop_id is None else cargo_item.cargo.attendee.cop_id,

                    } for cargo_item in cargo_items

                ],

            }

            return JsonResponse({'status': 'success', 'data': detail_data})

        except Cashier.DoesNotExist:

            return JsonResponse({'status': 'error', 'message': 'Not found'}, status=404)


class AccountingView(LoginRequiredMixin, View):
    login_url = 'login-cargo'

    def dispatch(self, request, *args, **kwargs):

        user = self.request.user
        if user.is_authenticated:
            # Note: Assuming Usertype is a mapping defined elsewhere in your code
            if user.type not in ['ACNT']:
                return wrong_role_response(self.request)

        else:
            # If the user is not authenticated, you might want to redirect them to the login page or show a 404 page. Adjust this as needed.
            if not user.is_authenticated:
                redirect_url = reverse('login-cargo')  # Assuming 'login-cargo' is the name of your login URL

            else:
                return render(request, 'error_pages/404_page.html', status=404)

        return super().dispatch(request, *args, **kwargs)


    def get(self, request, id=None, *args, **kwargs):
        if id:
            return self.get_cashier_detail(request, id)

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return self.get_cashier_list(request)

        form = ReportDateRangeFilterForm()
        campuses = list(Campus.objects.annotate(
            priority=area_priority(campus_is),
            lower_name=Lower('name'),
        ).order_by('priority', 'lower_name').values('id', 'name'))
        return render(request, 'Accountant/index-2.html', {
            'form': form,
            'campuses': campuses,
            'service_events': service_event_options(),
        })

    def post(self, request, id=None, *args, **kwargs):
        form = ReportDateRangeFilterForm(request.POST)

        if form.is_valid():
            start_date = form.cleaned_data.get('start_date')
            end_date = form.cleaned_data.get('end_date')
            user = self.request.user

            start_date_format = start_date.strftime('%B %d, %Y')
            end_date_format = end_date.strftime('%B %d, %Y')

            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename="Cashier Report {start_date_format} - {end_date_format}.xlsx"'


            cashier_data = Cashier.objects.filter(Q(date__gte=start_date) & Q(date__lte=end_date),approved_by__isnull=False).order_by('-time_arrived') if user.campus.name == 'Campus Main' else Cashier.objects.filter(Q(date__gte=start_date) & Q(date__lte=end_date), approved_by__isnull=False ,campus=user.campus).order_by('-time_arrived')

            workbook = openpyxl.Workbook()
            worksheet = workbook.active

            worksheet.title = 'Cashier'
            headers = ['Leader Name', 'Origin','Campus', 'Service Schedule', 'Date & Time Arrived', 'Vehicle Type','Number of Members','Subsidy Amount','Amount Released', *REMARK_EXPORT_HEADERS]

            worksheet.append(headers)

            role_remarks = latest_role_remarks_for(cashier_data)
            for row_num, cashier in enumerate(cashier_data, start=2):
                num_members = CargoDetails.objects.filter(cashier=cashier).count()
                time_arrived = cashier.time_arrived.astimezone() if cashier.time_arrived else None

                leader = cashier.leader
                worksheet.append(
                    [
                        f'{leader.first_name} {leader.last_name}' if leader else '',
                        cashier.start_location.name if cashier.start_location else '',
                        cashier.campus.name if cashier.campus else '',
                        str(cashier.service_schedule) if cashier.service_schedule else '',
                        time_arrived.strftime('%B %d, %Y %I:%M %p') if time_arrived else '',
                        cashier.vehicle.name if cashier.vehicle else '',
                        num_members,
                        cashier.subsidy_amount,
                        cashier.amount_released,
                        *remark_export_cells(cashier, role_remarks),
                    ])

                worksheet.cell(row=row_num, column=8).number_format = '0.00'
                worksheet.cell(row=row_num, column=9).number_format = '0.00'


            tab = Table(displayName="ProjectTable", ref=f"A1:{openpyxl.utils.get_column_letter(worksheet.max_column)}{worksheet.max_row}")

            style = TableStyleInfo(name="TableStyleMedium9", showFirstColumn=False,

                           showLastColumn=False, showRowStripes=True, showColumnStripes=False)

            tab.tableStyleInfo = style
            worksheet.add_table(tab)
            workbook.save(response)

            return response


    def get_cashier_list(self, request):
        try:
            user = self.request.user
            from django.db.models import Count

            base_qs = (
                Cashier.objects
                .select_related(
                    'leader', 'campus', 'subsidy_type', 'vehicle',
                    'start_location', 'approved_by', 'service_schedule', 'event'
                )
                .prefetch_related('images')  # leader removed from here
                .annotate(image_count=Count('images'))
                .filter(approved_by__isnull=False)
                .order_by('-time_arrived')
            )

            if user.campus.name != 'Campus Main':
                base_qs = base_qs.filter(campus=user.campus)

            base_qs = filter_by_service_type(base_qs, request)

            # Evaluate queryset once
            cashiers = list(base_qs)

            viewer_may_verify = has_permission(self.request.user, 'release_vouchers')
            # Bulk fetch vouchers — no more N+1
            cashier_ids = [cashier_row.id for cashier_row in cashiers]
            voucher_map = {
                voucher.cashier_id: voucher.voucher_code
                for voucher in Voucher.objects.filter(cashier_id__in=cashier_ids)
            }

            data = []
            for row_number, cashier in enumerate(cashiers, start=1):
                is_late = False
                if cashier.time_arrived and cashier.service_schedule:
                    sched_dt = datetime.combine(cashier.date, cashier.service_schedule.time)
                    threshold_time = sched_dt + timedelta(minutes=15)
                    arrival = cashier.time_arrived
                    if timezone.is_aware(arrival):
                        arrival = timezone.make_naive(arrival)
                    is_late = arrival > threshold_time

                data_date_time_arrived = cashier.time_arrived.astimezone()
                data.append({
                    'id': cashier.id,
                    'row_num': row_number,
                    'leader': {
                        'id': cashier.leader.id,
                        'first_name': cashier.leader.first_name,
                        'last_name': cashier.leader.last_name,
                    } if cashier.leader else None,
                    'date': cashier.date.isoformat() if cashier.date else None,
                    'campus': {
                        'id': cashier.campus.id,
                        'name': cashier.campus.name
                    } if cashier.campus else None,
                    'vehicle': {
                        'id': cashier.vehicle.id,
                        'name': cashier.vehicle.name,
                        'price': float(cashier.vehicle.peso_price)
                    } if cashier.vehicle else None,
                    'subsidy_amount': float(cashier.subsidy_amount),
                    'date_time_arrived': data_date_time_arrived.strftime('%B %d, %Y %I:%M:%S %p'),
                    'amount_released': float(cashier.amount_released),
                    'voucher': visible_voucher_code(voucher_map.get(cashier.id, 'N/A'), cashier.completed, viewer_may_verify),
                    'is_late': is_late,
                    'remarks': cashier.remarks,
                    'service_schedule': str(cashier.service_schedule) if cashier.service_schedule else None,
                    'event': cashier.event.name if cashier.event else None,
                    'image_count': cashier.image_count,  # from annotation
                    'completed': cashier.completed,
                })
            return JsonResponse({'status': 'success', 'count': len(data), 'data': data})
        except Exception as error:
            return JsonResponse({'status': 'error', 'message': str(error)}, status=500)


    def get_cashier_detail(self, request, id):

        """Unchanged detailed view logic..."""

        # (This remains largely as you provided but ensures consistency with calculations)

        try:

            cashier = Cashier.objects.select_related(

                'leader', 'start_location','campus', 'subsidy_type', 'vehicle',

                'start_location', 'approved_by', 'service_schedule'

            ).prefetch_related('leader', 'images').get(id=id)


            cargo_items = CargoDetails.objects.filter(cashier=cashier, cargo__leader=cashier.leader)

            try:

                voucher = Voucher.objects.get(cashier=cashier)

                voucher = voucher.voucher_code

            except Exception as error:

                voucher = 'N/A'


            is_late = False

            if cashier.time_arrived and cashier.service_schedule:

                sched_dt = datetime.combine(cashier.date, cashier.service_schedule.time)

                threshold = sched_dt - timedelta(minutes=15)

                arrival = timezone.make_naive(cashier.time_arrived) if timezone.is_aware(cashier.time_arrived) else cashier.time_arrived

                if arrival > threshold:

                    is_late = True


            service_schedule_data = None

            if cashier.service_schedule:

                service_schedule_data = {

                    'id': cashier.service_schedule.id,

                    'day': cashier.service_schedule.get_days_display(),

                    'time': cashier.service_schedule.time.strftime('%H:%M:%S'),

                    'campus': {'name': cashier.service_schedule.campus.name} if cashier.service_schedule.campus else None

                }


            detail_data = {

                'id': cashier.id,

                'leader': {'first_name': cashier.leader.first_name, 'last_name': cashier.leader.last_name} if cashier.leader else None,

                'date': cashier.date.isoformat() if cashier.date else None,

                'start_location': {'name': cashier.start_location.name} if cashier.start_location else None,

                'campus': {'name': cashier.campus.name} if cashier.campus else None,

                'vehicle': {'name': cashier.vehicle.name} if cashier.vehicle else None,

                'subsidy_type': {'name': cashier.subsidy_type.name} if cashier.subsidy_type else None,

                'service_schedule': service_schedule_data,
                'event': cashier.event.name if cashier.event else None,

                'plate_num': cashier.plate_num,

                'subsidy_amount': float(cashier.subsidy_amount),

                'amount_released': float(cashier.amount_released),

                'is_late': is_late,

                'rejected': cashier.rejected,

                'voucher': visible_voucher_code(voucher, cashier.completed, has_permission(self.request.user, 'release_vouchers')),

                'remarks': cashier.remarks,

                'role_remarks': get_role_remarks(cashier),

                'time_arrived': cashier.time_arrived.isoformat() if cashier.time_arrived else None,

                'images': [{'url': request.build_absolute_uri(img.image.url), 'uploaded_at': img.uploaded_at.isoformat()} for img in cashier.images.all()],

                'users': [

                    {

                        'first_name': cargo_item.cargo.attendee.first_name,

                        'middle_name': cargo_item.cargo.attendee.middle_name,

                        'last_name': cargo_item.cargo.attendee.last_name,

                        'cop_id':'N/A' if cargo_item.cargo.attendee.cop_id is None else cargo_item.cargo.attendee.cop_id,

                    } for cargo_item in cargo_items

                ],

            }

            return JsonResponse({'status': 'success', 'data': detail_data})

        except Cashier.DoesNotExist:

            return JsonResponse({'status': 'error', 'message': 'Not found'}, status=404)


@login_required
@require_POST
def update_remarks(request, pk):
    # 1.24.76: only the people who release money may rewrite a trip's remarks
    if not has_permission(request.user, 'release_vouchers'):
        return JsonResponse({'status': 'error', 'message': 'You are not allowed to change remarks.'}, status=403)
    try:
        # 1. Get the entry
        entry = get_object_or_404(Cashier, pk=pk)

        if not may_act_on_campus(request.user, entry.campus_id):
            return JsonResponse({'status': 'error', 'message': OTHER_CAMPUS_REFUSAL}, status=403)

        # 2. Parse JSON data
        data = json.loads(request.body)
        remarks_text = data.get('remarks', '')

        # 3. Update and Save
        entry.remarks = remarks_text
        entry.save()

        return JsonResponse({
            'status': 'success',
            'message': 'Remarks updated successfully'
        })
    except Exception as error:
        return JsonResponse({'status': 'error', 'message': str(error)}, status=400)

@login_required
@require_POST
def update_amount(request, pk):
    # 1.24.60: releasing or changing an amount is the same duty as verifying a voucher
    if not has_permission(request.user, 'release_vouchers'):
        return JsonResponse({'status': 'error', 'message': 'You are not allowed to release amounts.'}, status=403)
    try:
        # 1. Get the entry
        entry = get_object_or_404(Cashier, pk=pk)

        if not may_act_on_campus(request.user, entry.campus_id):
            return JsonResponse({'status': 'error', 'message': OTHER_CAMPUS_REFUSAL}, status=403)
        if entry.rejected or entry.approved_by is None:
            return JsonResponse({'status': 'error', 'message': 'Only approved trips can have an amount released.'}, status=400)
        if entry.completed:
            return JsonResponse({'status': 'error', 'message': 'The voucher is already verified, so the amount can no longer change.'}, status=400)

        # 2. Parse JSON data. Remarks are optional and explain why the amount changed.
        data = json.loads(request.body)
        new_amount = data.get('amount_released')
        amount_remark, remark_error = read_decision_remark(request, is_required=False)
        if remark_error:
            return JsonResponse({'status': 'error', 'message': remark_error}, status=400)

        if new_amount is not None:
            # 3. Update fields
            amount_as_number = float(new_amount)
            if not math.isfinite(amount_as_number) or amount_as_number < 0:
                return JsonResponse({'status': 'error', 'message': 'The amount must be zero or more.'}, status=400)
            entry.amount_released = amount_as_number

            # Automatically set the cashier who approved this release
            # Assuming request.user is linked to your UserType model
            if hasattr(request.user, 'usertype'):
                entry.approved_by = request.user.usertype

            # (Optional) Update subsidy_amount based on vehicle price if not set
            if entry.subsidy_amount == 0 and entry.vehicle:
                entry.subsidy_amount = entry.vehicle.peso_price

            entry.save()
            save_decision_remark(entry, request.user, amount_remark)

            return JsonResponse({
                'status': 'success',
                'message': f'Amount ₱{new_amount} released and approved.'
            })

        return JsonResponse({'status': 'error', 'message': 'No amount provided'}, status=400)
    except ValueError:
        return JsonResponse({'status': 'error', 'message': 'Invalid number format'}, status=400)
    except Exception as error:
        return JsonResponse({'status': 'error', 'message': str(error)}, status=400)


class cashier_list(LoginRequiredMixin,TemplateView):

    login_url = 'login-cargo'

    template_name = 'Pastor/approvals.html'


    def dispatch(self, request, *args, **kwargs):

        user = self.request.user


        if user.is_authenticated:


            if not may_open_role_page(user, ['PTR'], 'approve_bookings'):

                return wrong_role_response(self.request)


        return super().dispatch(request, *args, **kwargs)


    def get(self, request, id=None, *args, **kwargs):


        return render(request, self.template_name, {'service_events': service_event_options()})


class PastorApprovals(LoginRequiredMixin, View):
    def dispatch(self, request, *args, **kwargs):
        user = self.request.user
        if user.is_authenticated:

            if not may_open_role_page(user, ['PTR'], 'approve_bookings'):
                return wrong_role_response(self.request)

        return super().dispatch(request, *args, **kwargs)


    def get(self, request, *args, **kwargs):
        """API endpoint to get list of cashiers as JSON"""
        try:
            # Get all cashiers for stats
            id = kwargs.get('id')
            if id:
                 all_cashiers = Cashier.objects.select_related(
                    'start_location',
                    'campus',
                    'vehicle',
                    'approved_by',
                    'leader'
                ).prefetch_related('images', 'leader').filter(campus__id=id)
            else:
                all_cashiers = Cashier.objects.select_related(
                    'start_location',
                    'campus',
                    'vehicle',
                    'approved_by',
                    'leader'
                ).prefetch_related('images', 'leader').all()

            # A pastor only sees bookings of their own campus, whatever campus id the address asks for
            all_cashiers = all_cashiers.filter(campus_id=request.user.campus_id)

            all_cashiers = filter_by_service_type(all_cashiers.select_related('service_schedule', 'event'), request)

            pending_cashiers = all_cashiers.filter(approved_by__isnull=True, rejected=False).order_by('-time_arrived')


            cashiers_data = []
            for row_num, cashier in enumerate(pending_cashiers, start=1):
                # Get all images for this cashier
                images = cashier.images.all()
                image_urls = [img.image.url for img in images] if images.exists() else []

                cargo_items = CargoDetails.objects.filter(cashier=cashier,cargo__leader=cashier.leader)

                users_list = [
                    {
                        'id': item.cargo.attendee.id,
                        'cop_id': 'N/A' if item.cargo.attendee.cop_id is None else item.cargo.attendee.cop_id,
                        'first_name': item.cargo.attendee.first_name,
                        'middle_name':item.cargo.attendee.middle_name,
                        'last_name': item.cargo.attendee.last_name,
                        'full_name': f"{item.cargo.attendee.first_name} {item.cargo.attendee.middle_name} {item.cargo.attendee.last_name}"
                    }
                    for item in cargo_items
                ]


                # Format time_arrived to match server timezone
                time_arrived_str = None
                if cashier.time_arrived:
                    # If USE_TZ is True, convert to local timezone
                    if django_timezone.is_aware(cashier.time_arrived):
                        local_time = django_timezone.localtime(cashier.time_arrived)
                        time_arrived_str = local_time.strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        time_arrived_str = cashier.time_arrived.strftime('%Y-%m-%d %H:%M:%S')

                cashiers_data.append({
                    'id': cashier.id,
                    'row_num':row_num,
                    'date_time_arrived': local_time.strftime('%B %d, %Y %I:%M:%S %p'),
                    'time_arrived': cashier.time_arrived.strftime('%B %d, %Y %I:%M:%S %p'),
                    'leader_first_name': cashier.leader.first_name,
                    'leader_last_name': cashier.leader.last_name,
                    'date': cashier.date.strftime('%Y-%m-%d'),
                    'start_location': str(cashier.start_location) if cashier.start_location else None,
                    'campus':str(cashier.campus) if cashier.campus else None,
		    'capacity':str(cashier.capacity) if cashier.capacity else None,
                    'vehicle':str(cashier.vehicle) if cashier.vehicle else None,
                    'plate_num': cashier.plate_num,
                    'subsidy_type': str(cashier.subsidy_type) if cashier.subsidy_type else None,
                    'service_schedule': str(cashier.service_schedule) if cashier.service_schedule else None,
                    'event': cashier.event.name if cashier.event else None,
                    'time_arrived': time_arrived_str,
                    'remarks': cashier.remarks,
                    'approved_by': f"{cashier.approved_by.first_name} {cashier.approved_by.last_name}" if cashier.approved_by else None,
                    'images': image_urls,
                    'photo_url': image_urls[0] if image_urls else None,
		    'users':users_list,
                    'users_count':len(users_list)
		})
                        # Calculate stats
            total_count = all_cashiers.count()
            approved_count = all_cashiers.filter(approved_by__isnull=False).count()
            pending_count = pending_cashiers.count()

            response_data = {
                'cashiers': cashiers_data,
                'stats': {
                    'total': total_count,
                    'approved': approved_count,
                    'pending': pending_count
                }
            }

            return JsonResponse(response_data)

        except Exception:
            # Full traceback goes to the server log, not to the browser
            logger.exception('PastorApprovals list failed')
            return JsonResponse({'error': 'Something went wrong loading the approvals.'}, status=500)


def generate_voucher(length=7):

    alpha_caps = 'ABCDEFGHJKLMNPQRSTUVWXYZ'

    chars = f"{alpha_caps.lower()}123456789"


    # Try up to 10 times, then fail gracefully

    for _ in range(10):

        code = ''.join(secrets.choice(chars) for _ in range(length))

        if not Voucher.objects.filter(voucher_code=code).exists():

            return code


    raise Exception("Could not generate a unique voucher code after 10 attempts.")


@login_required

@require_POST

def approve_cashier(request, cashier_id):

    if not has_permission(request.user, 'approve_bookings'):
        return JsonResponse({'error': 'You are not allowed to approve bookings.'}, status=403)
    decision_remark, remark_error = read_decision_remark(request, is_required=False)
    if remark_error:
        return JsonResponse({'error': remark_error}, status=400)

    try:


        try:

            cashier = Cashier.objects.get(pk=cashier_id, rejected=False)

        except Cashier.DoesNotExist:

            return JsonResponse({'status':'error', 'message':'Data not found'})


        if not may_act_on_campus(request.user, cashier.campus_id):
            return JsonResponse({'status': 'error', 'error': OTHER_CAMPUS_REFUSAL, 'message': OTHER_CAMPUS_REFUSAL}, status=403)

        if cashier.approved_by:

            return JsonResponse({

                'error': 'This cashier entry is already approved.'

            }, status=400)


        code = generate_voucher(7)


        voucher_data = Voucher(voucher_code=code,cashier=cashier)

        voucher_data.save()


        cashier.approved_by = request.user
        save_decision_remark(cashier, request.user, decision_remark)

        if cashier.rejected != True:

            cashier.save()

        else:

            return JsonResponse({

            'success': True,

            'approved_by': str(request.user),

            'message': 'This trip was already rejected.'

        })


        return JsonResponse({

            'success': True,

            'approved_by': str(request.user),

            'message': 'Trip approved successfully.'

        })


    except Exception as error:

        print(f'Errpr:{error}')

        return JsonResponse({

            'error': str(error)

        }, status=500)


@login_required
@require_GET
def cashier_attendees(request, cashier_id):
    """API endpoint to get attendees for a specific cashier"""
    try:
        cashier = get_object_or_404(Cashier, id=cashier_id)

        # Passenger names/contacts: staff roles, or the leader who made this booking
        is_campus_staff = request.user.type in ['PTR', 'FI', 'ACNT'] and may_act_on_campus(request.user, cashier.campus_id)
        if not is_campus_staff and cashier.leader_id != request.user.id:
            return JsonResponse({'error': 'Not found.'}, status=404)

        # Get all attendees for this cashier
        attendees = cashier.users.all()

        attendees_data = []
        for attendee in attendees:
            attendees_data.append({
                'id': attendee.id,
                'name': f"{attendee.first_name} {attendee.last_name}",
                'email': attendee.email if hasattr(attendee, 'email') else None,
                'phone': attendee.phone if hasattr(attendee, 'phone') else None,
            })

        return JsonResponse({
            'attendees': attendees_data
        })

    except Exception as error:
        import traceback

        return JsonResponse({
            'error': str(error)
        }, status=500)


class ReportsView(LoginRequiredMixin, TemplateView):
    template_name = 'Pastor/approval_history.html'
    login_url = 'login-cargo'

    def dispatch(self, request, *args, **kwargs):
        user = self.request.user

        if user.is_authenticated:
            if not may_open_role_page(user, ['PTR'], 'approve_bookings'):
                return wrong_role_response(self.request)
        else:
            return render(request, 'error_pages/404_page.html')

        return super().dispatch(request, *args, **kwargs)

    def _get_date_range_from_week(self, week_str):
        """'Week 51' -> the Monday and the Sunday of calendar week 51 (the same CW as in Operations Intelligence)."""
        return calendar_week_range(week_number_from_name(week_str))


    def get(self, request, *args, **kwargs):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            try:
                week = kwargs.get('week')
                if not week:
                    return JsonResponse({'status': 'error', 'message': 'Week parameter is required.'})

                start_date, end_date = self._get_date_range_from_week(str(week))
                user = self.request.user

                bookings = (
                    Cashier.objects.filter(
                        Q(date__gte=start_date) & Q(date__lte=end_date),
                        approved_by__isnull=False
                    ).order_by('-time_arrived')
                    if user.campus.name == 'Main Campus'
                    else Cashier.objects.filter(
                        Q(date__gte=start_date) & Q(date__lte=end_date),
                        approved_by__isnull=False,
                        campus=user.campus
                    ).order_by('-time_arrived')
                )

                booking_data = []

                for row_num, booking in enumerate(bookings, start=1):
                    images = booking.images.all()
                    image_urls = [img.image.url for img in images] if images.exists() else []

                    cargo_items = CargoDetails.objects.filter(
                        cashier=booking, cargo__leader=booking.leader
                    )

                    users_list = [
                        {
                            'id': item.cargo.attendee.id,
                            'cop_id': 'N/A' if item.cargo.attendee.cop_id is None else item.cargo.attendee.cop_id,
                            'first_name': item.cargo.attendee.first_name,
                            'middle_name': item.cargo.attendee.middle_name,
                            'last_name': item.cargo.attendee.last_name,
                            'full_name': f"{item.cargo.attendee.first_name} {item.cargo.attendee.middle_name} {item.cargo.attendee.last_name}"
                        }
                        for item in cargo_items
                    ]

                    time_arrived_str = None
                    local_time = None
                    if booking.time_arrived:
                        if django_timezone.is_aware(booking.time_arrived):
                            local_time = django_timezone.localtime(booking.time_arrived)
                            time_arrived_str = local_time.strftime('%Y-%m-%d %H:%M:%S')
                        else:
                            local_time = booking.time_arrived
                            time_arrived_str = booking.time_arrived.strftime('%Y-%m-%d %H:%M:%S')

                    data_details = {
                        'id': booking.id,
                        'row_num': row_num,
                        'date_time_arrived': local_time.strftime('%B %d, %Y %I:%M:%S %p') if local_time else None,
                        'time_arrived': time_arrived_str,
                        'leader_first_name': booking.leader.first_name,
                        'leader_last_name': booking.leader.last_name,
                        'date': booking.date.strftime('%Y-%m-%d'),
                        'start_location': str(booking.start_location) if booking.start_location else None,
                        'campus': str(booking.campus) if booking.campus else None,
                        'vehicle': str(booking.vehicle) if booking.vehicle else None,
                        'plate_num': booking.plate_num,
                        'subsidy_type': str(booking.subsidy_type) if booking.subsidy_type else None,
                        'service_schedule': str(booking.service_schedule) if booking.service_schedule else None,
                        'remarks': booking.remarks,
                        'approved_by': f"{booking.approved_by.first_name} {booking.approved_by.last_name}" if booking.approved_by else None,
                        'images': image_urls,
                        'photo_url': image_urls[0] if image_urls else None,
                        'users': users_list,
                        'users_count': len(users_list)
                    }
                    booking_data.append(data_details)

                pending_cashiers = Cashier.objects.filter(approved_by__isnull=True, rejected=False).count()
                total_count = len(booking_data)
                approved_count = Cashier.objects.filter(approved_by__isnull=False).count()

                return JsonResponse({
                    'status': 'success',
                    'cashiers': booking_data,
                    'stats': {
                        'total': total_count,
                        'approved': approved_count,
                        'pending': pending_cashiers,
                    }
                })

            except Exception as error:
                return JsonResponse({'status': 'error', 'message': str(error)})
        else:
            form = ReportFilterForm()
            return render(request, self.template_name, {'form': form})

    def _get_requested_date_range(self, submitted):
        """The first and last day Operations Intelligence sends for its selected period; None when a week is sent."""
        try:
            start_date = date.fromisoformat(submitted.get('start_date', ''))
            end_date = date.fromisoformat(submitted.get('end_date', ''))
        except ValueError:
            return None
        return (start_date, end_date) if start_date <= end_date else None

    def post(self, request, *args, **kwargs):
        requested_range = self._get_requested_date_range(request.POST)
        form = ReportFilterForm(request.POST)

        if requested_range or form.is_valid():
            if requested_range:
                start_date, end_date = requested_range
            else:
                week = form.cleaned_data.get('week')
                start_date, end_date = self._get_date_range_from_week(str(week))

            user = self.request.user

            response = HttpResponse(
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = f'attachment; filename="Cargo Report {export_period_title(start_date, end_date)}.xlsx"'

            cashier_data = (
                Cashier.objects.filter(
                    Q(date__gte=start_date) & Q(date__lte=end_date),
                    approved_by__isnull=False
                ).order_by('-time_arrived')
                if user.campus.name == 'Main Campus'
                else Cashier.objects.filter(
                    Q(date__gte=start_date) & Q(date__lte=end_date),
                    approved_by__isnull=False,
                    campus=user.campus
                ).order_by('-time_arrived')
            )

            workbook = openpyxl.Workbook()
            worksheet = workbook.active
            worksheet.title = 'Cashier'

            headers = [
                'Leader Name', 'Origin', 'Campus', 'Service Schedule',
                'Date & Time Arrived', 'Vehicle Type', 'Number of Members',
                'Subsidy Amount', 'Amount Released', *REMARK_EXPORT_HEADERS
            ]
            worksheet.append(headers)

            role_remarks = latest_role_remarks_for(cashier_data)
            for row_num, cashier in enumerate(cashier_data, start=2):
                num_members = CargoDetails.objects.filter(cashier=cashier).count()
                time_arrived = cashier.time_arrived.astimezone() if cashier.time_arrived else None
                worksheet.append([
                    f'{cashier.leader.first_name} {cashier.leader.last_name}',
                    getattr(cashier.start_location, 'name', ''),
                    cashier.campus.name,
                    str(cashier.service_schedule),
                    time_arrived.strftime('%B %d, %Y %I:%M %p') if time_arrived else '',
                    getattr(cashier.vehicle, 'name', ''),
                    num_members,
                    cashier.subsidy_amount,
                    cashier.amount_released,
                    *remark_export_cells(cashier, role_remarks),
                ])
                worksheet.cell(row=row_num, column=8).number_format = '0.00'
                worksheet.cell(row=row_num, column=9).number_format = '0.00'

            tab = Table(
                displayName="ProjectTable",
                ref=f"A1:{openpyxl.utils.get_column_letter(worksheet.max_column)}{worksheet.max_row}"
            )
            style = TableStyleInfo(
                name="TableStyleMedium9",
                showFirstColumn=False,
                showLastColumn=False,
                showRowStripes=True,
                showColumnStripes=False
            )
            tab.tableStyleInfo = style
            # Excel rejects a table that has a header row and nothing under it.
            if worksheet.max_row > 1:
                worksheet.add_table(tab)
            workbook.save(response)
            return response


class AccountApproval(LoginRequiredMixin,TemplateView):

    login_url = 'login-cargo'

    template_name = 'Pastor/account_approvals.html'


    def dispatch(self, request, *args, **kwargs):

        user = self.request.user


        if user.is_authenticated:


            if not may_open_role_page(user, ['PTR'], 'approve_accounts'):

                return wrong_role_response(self.request)

        return super().dispatch(request, *args, **kwargs)


    def get(self, request, id=None, *args, **kwargs):


        form = ReportFilterForm()


        return render(request, self.template_name, {'form':form})


    def post(self, request, *args, **kwargs):

        form = ReportFilterForm(request.POST)


        if form.is_valid():

            start_date = form.cleaned_data.get('start_date')

            end_date = form.cleaned_data.get('end_date')

            user = self.request.user


            start_date_format = start_date.strftime('%B %d, %Y')

            end_date_format = end_date.strftime('%B %d, %Y')

            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


            response['Content-Disposition'] = f'attachment; filename="Leader Account Report {start_date_format} - {end_date_format}.xlsx"'


            account_data = UserType.objects.filter(Q(date_approved__gte=start_date) & Q(date_approved__lte=end_date),is_active_leader=True, date_approved__isnull=False).order_by('-date_approved')
            if not may_act_on_campus(user, None):  # 1.24.76: only all-campus people export every campus
                account_data = account_data.filter(campus_id=user.campus_id)

            workbook = openpyxl.Workbook()

            worksheet = workbook.active

            worksheet.title = 'Accounts'


            headers = ['Go Group ID', 'First Name','Last Name', 'Email', 'Date Approved']

            worksheet.append(headers)


            for account in account_data:

                worksheet.append(

                    [   account.go_group_id,

                        account.first_name,

                        account.last_name,

                        account.email,

                        account.date_approved.strftime('%B %d, %Y'),

                    ])


            tab = Table(displayName="ProjectTable", ref=f"A1:{openpyxl.utils.get_column_letter(worksheet.max_column)}{worksheet.max_row}")

            style = TableStyleInfo(name="TableStyleMedium9", showFirstColumn=False,

                           showLastColumn=False, showRowStripes=True, showColumnStripes=False)


            tab.tableStyleInfo = style

            worksheet.add_table(tab)

            workbook.save(response)

            return response


@login_required

@require_GET

def leaders_api_list(request):

    """API endpoint to get the pending leader accounts as JSON"""

    # Leader names and emails: only the pastor approving accounts needs these
    if not has_permission(request.user, 'approve_accounts'):
        return JsonResponse({'error': 'You are not allowed to view leader accounts.'}, status=403)

    try:

        # A pastor only sees the leader accounts of their own campus
        campus_leaders = UserType.objects.filter(type='LE', campus_id=request.user.campus_id)

        pending_leaders = campus_leaders.filter(is_active_leader=False,is_active=True)


        # 1.24.43: why each account was approved or rejected before, if it ever was
        earlier_decisions = latest_account_decisions([leader.id for leader in pending_leaders])
        leaders_data = []

        for leader in pending_leaders:


            leaders_data.append({

                'id': leader.id,

                'go_group_id': leader.go_group_id,

                'first_name': leader.first_name,

                'last_name': leader.last_name,

                'email': leader.email,
                'decision': earlier_decisions.get(leader.id),

            })


        counts = campus_leaders.aggregate(

        approved=Count('id', filter=Q(is_active_leader=True)),

        pending=Count('id', filter=Q(is_active_leader=False)),

        total=Count('id', filter=Q(is_active_leader=False) or Q(is_active_leader=True)))


        approved_count = counts['approved']

        pending_count = counts['pending']

        total_count = counts['total']


        response_data = {

            'leaders': leaders_data,

            'stats': {

                'total': total_count,

                'approved': approved_count,

                'pending': pending_count

            }

        }


        return JsonResponse(response_data)


    except Exception:

        # Full traceback goes to the server log, not to the browser
        logger.exception('leaders_api_list failed')

        return JsonResponse({'error': 'Something went wrong loading the leader accounts.'}, status=500)

@login_required
@require_POST
def approve_leader(request, leader_id):
    """Approve a leader account"""
    if not has_permission(request.user, 'approve_accounts'):
        return JsonResponse({'error': 'You are not allowed to approve leader accounts.'}, status=403)
    decision_remark, remark_error = read_decision_remark(request, is_required=False)
    if remark_error:
        return JsonResponse({'error': remark_error}, status=400)
    try:
        # Only leader accounts can be approved here, not other pastors/finance/accountants
        leader_account = UserType.objects.get(id=leader_id, type='LE')

        if not may_act_on_campus(request.user, leader_account.campus_id):
            return JsonResponse({'error': OTHER_CAMPUS_REFUSAL}, status=403)

        leader_account.is_active_leader = True
        leader_account.date_approved = timezone.now()
        leader_account.save()
        record_account_decision(leader_account, request.user, True, decision_remark)

        return JsonResponse({
            'success': True,
            'approved_by': str(request.user),
            'message': 'Leader account approved successfully.'
        })

    except UserType.DoesNotExist:
        return JsonResponse({'error': 'Leader account not found.'}, status=404)
    except Exception as error:
        return JsonResponse({
            'error': str(error)
        }, status=500)


@login_required
@require_POST
def reject_leader(request, id):
    if not has_permission(request.user, 'approve_accounts'):
        return JsonResponse({'success': False, 'message': 'You are not allowed to reject leader accounts.'}, status=403)
    decision_remark, remark_error = read_decision_remark(request, is_required=True)
    if remark_error:
        return JsonResponse({'success': False, 'message': remark_error}, status=400)
    try:
        # Only leader accounts can be deactivated here
        account = UserType.objects.get(id=id, type='LE')

        if not may_act_on_campus(request.user, account.campus_id):
            return JsonResponse({'success': False, 'message': OTHER_CAMPUS_REFUSAL}, status=403)
        account.is_active = False
        account.is_active_leader = False
        account.save()
        record_account_decision(account, request.user, False, decision_remark)
        return JsonResponse({'success': True, 'message': 'Leader account rejected successfully.'})
    except UserType.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Record not found'}, status=404)
    except Exception as error:
        return JsonResponse({'success': False, 'message': str(error)}, status=500)


@login_required
def getcampuses(request):
    try:
        user = request.user
        return JsonResponse({'status':'success', 'campus':user.campus.name,'id': user.campus.id})
    except Exception as error:
        return JsonResponse({'status':'error', 'message':str(error)})
