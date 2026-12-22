from django.db import models

from Account.models import UserType

from django.core.validators import MinValueValidator, MaxValueValidator

from django.core.validators import RegexValidator
from django.utils import timezone
import uuid


class Vehicle(models.Model):

    """Vehicle model for different types of vehicles"""

    name = models.CharField(max_length=100, null=True, blank=True)

    peso_price = models.DecimalField(max_digits=10, decimal_places=2)
    # 1.24.37: hidden choices stay in the database and in old records, but are left out of the dropdowns for new entries.
    is_hidden = models.BooleanField('Hidden from dropdowns', default=False)


    class Meta:

        db_table = 'vehicle'


    def __str__(self):

        return self.name


class Campus(models.Model):

    """Campus model for locations"""

    name = models.CharField(max_length=255, unique=True)
    # 1.24.37: hidden choices stay in the database and in old records, but are left out of the dropdowns for new entries.
    is_hidden = models.BooleanField('Hidden from dropdowns', default=False)


    class Meta:

        db_table = 'campus'

        verbose_name_plural = 'Campuses'


    def __str__(self):

        return self.name


class Event(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(max_length=200, null=True, blank=True) # FIX 10/19/2026: Updated the field type for description from Char to Texts
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    # 1.24.37: hidden choices stay in the database and in old records, but are left out of the dropdowns for new entries.
    is_hidden = models.BooleanField('Hidden from dropdowns', default=False)
    # 20261023: No campus = every campus. Trips to the campus between Start Date and End Date
    # (or on Start Date only if there's no End Date) are tagged with this Event.
    campus = models.ForeignKey(
        Campus, null=True, blank=True, on_delete=models.SET_NULL, related_name='events',
        help_text="Leave blank to run this event on every campus."
    )
    priority = models.PositiveIntegerField(
        default=0,
        help_text="Higher number = higher priority"
    ) # This field will designate the level of priority in the selection of Events, if any same day events occur

    def __str__(self):
        return f'{self.name}'

# class CampusEvent(models.Model):
#   campus =  models.ForeignKey(Campus, on_delete=models.SET_NULL, null=True, blank=True, related_name='campus')
#   event = models.ForeignKey(Campus, on_delete=models.SET_NULL, null=True, blank=True, related_name='event')
#   uuid = models.UUIDField(unique=True, primary_key=True, default=uuid.uuid4, editable=False)

#   def __str__(self):
#           return f'{self.campus__name} - {self.event__name}'

class Attendees(models.Model):

    """User model for passengers and leaders"""


    first_name = models.CharField(max_length=250)

    middle_name = models.CharField(max_length=200, blank=True, null=True)

    last_name = models.CharField(max_length=250)

    cop_id = models.IntegerField(

        validators=[

            MinValueValidator(000000),

            MaxValueValidator(999999)

        ],

        null=True,

        blank=True,

        unique=True,

        error_messages={

            'unique': "This COP ID is already registered. Please check the ID and try again."

        }

    )


    # 1.24.39: optional contact details, typed by the leader or carried over from the invite sign-up
    mobile = models.CharField(max_length=20, blank=True, default='')
    email = models.EmailField(blank=True, default='')

    class Meta:

        db_table = 'user'


    def __str__(self):

        return f"{self.first_name}  {self.middle_name} {self.last_name}"


    @property

    def full_name(self):

        return f"{self.first_name}  {self.middle_name} {self.last_name}"


class City(models.Model):
    name = models.CharField(max_length=300)
    # 1.24.37: hidden choices stay in the database and in old records, but are left out of the dropdowns for new entries.
    is_hidden = models.BooleanField('Hidden from dropdowns', default=False)

    def __str__(self):
        return f"{self.name}"

    class Meta:
        verbose_name_plural = 'Cities'


class SubsidyType(models.Model):

    name = models.CharField(max_length=200)
    # 1.24.37: hidden choices stay in the database and in old records, but are left out of the dropdowns for new entries.
    is_hidden = models.BooleanField('Hidden from dropdowns', default=False)


    def __str__(self):

        return self.name


class ServiceSchedule(models.Model):

    DAY_CHOICES = [

        ('MON', 'Monday'),

        ('TUE', 'Tuesday'),

        ('WED', 'Wednesday'),

        ('THU', 'Thursday'),

        ('FRI', 'Friday'),

        ('SAT', 'Saturday'),

        ('SUN', 'Sunday'),

    ]


    campus = models.ForeignKey(Campus, on_delete=models.CASCADE, null=True, blank=True, related_name='service_entries')

    time = models.TimeField()

    days = models.CharField(max_length=50, choices=DAY_CHOICES)
    # 1.24.37: hidden choices stay in the database and in old records, but are left out of the dropdowns for new entries.
    is_hidden = models.BooleanField('Hidden from dropdowns', default=False)


    def __str__(self):

        # This mirrors the view logic for consistency

        formatted_time = self.time.strftime("%I:%M %p")

        campus_name = self.campus.name if self.campus else "Unknown Campus"
        return f"{campus_name} | {self.get_days_display()} | {formatted_time}"


class LeadersAttendees(models.Model):

    attendee = models.ForeignKey(Attendees, on_delete=models.CASCADE, related_name='leaders_attendees')

    leader = models.ForeignKey(UserType, on_delete=models.CASCADE, related_name='leader')


# Emmanuel Callado 2026-10-30: Go Group invite link. Each leader gets one reusable link. The UUID is made
# on the server (so it can't be guessed or forged) and the leader can regenerate it to kill an old link.
class LeaderInvite(models.Model):

    leader = models.OneToOneField(UserType, on_delete=models.CASCADE, related_name='invite')

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    is_active = models.BooleanField(default=True)

    expires_at = models.DateTimeField(null=True, blank=True)  # blank = never expires

    class Meta:
        db_table = 'leader_invite'

    def is_valid(self):
        # Only approved, active leaders can collect sign-ups
        return (
            self.is_active
            and self.leader.is_active
            and self.leader.is_active_leader
            and (self.expires_at is None or self.expires_at > timezone.now())
        )

    def __str__(self):
        return f'Invite for {self.leader}'


# Emmanuel Callado 2026-10-30: What someone submits through the invite link. It waits here as PENDING and only
# becomes Attendees + LeadersAttendees when the leader approves it, so unvetted sign-ups never count toward
# the leader's members (total_members drives the 50% / 30% release in CargoView).
class InviteClaim(models.Model):

    class Status(models.TextChoices):
        PENDING = 'pending'
        SELECTED = 'selected'
        DECLINED = 'declined'

    invite = models.ForeignKey(LeaderInvite, on_delete=models.CASCADE, related_name='claims')

    cop_id = models.IntegerField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(999999)])

    first_name = models.CharField(max_length=250)

    # '' (not NULL) on purpose: CargoView finds passengers with attendee__middle_name='' and that never matches NULL
    middle_name = models.CharField(max_length=200, blank=True)

    last_name = models.CharField(max_length=250)

    # What the person typed when signing up. Since 1.24.39 an approved sign-up also copies these to the member.
    mobile = models.CharField(max_length=20, blank=True)

    email = models.EmailField(blank=True)

    attendee = models.ForeignKey(Attendees, null=True, blank=True, on_delete=models.SET_NULL, related_name='invite_claims')

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'invite_claim'
        ordering = ['created_at']

    @property
    def full_name(self):
        return ' '.join(part for part in (self.first_name, self.middle_name, self.last_name) if part)

    def __str__(self):
        return f'{self.full_name} ({self.status})'


class Cashier(models.Model):

    leader = models.ForeignKey(UserType, on_delete=models.CASCADE, related_name='led_cashier_entries')

    date = models.DateField()

    start_location = models.ForeignKey(City, on_delete=models.SET_NULL, null=True, blank=True, related_name='city_entries')

    campus = models.ForeignKey(Campus, on_delete=models.SET_NULL, null=True, blank=True, related_name='cashier_entries')

    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name='cashier_entries')

    subsidy_type = models.ForeignKey(SubsidyType, on_delete=models.CASCADE, null=True, blank=True, related_name='subsidy_types')
    capacity = models.IntegerField(validators=[MinValueValidator(1)],default=0)

    plate_regex = RegexValidator(

        regex=r'^[A-Z]{3}\d{3,4}$',

        message="Plate number must be in the format: 'ABC 123' or 'ABC 1234'"

    )

    plate_num = models.CharField(max_length=200, validators=[plate_regex],

        help_text="Format: ABC 123. Optional: leave blank when the vehicle has no plate yet.", null=False, blank=True, default="")

    # users = models.ManyToManyField(Attendees, through='CashierUsers', related_name='cashier_entries')

    approved_by = models.ForeignKey(UserType, on_delete=models.CASCADE, null=True, related_name='approved_cashier_entries')

    subsidy_amount = models.DecimalField(max_digits=12, decimal_places=2,default=0.00)

    amount_released = models.DecimalField(max_digits=12, decimal_places=2,default=0.00)


    completed = models.BooleanField(default=False)
    rejected = models.BooleanField(default=False)
    service_schedule = models.ForeignKey(ServiceSchedule, on_delete=models.CASCADE, null=True, blank=True, related_name='service_schedule')
    time_arrived = models.DateTimeField(default=timezone.now, null=True)
    remarks = models.CharField(max_length=300, blank=True)
    # The Event running on service_schedule on the trip date, so approvers can filter Special Event trips for reporting
    event = models.ForeignKey(Event, on_delete=models.SET_NULL, null=True, blank=True, related_name='event')

    class Meta:
        db_table = 'cashier'
        ordering = ['-date']
        indexes = [
            models.Index(fields=['campus', '-time_arrived'], name='idx_cash_campus_time'),
            models.Index(fields=['approved_by'], name='idx_cash_approved'),
            models.Index(fields=['-time_arrived'], name='idx_cash_time'),
            models.Index(fields=['campus', 'approved_by', '-time_arrived'], name='idx_cash_camp_appr_time'),
        ]

    def __str__(self):

        # Updated to use the leader relationship since first_name/last_name fields are gone

        return f"{self.leader.first_name} {self.leader.last_name} - {self.date}"


class Voucher(models.Model):

    cashier = models.ForeignKey(Cashier, on_delete=models.CASCADE)

    voucher_regex = RegexValidator(

        regex=r'^[a-zA-Z0-9]{7}$',

        message="Voucher code should be combination of 7 alpha and numeric characters"

    )

    voucher_code = models.CharField(max_length=150, validators=[voucher_regex], null=False)


class CargoDetails(models.Model):
    cashier = models.ForeignKey(Cashier, on_delete=models.CASCADE, related_name='cargo_cashier')
    cargo = models.ForeignKey(LeadersAttendees, on_delete=models.CASCADE, related_name='cargo_leaders_attendees')

    class Meta:
        db_table = 'cargo_details'
        verbose_name_plural = 'Cargo Details'

class CashierImage(models.Model):

    cashier = models.ForeignKey(

        Cashier,

        on_delete=models.CASCADE,

        related_name='images'

    )

    image = models.ImageField(upload_to='cashier_photos/')
    hash = models.CharField(max_length=64, unique=True, db_index=True, null=True)

    uploaded_at = models.DateTimeField(auto_now_add=True)


    def __str__(self):

        return f"Image for {self.cashier.id}"


class Matrix(models.Model):
    city = models.ForeignKey(City, on_delete=models.CASCADE, null=True, blank=True, related_name='matrix_campus')
    campus = models.ForeignKey(Campus, on_delete=models.CASCADE, null=True, blank=True, related_name='matrix_campus')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, null=True)
    peso_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    def __str__(self):

        return f'{self.campus} {self.vehicle} | {self.peso_price}'


    class Meta:
        db_table = 'Matrix'
        verbose_name ='Matrix'
        verbose_name_plural = 'Matrix Fare'


class RemarksList(models.Model):
    description = models.CharField(max_length=300, blank=True)
    user = models.ForeignKey(UserType, on_delete=models.CASCADE, null=True, blank=True, related_name='remarks_user')
    cashier = models.ForeignKey(Cashier, on_delete=models.CASCADE, null=True, blank=True, related_name='remarks_cashier')
    uuid = models.UUIDField(unique=True, primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user} {self.description}'

    class Meta:
            db_table = 'remarks_list'
            verbose_name ='Remarks List'
            verbose_name_plural = 'Remarks Lists'


class CashierUsers(models.Model):

    """Junction table linking Cashier and User with role"""

    ROLE_CHOICES = [

        ('member', 'Member'),

    ]


    cashier = models.ForeignKey(

        Cashier,

        on_delete=models.CASCADE,

        related_name='cashier_user_links'

    )

    user = models.ForeignKey(

        Attendees,

        on_delete=models.CASCADE,

        related_name='user_cashier_links'

    )

    role = models.CharField(

        max_length=50,

        choices=ROLE_CHOICES,

        default='passenger'

    )


    class Meta:

        db_table = 'cashier_users'

        unique_together = ['cashier', 'user']

        verbose_name = 'Cashier User'

        verbose_name_plural = 'Cashier Users'


    def __str__(self):

        return f"{self.user} - {self.cashier} ({self.role})"