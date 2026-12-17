from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from records.models import Enrollment
from registration.models import Plan
from .models import RegistrationVerification


class RegistrationVerificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed', verbosity=0)
        call_command('seed_attendance', verbosity=0)
        cls.advisor = User.objects.get(username='advisor1')
        cls.student = User.objects.get(username='student1')
        cls.plan = Plan.objects.get(student=cls.student)

    def setUp(self):
        self.client.force_login(self.advisor)
        self.url = reverse('confirm_registration', args=[self.plan.pk])

    def test_pages(self):
        self.assertContains(self.client.get(reverse('attendance_sections')), 'Mona Ali')
        self.assertContains(self.client.get(reverse('verify_registration', args=[self.plan.pk])), 'Supervised face check')

    def test_confirmation_once(self):
        data = {'method':'FACE', 'label':'Mona Ali', 'confidence':'0.97', 'checked':'yes'}
        self.client.post(self.url, data)
        self.client.post(self.url, data)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status, 'CONFIRMED')
        self.assertEqual(RegistrationVerification.objects.filter(plan=self.plan).count(), 1)
        self.assertTrue(Enrollment.objects.filter(student=self.student, term=self.plan.term, course__code='CS201', status='IN_PROGRESS').exists())

    def test_wrong_match_and_missing_attestation(self):
        for data in [{'method':'FACE','checked':'yes','label':'Other','confidence':'0.99'}, {'method':'FACE','checked':'yes','label':'Mona Ali','confidence':'NaN'}, {'method':'MANUAL'}]:
            self.client.post(self.url, data)
        self.assertFalse(RegistrationVerification.objects.exists())

    def test_student_and_unassigned_advisor_denied(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.url, {'method':'MANUAL','checked':'yes'}).status_code, 403)
        other = User.objects.create_user(username='other_advisor', role='ADVISOR')
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url, {'method':'MANUAL','checked':'yes'}).status_code, 404)

    def test_manual(self):
        self.client.post(self.url, {'method':'MANUAL','checked':'yes'})
        self.assertEqual(RegistrationVerification.objects.get(plan=self.plan).method, 'MANUAL')

    def test_full_section(self):
        section = self.plan.items.first().section
        section.capacity = 0
        section.save()
        self.client.post(self.url, {'method':'MANUAL','checked':'yes'})
        self.assertFalse(RegistrationVerification.objects.exists())


    def test_student_self_checkin(self):
        self.student.set_password('demo-test-only-password')
        self.student.save()
        self.client.force_login(self.student)
        url = reverse('student_attendance')
        self.assertContains(self.client.get(url), 'Confirm attendance')
        self.client.post(url, {'checked': 'yes', 'password': 'wrong'})
        self.assertFalse(RegistrationVerification.objects.filter(plan=self.plan).exists())
        data = {'checked': 'yes', 'password': 'demo-test-only-password'}
        self.client.post(url, data)
        self.client.post(url, data)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status, 'CONFIRMED')
        verification = RegistrationVerification.objects.get(plan=self.plan)
        self.assertEqual(verification.method, 'SELF')
        self.assertEqual(verification.verified_by, self.student)
        self.assertTrue(Enrollment.objects.filter(student=self.student, term=self.plan.term, status='IN_PROGRESS').exists())

    def test_self_checkin_requires_approval(self):
        self.student.set_password('demo-test-only-password')
        self.student.save()
        self.plan.status = Plan.Status.SUBMITTED
        self.plan.save()
        self.client.force_login(self.student)
        self.client.post(reverse('student_attendance'), {'checked': 'yes', 'password': 'demo-test-only-password'})
        self.assertFalse(RegistrationVerification.objects.filter(plan=self.plan).exists())
