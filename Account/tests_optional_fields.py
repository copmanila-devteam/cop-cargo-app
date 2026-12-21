import json
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from Account.forms import RegistrationForm
from Account.models import UserType
from Account.tests import BREVO_TEST_SETTINGS, fake_brevo_response
from cashier.models import Campus, Cashier


class OptionalGoGroupTests(TestCase):
    def setUp(self):
        self.campus, _ = Campus.objects.get_or_create(pk=1, defaults={'name': 'Main'})

    def test_accounts_without_a_go_group_can_exist_side_by_side(self):
        first = UserType.objects.create_user(email='pastor.one@example.com', password='Passw0rd!x', campus=self.campus, type='PTR')
        second = UserType.objects.create_user(email='cashier.one@example.com', password='Passw0rd!x', campus=self.campus, type='FI')
        self.assertIsNone(first.go_group_id)
        self.assertIsNone(second.go_group_id)

    def test_a_go_group_that_is_given_must_still_be_unique(self):
        UserType.objects.create_user(email='leader.one@example.com', password='Passw0rd!x', campus=self.campus, go_group_id=12345)
        with self.assertRaises(Exception):
            UserType.objects.create_user(email='leader.two@example.com', password='Passw0rd!x', campus=self.campus, go_group_id=12345)

    def registration_data(self, **changes):
        data = {'email': 'new.leader@example.com', 'first_name': 'ana', 'last_name': 'cruz',
                'password1': 'Str0ng!Pass-word', 'password2': 'Str0ng!Pass-word', 'go_group_id': '', 'campus': self.campus.pk}
        data.update(changes)
        return data

    def test_registration_form_accepts_a_blank_go_group(self):
        form = RegistrationForm(self.registration_data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.cleaned_data['go_group_id'])

    def test_registration_form_still_rejects_a_bad_or_taken_go_group(self):
        UserType.objects.create_user(email='taken@example.com', password='Passw0rd!x', campus=self.campus, go_group_id=54321)
        self.assertIn('go_group_id', RegistrationForm(self.registration_data(go_group_id='54321')).errors)
        self.assertIn('go_group_id', RegistrationForm(self.registration_data(go_group_id='12ab')).errors)
        self.assertIn('go_group_id', RegistrationForm(self.registration_data(go_group_id='12')).errors)

    @override_settings(**BREVO_TEST_SETTINGS)
    @patch('urllib.request.urlopen')
    def test_ajax_registration_works_without_a_go_group(self, mock_urlopen):
        mock_urlopen.return_value = fake_brevo_response()
        response = self.client.post('/register/', data=json.dumps(self.registration_data(go_group_id=None)),
                                    content_type='application/json', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.json()['status'], 'success', response.content)
        self.assertIsNone(UserType.objects.get(email='new.leader@example.com').go_group_id)


class OptionalPlateNumberTests(TestCase):
    def test_plate_number_may_be_blank_but_a_given_plate_is_checked(self):
        plate_field = Cashier._meta.get_field('plate_num')
        self.assertTrue(plate_field.blank)
        self.assertEqual(plate_field.clean('', None), '')
        self.assertEqual(plate_field.clean('ABC123', None), 'ABC123')
        with self.assertRaises(ValidationError):
            plate_field.clean('12-AB', None)
