import re
from django.utils import timezone
from .calendar_weeks import calendar_week_choices, current_week_name

from django import forms

from django.contrib.auth.models import User

from django.contrib.auth import authenticate

from django.contrib.auth.hashers import make_password

from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from django.core.validators import MinValueValidator, MaxValueValidator

from django import forms

from django.core.exceptions import ValidationError

from django.db.models import Q, F

from .models import Cashier, Attendees, SubsidyType,Campus, Vehicle, ServiceSchedule, City, LeadersAttendees, InviteClaim

from .utils import schedules_for_campus

from django.db.models import Case, When, Value, IntegerField
from django.db.models.functions import Lower


# Main, South, East and North go first in the campus and origin dropdowns; the rest follow A-Z.
AREA_ORDER = ('Main', 'South', 'East', 'North')


def area_priority(match):
    return Case(
        *[When(match(area), then=Value(rank)) for rank, area in enumerate(AREA_ORDER)],
        default=Value(len(AREA_ORDER)),
        output_field=IntegerField(),
    )


def campus_is(area):
    # "Main", "Campus Main" or "Main Campus"
    return Q(name__iexact=area) | Q(name__iexact=f'Campus {area}') | Q(name__iexact=f'{area} Campus')


def city_is(area):
    # "Main" or "Main (Tondo)"
    return Q(name__iexact=area) | Q(name__istartswith=f'{area} (')


class MultipleFileInput(forms.ClearableFileInput):

    allow_multiple_selected = True


class CashierEntryForm(forms.ModelForm):
    # 20261022: Special Events are now part of the Service Schedule options (see schedules_for_campus)
    service_schedule = forms.ModelChoiceField(
        queryset=ServiceSchedule.objects.none(),
        required=True,
        label='Service Schedule',
        empty_label='Select Service Schedule',
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_service_schedule'})
    )

    campus = forms.ModelChoiceField(
        required=True,
        empty_label='Select COP Campus',
        queryset=Campus.objects.filter(is_hidden=False).annotate(
            priority=area_priority(campus_is),
            lower_name=Lower('name'),
        ).order_by('priority', 'lower_name'),
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'id_campus'
        })
    )

    start_location = forms.ModelChoiceField(
        required=True,
        empty_label='Select Origin',
        label='Origin',
        queryset=City.objects.filter(is_hidden=False).annotate(
            priority=area_priority(city_is),
            lower_name=Lower('name'),
        ).order_by('priority', 'lower_name'),
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_start_location'}),
    )


    subsidy_type = forms.ModelChoiceField(
        required=True,
        empty_label='Select Subsidy type',
        label="Subsidy Type",
        queryset=SubsidyType.objects.filter(is_hidden=False),
        widget=forms.Select(attrs={'class': 'form-select'}))

    vehicle = forms.ModelChoiceField(
        required=True,
        empty_label='Select Vehicle',
        label="Vehicle Type",
        # Hide vehicles with a blank name (they showed up as an empty option)
        queryset=Vehicle.objects.filter(is_hidden=False).exclude(name__regex=r'^\s*$').annotate(
            lower_name=Lower('name')
        ).order_by('lower_name'),
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_vehicle'})
    )

    capacity=forms.IntegerField(
	required=True,
	label="Capacity",
	initial=0,
	min_value=1,
	widget=forms.NumberInput(attrs={'class':'form-control'})
    )


    # Field 3: "Dummy" field to handle the UI for photos

    # Using CharField with required=False prevents "No file submitted" errors

    photos = forms.CharField(
        required=False,
        label="Upload Receipts/Photos",
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'multiple': True,
            'accept': 'image/*',
            'id': 'id_photos',
            'required':'required',
        })
    )


    class Meta:
        model = Cashier
        # DO NOT put 'photos' in this list

        fields = ['start_location', 'campus', 'capacity','service_schedule', 'vehicle', 'subsidy_type', 'plate_num']

        widgets = {
            'plate_num': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex. ABC 123'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # FIX: Remove Service Schedule among the list of Campus
        self.fields['campus'].queryset = self.fields['campus'].queryset.exclude(name='Special Event')

        campus_id = None
        if self.data.get('campus'):
            try:
                campus_id = int(self.data.get('campus'))
            except (ValueError, TypeError):
                campus_id = None

        # Only this campus' schedules can be submitted
        if campus_id:
            self.fields['service_schedule'].queryset = schedules_for_campus(campus_id)


class PassengerForm(forms.Form):


    cop_id = forms.IntegerField(

    required=False,

    label="COP ID",

    max_value=999999,

    widget=forms.NumberInput(attrs={

        'class': 'form-control',

        'placeholder': 'Leave blank if the member has no COP ID',

        'id': 'id_cop_id',

        'oninput': 'javascript: if (this.value.length > 6) this.value = this.value.slice(0, 6);'

    }),

    error_messages={

        'max_value': 'COP ID cannot exceed 6 digits.',

    })


    first_name = forms.CharField(

        max_length=100,

        widget=forms.TextInput(attrs={

            'class': 'form-control',

            'placeholder': 'First Name',

            'id': 'id_first_name'

        })

    )

    middle_name = forms.CharField(

        max_length=100,

        required=False,

        widget=forms.TextInput(attrs={

            'class': 'form-control',

            'placeholder': 'Middle Name',

            'id': 'id_middle_name'

        })

    )

    last_name = forms.CharField(

        max_length=100,

        widget=forms.TextInput(attrs={

            'class': 'form-control',

            'placeholder': 'Last Name',

            'id': 'id_last_name'

        })

    )


    mobile = forms.CharField(

        max_length=20,

        required=False,

        widget=forms.TextInput(attrs={

            'class': 'form-control',

            'placeholder': '09171234567',

            'id': 'id_mobile',

            'inputmode': 'tel'

        })

    )

    email = forms.EmailField(

        max_length=254,

        required=False,

        widget=forms.EmailInput(attrs={

            'class': 'form-control',

            'placeholder': 'name@example.com',

            'id': 'id_email'

        })

    )

    def clean_cop_id(self):

        cop_id = self.cleaned_data.get('cop_id')


        # Only check if a value was actually entered

        if cop_id:

            # Check if this COP ID already exists in the database

            if Attendees.objects.filter(cop_id=int(cop_id)).exists():

                raise forms.ValidationError(

                    "This COP ID is already registered. Please use a different one."

                )

        return cop_id


class ReportFilterForm(forms.Form):

   # month_choices = []

    week_choices = []


    #month = forms.ChoiceField(choices=month_choices, widget=forms.Select(attrs={'data-cashier-table-target':'month','data-action':'change->cashier-table#getWeekandMonth'}))


    week = forms.ChoiceField(choices=week_choices, widget=forms.Select(attrs={'data-cashier-table-target':'week','data-action':'change->cashier-table#getWeekandMonth'}))


    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)


       # months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


        #self.month_choices = []

        #for month in months:

           # self.month_choices.append([month, month])


        #self.fields['month'].choices = self.month_choices


        # Monday-to-Sunday calendar weeks with their dates; the list opens on the current week
        self.week_choices = calendar_week_choices()
        self.fields['week'].initial = current_week_name()

        self.fields['week'].choices = self.week_choices


class ReportDateRangeFilterForm(forms.Form):

    start_date = forms.DateField(label='Start Date', widget=forms.DateInput(attrs={'type':'date', 'class':'form-control'}))

    end_date = forms.DateField(label='End Date', widget=forms.DateInput(attrs={'type':'date', 'class':'form-control'}))


    def clean(self):

        cleaned_data = super().clean()

        start_date = cleaned_data.get('start_date')

        end_date = cleaned_data.get('end_date')


        if start_date and end_date:

            if start_date >= end_date:

                self.add_error('start_date', 'Start Date should be before end date')

        else:

            raise forms.ValidationError('Please enter start date and end date')


        return cleaned_data


# Emmanuel Callado 2026-10-30: Public form on the Go Group invite link (no login). It saves a pending InviteClaim,
# not an Attendees row. Errors never say whether a COP ID belongs to another leader, so the public can't probe IDs.
class InviteClaimForm(forms.ModelForm):

    cop_id = forms.IntegerField(
        required=False,
        label='COP ID',
        max_value=999999,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Leave blank if the member has no COP ID',
            'oninput': 'javascript: if (this.value.length > 6) this.value = this.value.slice(0, 6);',
            'inputmode': 'numeric',
        }),
        error_messages={
            'max_value': 'COP ID cannot exceed 6 digits.',
        },
    )

    class Meta:
        model = InviteClaim
        fields = ['cop_id', 'first_name', 'middle_name', 'last_name', 'mobile', 'email']
        labels = {
            'first_name': 'First name',
            'middle_name': 'Middle name',
            'last_name': 'Last name',
            'mobile': 'Mobile number',
            'email': 'Email',
        }
        widgets = {
            # Emmanuel Callado 2026-10-30: autocomplete hints let phones/browsers fill the form in one tap
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name', 'autocomplete': 'given-name'}),
            'middle_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Middle Name', 'autocomplete': 'additional-name'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name', 'autocomplete': 'family-name'}),
            'mobile': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '09171234567', 'inputmode': 'tel', 'autocomplete': 'tel'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com', 'autocomplete': 'email'}),
        }

    def __init__(self, *args, invite=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.invite = invite
        # Fields to outline when the problem belongs to the whole sign-up (already waiting, already a member)
        self.fields_to_highlight = []

    def clean_mobile(self):
        mobile = re.sub(r'[\s\-()]', '', self.cleaned_data['mobile'])
        if not mobile:
            return ''
        # PH mobile: 09XXXXXXXXX or +639XXXXXXXXX
        if not re.fullmatch(r'(\+63|0)9\d{9}', mobile):
            raise forms.ValidationError('Enter a valid mobile number, e.g. 09171234567.')
        return mobile

    def clean(self):
        cleaned = super().clean()
        if self.invite is None:
            return cleaned

        cop_id = cleaned.get('cop_id')
        mobile = cleaned.get('mobile')
        first_name = cleaned.get('first_name')
        last_name = cleaned.get('last_name')
        pending = self.invite.claims.filter(status=InviteClaim.Status.PENDING)

        # Emmanuel Callado 2026-10-30: a family can share one mobile/email, so a shared mobile alone is fine.
        # It's a duplicate only when the same COP ID, or the same name with the same mobile, is already waiting.
        same_cop_id = cop_id is not None and pending.filter(cop_id=cop_id).exists()
        # 1.24.75: added people no longer borrow the signer's mobile, so a missing number on either side still matches.
        same_name = pending.filter(first_name__iexact=first_name, middle_name__iexact=cleaned.get('middle_name') or '',
                                   last_name__iexact=last_name)
        if mobile:
            same_name = same_name.filter(mobile__in=[mobile, ''])
        same_person = bool('mobile' in cleaned and first_name and last_name) and same_name.exists()
        if same_cop_id or same_person:
            self.fields_to_highlight = ['cop_id'] if same_cop_id else ['first_name', 'last_name']
            raise forms.ValidationError('This person has already been submitted. Please wait for your leader to confirm.')

        if cop_id is not None and LeadersAttendees.objects.filter(
                leader=self.invite.leader, attendee__cop_id=cop_id).exists():
            self.fields_to_highlight = ['cop_id']
            raise forms.ValidationError('You are already a member of this group.')

        return cleaned


class MemberContactForm(forms.Form):
    """1.24.51: the two contact details a leader may change on a member already on their list. Both may be left empty."""
    mobile = forms.CharField(max_length=20, required=False, strip=True)
    email = forms.EmailField(max_length=254, required=False)
