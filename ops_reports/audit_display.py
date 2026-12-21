"""
Turns stored audit entries (model names, row numbers, field names) into wording a person can read.
Nothing stored is changed; records that no longer exist keep their number.
"""
from django.contrib.auth import get_user_model

from cashier.models import Cashier, Matrix

ACTION_LABELS = {
    'send_teams_test': 'Sent Teams test message',
    'send_teams_alerts': 'Sent alerts to Teams',
    'delete_issue': 'Deleted an issue',
    'sign_in': 'Signed in',
    'sign_in_failed': 'Failed sign-in',
    'update_teams_alerts': 'Changed Teams alert settings',
    'update_maintenance': 'Changed maintenance mode',
    'create_issue': 'Raised an issue',
    'update_issue': 'Updated an issue',
    'create_backup': 'Took a database backup',
    'password_reset_request': 'Asked for a password reset link',
    'password_reset_complete': 'Completed a password reset',
    'approve': 'Approved booking', 'reject': 'Rejected booking', 'update_amount': 'Changed amount released',
    'update_subsidy': 'Changed subsidy amount', 'update_remarks': 'Changed remarks', 'update_fare': 'Changed fare',
    'create_fare': 'Added fare', 'update_role': 'Changed account access', 'backup_now': 'Took a backup',
    'restore_backup': 'Restored a backup', 'update_maintenance': 'Changed maintenance mode',
    'update_permission': 'Changed a permission', 'create_data': 'Added a list entry', 'update_data': 'Changed a list entry',
    'delete_data': 'Deleted a list entry',
    # 1.24.42: plain wording for the trip, member, email and account entries
    'create_booking': 'Booked a trip', 'create_voucher': 'Voucher made', 'add_trip_member': 'Put a member on a trip',
    'add_trip_photo': 'Uploaded a trip photo', 'add_remark': 'Wrote a remark', 'update_remark': 'Reworded a remark', 'add_member': 'Added a member', 'update_member_contact': 'Changed a member mobile number or email', 'remove_member': 'Removed a member',
    'invite_sign_up': 'Signed up through an invite link', 'approve_invite_sign_up': 'Approved an invite sign-up',
    'decline_invite_sign_up': 'Declined an invite sign-up', 'send_email': 'Sent an email', 'export_download': 'Downloaded a file',
    'create_account': 'Created an account', 'run_endpoint_checks': 'Checked the endpoints', 'sign_out': 'Signed out',
    'leader_account_approved': 'Approved a leader account', 'leader_account_rejected': 'Rejected a leader account',
}
FIELD_LABELS = {
    'approved_by_id': 'Approved by', 'rejected': 'Rejected', 'subsidy_amount': 'Subsidy amount',
    'amount_released': 'Amount released', 'remarks': 'Remarks', 'peso_price': 'Fare (PHP)', 'type': 'Account type',
    'is_active': 'Active', 'is_superuser': 'Administrator', 'is_enabled': 'Maintenance on', 'message': 'Message',
    'expected_back': 'Expected back', 'file': 'File', 'safety_backup': 'Safety backup',
}


def _person_name(user):
    return user.get_full_name().strip() or user.email or user.get_username()


def _ids_of(entries, model_name):
    return {int(entry.object_id) for entry in entries if entry.model == model_name and entry.object_id.isdigit()}


def _describe_trip(trip):
    leader = _person_name(trip.leader) if trip.leader else 'Unknown leader'
    campus = f', {trip.campus}' if trip.campus else ''
    return f'Trip of {leader}, {trip.date:%d %b %Y}{campus}'


def _describe_fare(fare):
    parts = [str(part) for part in (fare.campus, fare.city, fare.vehicle) if part]
    return 'Fare: ' + ' / '.join(parts) if parts else f'Fare #{fare.pk}'


class AuditDescriber:
    """Looks up every record and person named by a page of entries at once, then describes each entry."""

    def __init__(self, entries):
        user_model = get_user_model()
        user_ids = _ids_of(entries, 'UserType')
        user_ids |= {entry.actor_id for entry in entries if entry.actor_id}
        for entry in entries:
            for values in (entry.old_value, entry.new_value):
                if values and values.get('approved_by_id'):
                    user_ids.add(values['approved_by_id'])
        self.people = user_model.objects.in_bulk(user_ids)
        trips = Cashier.objects.select_related('leader', 'campus').in_bulk(_ids_of(entries, 'Cashier'))
        fares = Matrix.objects.select_related('campus', 'city', 'vehicle').in_bulk(_ids_of(entries, 'Matrix'))
        self.records = {('Cashier', key): _describe_trip(trip) for key, trip in trips.items()}
        self.records.update({('Matrix', key): _describe_fare(fare) for key, fare in fares.items()})
        for key in _ids_of(entries, 'UserType'):
            if key in self.people:
                self.records[('UserType', key)] = f'Account: {_person_name(self.people[key])} ({self.people[key].email})'
        self.account_types = dict(user_model._meta.get_field('type').choices or [])

    def actor_label(self, entry):
        person = self.people.get(entry.actor_id)
        return _person_name(person) if person else entry.actor_email or 'System'

    def action(self, entry):
        return ACTION_LABELS.get(entry.action, entry.action.replace('_', ' ').capitalize())

    def record(self, entry):
        if entry.object_id.isdigit():
            described = self.records.get((entry.model, int(entry.object_id)))
            if described:
                return described
        model_label = {'Cashier': 'Trip', 'Matrix': 'Fare', 'UserType': 'Account', 'MaintenanceSetting': 'Maintenance mode',
                       'RolePermission': 'Role permission', 'UserPermission': 'Person permission'}.get(entry.model, entry.model)
        if entry.model == 'MaintenanceSetting' or not entry.object_id:
            return model_label
        return f'{model_label} #{entry.object_id}' if entry.object_id.isdigit() else f'{model_label}: {entry.object_id}'

    def values(self, stored_values):
        if not stored_values:
            return stored_values
        return {FIELD_LABELS.get(field, field): self._value(field, value) for field, value in stored_values.items()}

    def _value(self, field, value):
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        if field == 'approved_by_id' and value is not None:
            person = self.people.get(value)
            return _person_name(person) if person else f'Account #{value}'
        if field == 'type':
            return self.account_types.get(value, value)
        return value
