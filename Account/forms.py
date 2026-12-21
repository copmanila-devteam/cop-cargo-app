from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from django.contrib.auth import authenticate

from cashier.models import Campus

from .models import UserType

from django import forms


class RegistrationForm(UserCreationForm):

    email = forms.EmailField(label='Email Address', widget=forms.EmailInput(attrs={'placeholder':'Ex. juandelacruz@gmail.com'}))

    go_group_id = forms.CharField(label='Go Group ID (Optional)', max_length=8, required=False, widget=forms.TextInput(attrs={'placeholder':'Ex. 12345678'}))

    # The new Leader picks their own campus, so the Pastor of that campus is the one who approves the account.
    campus = forms.ModelChoiceField(label='Campus', queryset=Campus.objects.filter(is_hidden=False).order_by('name'), empty_label='Choose your campus',
                                    error_messages={'required': 'Please choose your campus', 'invalid_choice': 'Please choose a campus from the list'})


    class Meta:

        model = UserType

        fields = ['go_group_id','first_name','last_name', 'email', 'campus', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Names were always checked in clean(); marking them required also gives them the required mark and glow on the page.
        self.fields['first_name'].required = True
        self.fields['first_name'].error_messages['required'] = 'First Name is required'
        self.fields['last_name'].required = True
        self.fields['last_name'].error_messages['required'] = 'Last Name is required'

    def clean_go_group_id(self):
        """Optional: blank means no Go Group yet. When given it must be a whole number inside the allowed range."""
        raw_group_id = (self.cleaned_data.get('go_group_id') or '').strip()
        if not raw_group_id:
            return None
        if not raw_group_id.isdigit():
            raise forms.ValidationError('Go Group ID must contain digits only')
        group_id = int(raw_group_id)
        if not 1000 <= group_id <= 99999999:
            raise forms.ValidationError('Go Group ID must be between 1000 and 99999999')
        return group_id

    def clean_first_name(self):

        first_name = self.cleaned_data.get('first_name')


        if first_name:

            first_name = first_name.capitalize()


        return first_name


    def clean_last_name(self):

        last_name = self.cleaned_data.get('last_name')


        if last_name:

            last_name = last_name.capitalize()


        return last_name

    def clean(self):

        cleaned_data = super().clean()

        go_group_id = cleaned_data.get('go_group_id')

        first_name = cleaned_data.get('first_name')

        last_name = cleaned_data.get('last_name')


        if go_group_id is not None and UserType.objects.filter(go_group_id=go_group_id).exists():

            self.add_error('go_group_id', 'Go Group ID already taken')


            self.add_error('password2','Incorrect Password confirmation')


        if not first_name:

            self.add_error('first_name', 'First Name is required')

        elif not last_name:

            self.add_error('last_name', 'Last Name is required')


        return cleaned_data


class LoginForm(AuthenticationForm):


    username = forms.CharField(widget=forms.EmailInput(attrs={'class': 'form-control'}))

    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))


    def clean(self):

        cleaned_data = super().clean()

        username = cleaned_data.get('username')

        password = cleaned_data.get('password')


        # Check if username exists in your custom UserType model

        if not UserType.objects.filter(email=username).exists():

            self.add_error('username', 'No user found with this username')


        user = authenticate(username=username, password=password)

        if user is None or user.is_active == False:

            raise forms.ValidationError("Invalid username or password")

        elif user.is_active_leader == False and user.type == 'LE':

            raise forms.ValidationError("Please contact your pastor for Account approval")


        self.user = user

        return cleaned_data
