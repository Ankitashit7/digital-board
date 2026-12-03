import shutil
import tempfile
from datetime import timedelta

# pyrefly: ignore[missing-import]
from django.core.files.uploadedfile import SimpleUploadedFile
# pyrefly: ignore[missing-import]
from django.test import TestCase, TransactionTestCase, override_settings
# pyrefly: ignore[missing-import]
from django.urls import reverse
# pyrefly: ignore[missing-import]
from django.utils import timezone

from noticeboard.models import Department, DisplayDevice, Feedback, Notice, User


TEMP_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class DigitalNoticeBoardTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.cse = Department.objects.create(department_code='CSE', department_name='Computer Science & Engineering')
        self.ece = Department.objects.create(department_code='ECE', department_name='Electronics & Communication')

        self.admin = User.objects.create_user(
            username='admin_user',
            email='admin@test.edu',
            password='Password@123',
            role=User.ROLE_ADMIN,
            is_staff=True,
        )
        self.student = User.objects.create_user(
            username='student_user',
            email='student@test.edu',
            password='Password@123',
            role=User.ROLE_STUDENT,
            department=self.cse,
            roll_no='13000124137',
        )
        self.device = DisplayDevice.objects.create(
            device_name='Lobby Screen',
            location='Main Entrance',
            screen_status=DisplayDevice.STATUS_ONLINE,
        )

    def test_student_registration_creates_account(self):
        resp = self.client.post(
            reverse('register'),
            {
                'username': 'new_student',
                'first_name': 'Riya',
                'last_name': 'Sen',
                'email': 'riya@test.edu',
                'roll_no': '13000124199',
                'department': self.cse.id,
                'password1': 'StrongPass@123',
                'password2': 'StrongPass@123',
            },
        )
        self.assertRedirects(resp, reverse('student_dashboard'))
        self.assertTrue(User.objects.filter(username='new_student', role=User.ROLE_STUDENT).exists())

    def test_login_invalid_password_shows_error(self):
        resp = self.client.post(reverse('login'), {'username': 'student_user', 'password': 'WrongPassword'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Please enter a correct username and password')

    def test_admin_login_redirects_to_admin_dashboard(self):
        resp = self.client.post(reverse('login'), {'username': 'admin_user', 'password': 'Password@123'}, follow=True)
        self.assertContains(resp, 'Administrator Control Panel')

    def test_student_cannot_access_admin_url(self):
        self.client.login(username='student_user', password='Password@123')
        resp = self.client.get(reverse('admin_dashboard'))
        self.assertRedirects(resp, reverse('student_dashboard'))

    def test_admin_can_add_edit_delete_notice_and_upload_pdf(self):
        self.client.login(username='admin_user', password='Password@123')
        pdf = SimpleUploadedFile('exam_routine.pdf', b'%PDF-1.4 sample content', content_type='application/pdf')
        now = timezone.now()

        add_resp = self.client.post(
            reverse('add_notice'),
            {
                'title': 'Semester Exam Routine',
                'description': 'Routine for CSE 4th semester.',
                'category': 'Examination',
                'department': self.cse.id,
                'priority': Notice.PRIORITY_IMPORTANT,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now.strftime('%Y-%m-%dT%H:%M'),
                'expiry_date': (now + timedelta(days=5)).strftime('%Y-%m-%dT%H:%M'),
                'attachment': pdf,
            },
        )
        self.assertRedirects(add_resp, reverse('admin_dashboard'))
        notice = Notice.objects.get(title='Semester Exam Routine')
        self.assertTrue(notice.attachment.name.endswith('.pdf'))

        # Edit notice
        edit_resp = self.client.post(
            reverse('edit_notice', args=[notice.pk]),
            {
                'title': 'Updated Exam Routine',
                'description': 'Updated routine details.',
                'category': 'Examination',
                'department': self.cse.id,
                'priority': Notice.PRIORITY_URGENT,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now.strftime('%Y-%m-%dT%H:%M'),
                'expiry_date': (now + timedelta(days=5)).strftime('%Y-%m-%dT%H:%M'),
            },
        )
        self.assertRedirects(edit_resp, reverse('admin_dashboard'))
        notice.refresh_from_db()
        self.assertEqual(notice.title, 'Updated Exam Routine')

        # Delete notice
        del_resp = self.client.post(reverse('delete_notice', args=[notice.pk]))
        self.assertRedirects(del_resp, reverse('admin_dashboard'))
        self.assertFalse(Notice.objects.filter(pk=notice.pk).exists())

    def test_search_and_expired_notice_hiding(self):
        now = timezone.now()
        Notice.objects.create(
            title='Active Robotics Seminar',
            description='Join robotics workshop.',
            category='Events',
            department=self.cse,
            created_by=self.admin,
            priority=Notice.PRIORITY_NORMAL,
            status=Notice.STATUS_PUBLISHED,
            publish_date=now - timedelta(hours=1),
            expiry_date=now + timedelta(days=3),
        )
        Notice.objects.create(
            title='Expired Old Circular',
            description='Should not appear on student dashboard or display board.',
            category='General',
            department=self.cse,
            created_by=self.admin,
            priority=Notice.PRIORITY_URGENT,
            status=Notice.STATUS_PUBLISHED,
            publish_date=now - timedelta(days=10),
            expiry_date=now - timedelta(days=1),
        )

        self.client.login(username='student_user', password='Password@123')
        resp = self.client.get(reverse('student_dashboard'), {'q': 'Robotics'})
        self.assertContains(resp, 'Active Robotics Seminar')
        self.assertNotContains(resp, 'Expired Old Circular')

        # Public display board & JSON API also hide expired notice
        board_resp = self.client.get(reverse('display_board'))
        self.assertEqual(board_resp.status_code, 200)
        api_resp = self.client.get(reverse('display_notices_api'))
        self.assertEqual(api_resp.status_code, 200)
        titles = [n['title'] for n in api_resp.json()['notices']]
        self.assertIn('Active Robotics Seminar', titles)
        self.assertNotIn('Expired Old Circular', titles)

    def test_student_can_submit_feedback(self):
        now = timezone.now()
        notice = Notice.objects.create(
            title='Campus Wi-Fi Upgrade',
            description='Maintenance tonight.',
            category='General',
            created_by=self.admin,
            publish_date=now - timedelta(hours=1),
        )
        self.client.login(username='student_user', password='Password@123')
        resp = self.client.post(
            reverse('feedback'),
            {'notice': notice.id, 'rating': 5, 'comments': 'Very helpful update!'},
        )
        self.assertRedirects(resp, reverse('feedback'))
        self.assertTrue(Feedback.objects.filter(user=self.student, notice=notice).exists())


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class DownloadAttachmentTests(TransactionTestCase):
    def test_download_attachment_tracks_count(self):
        cse = Department.objects.create(department_code='CSE', department_name='Computer Science & Engineering')
        admin = User.objects.create_user(
            username='admin_dl',
            email='admindl@test.edu',
            password='Password@123',
            role=User.ROLE_ADMIN,
            is_staff=True,
        )
        pdf = SimpleUploadedFile('syllabus.pdf', b'%PDF-1.4 syllabus content', content_type='application/pdf')
        notice = Notice.objects.create(
            title='CSE Syllabus',
            description='Updated syllabus.',
            category='Academic',
            department=cse,
            created_by=admin,
            publish_date=timezone.now() - timedelta(hours=1),
            attachment=pdf,
        )
        dl_resp = self.client.get(reverse('download_attachment', args=[notice.pk]))
        self.assertEqual(dl_resp.status_code, 200)
        content = b''.join(dl_resp.streaming_content)
        dl_resp.close()
        self.assertEqual(content, b'%PDF-1.4 syllabus content')
        notice.refresh_from_db()
        self.assertEqual(notice.download_count, 1)
