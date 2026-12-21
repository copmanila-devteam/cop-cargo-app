"""Create an Account: the new Leader chooses a campus, required fields are marked, Login here is bold."""
import json
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse

from Account.forms import RegistrationForm
from Account.models import UserType
from cashier.models import Campus

from .tests_optional_fields import BREVO_TEST_SETTINGS, fake_brevo_response

STRONG_PASSWORD = 'Str0ng!Pass-word'


class RegisterCampusTests(TestCase):
    def setUp(self):
        self.main_campus, _ = Campus.objects.get_or_create(pk=1, defaults={'name': 'Campus Main'})
        self.north_campus = Campus.objects.create(name='Campus North')

    def registration_data(self, **changes):
        data = {'email': 'new.leader@example.com', 'first_name': 'ana', 'last_name': 'cruz', 'go_group_id': '',
                'campus': self.north_campus.pk, 'password1': STRONG_PASSWORD, 'password2': STRONG_PASSWORD}
        data.update(changes)
        return data

    def test_campus_is_required_and_must_be_on_the_list(self):
        self.assertEqual(RegistrationForm(self.registration_data(campus='')).errors['campus'], ['Please choose your campus'])
        self.assertEqual(RegistrationForm(self.registration_data(campus=99999)).errors['campus'], ['Please choose a campus from the list'])

    @override_settings(**BREVO_TEST_SETTINGS)
    @patch('urllib.request.urlopen')
    def test_new_leader_is_saved_on_the_chosen_campus(self, mock_urlopen):
        mock_urlopen.return_value = fake_brevo_response()
        response = self.client.post(reverse('register'), data=json.dumps(self.registration_data()), content_type='application/json', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.json()['status'], 'success', response.content)
        leader = UserType.objects.get(email='new.leader@example.com')
        self.assertEqual((leader.campus, leader.type), (self.north_campus, 'LE'))

    def test_missing_campus_comes_back_as_a_field_error(self):
        response = self.client.post(reverse('register'), data=json.dumps(self.registration_data(campus=None)), content_type='application/json', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.json()['status'], 'error forms')
        self.assertEqual(response.json()['messages']['campus'][0]['message'], 'Please choose your campus')
        self.assertFalse(UserType.objects.filter(email='new.leader@example.com').exists())

    def test_page_lists_the_campuses_and_marks_required_fields(self):
        page = self.client.get(reverse('register')).content.decode()
        self.assertIn('<option value="" selected>Choose your campus</option>', page)
        self.assertLess(page.index('>Campus Main</option>'), page.index('>Campus North</option>'))
        self.assertIn('data-register-target="campusErrors"', page)
        for required_field in ('email', 'first_name', 'last_name', 'campus', 'password1', 'password2'):
            field_tag = page[page.index(f'name="{required_field}"') - 300:page.index(f'name="{required_field}"') + 300]
            self.assertIn('required', field_tag, required_field)
        go_group_tag = page[page.index('name="go_group_id"'):page.index('>', page.index('name="go_group_id"'))]
        self.assertNotIn('required', go_group_tag)

    def test_glow_bold_login_and_the_script_sends_the_campus(self):
        page = self.client.get(reverse('register')).content.decode()
        self.assertIn('.input-group select[required]:invalid', page)
        self.assertIn('class="login-link">Login here</a>', page)
        self.assertIn('font-weight: 700;', page)
        self.assertIn('data-action="submit->register#registerLeader" novalidate', page)
        script = (Path(settings.BASE_DIR) / 'static' / 'js' / 'register.js').read_text(encoding='utf-8')
        self.assertIn("campus: $('#id_campus[name=\"campus\"]').val(),", script)
        self.assertIn("errorFields['campus']", script)
