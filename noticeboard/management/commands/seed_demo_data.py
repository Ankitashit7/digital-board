from datetime import timedelta

# pyrefly: ignore[missing-import]
from django.core.management.base import BaseCommand
# pyrefly: ignore[missing-import]
from django.utils import timezone

from noticeboard.models import Department, DisplayDevice, Feedback, Notice, User


class Command(BaseCommand):
    help = 'Seed initial departments, demo users, sample notices, display boards, and feedback.'

    def handle(self, *args, **options):
        departments_data = [
            ('CSE', 'Computer Science & Engineering'),
            ('ECE', 'Electronics & Communication Engineering'),
            ('IT', 'Information Technology'),
            ('ME', 'Mechanical Engineering'),
            ('CE', 'Civil Engineering'),
        ]
        dept_map = {}
        for code, name in departments_data:
            dept, _ = Department.objects.get_or_create(
                department_code=code,
                defaults={'department_name': name},
            )
            dept_map[code] = dept

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@college.edu',
                'first_name': 'College',
                'last_name': 'Administrator',
                'role': User.ROLE_ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'department': dept_map['CSE'],
            },
        )
        if created:
            admin_user.set_password('Admin@123')
            admin_user.save()

        student_user, created = User.objects.get_or_create(
            username='ankita',
            defaults={
                'email': 'ankita.shit@college.edu',
                'first_name': 'Ankita',
                'last_name': 'Shit',
                'roll_no': '13000124137',
                'role': User.ROLE_STUDENT,
                'department': dept_map['CSE'],
            },
        )
        if created:
            student_user.set_password('Student@123')
            student_user.save()

        now = timezone.now()
        sample_notices = [
            {
                'title': 'Semester Examination Routine Published (CSE 4th Semester)',
                'description': (
                    'All students of CSE 4th Semester are informed that the end-semester examination '
                    'routine has been finalized. Theory exams begin on 15 December 2026 at 10:00 AM. '
                    'Carry your valid College ID card and Admit Card to the examination hall.'
                ),
                'category': 'Examination',
                'department': dept_map['CSE'],
                'priority': Notice.PRIORITY_URGENT,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now - timedelta(hours=3),
                'expiry_date': now + timedelta(days=20),
            },
            {
                'title': 'Campus Placement Drive — TCS & Infosys Pre-Placement Talk',
                'description': (
                    'Final-year students from CSE, IT, and ECE are invited to attend the Pre-Placement '
                    'Orientation in the Main Auditorium on Friday at 11:00 AM. Formal dress code is mandatory.'
                ),
                'category': 'Placement',
                'department': None,
                'priority': Notice.PRIORITY_IMPORTANT,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now - timedelta(days=1),
                'expiry_date': now + timedelta(days=14),
            },
            {
                'title': 'Workshop on Full-Stack Web Development with Python & Django',
                'description': (
                    'The Department of Computer Science & Engineering is organizing a 2-day hands-on '
                    'workshop covering Django, MySQL, and REST APIs in CSE Lab-2.'
                ),
                'category': 'Events',
                'department': dept_map['CSE'],
                'priority': Notice.PRIORITY_NORMAL,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now - timedelta(days=2),
                'expiry_date': now + timedelta(days=10),
            },
            {
                'title': 'Winter Vacation & Library Book Return Notice',
                'description': (
                    'All students are requested to clear pending library dues and return overdue books '
                    'before the winter recess begins.'
                ),
                'category': 'Holiday',
                'department': None,
                'priority': Notice.PRIORITY_NORMAL,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now - timedelta(days=1),
                'expiry_date': now + timedelta(days=25),
            },
            {
                'title': 'Previous Semester Internal Assessment Submission (Expired Demo)',
                'description': 'This notice demonstrates automatic expiry hiding from active boards.',
                'category': 'Academic',
                'department': dept_map['CSE'],
                'priority': Notice.PRIORITY_NORMAL,
                'status': Notice.STATUS_PUBLISHED,
                'publish_date': now - timedelta(days=30),
                'expiry_date': now - timedelta(days=5),
            },
        ]

        created_notices = []
        for item in sample_notices:
            notice, _ = Notice.objects.get_or_create(
                title=item['title'],
                defaults={**item, 'created_by': admin_user},
            )
            created_notices.append(notice)

        DisplayDevice.objects.get_or_create(
            device_name='Main Lobby Display',
            defaults={
                'location': 'Administrative Block — Ground Floor',
                'screen_status': DisplayDevice.STATUS_ONLINE,
                'rotation_seconds': 8,
            },
        )
        DisplayDevice.objects.get_or_create(
            device_name='CSE Block Corridor Screen',
            defaults={
                'location': 'CSE Building — 2nd Floor',
                'department': dept_map['CSE'],
                'screen_status': DisplayDevice.STATUS_ONLINE,
                'rotation_seconds': 8,
            },
        )

        if created_notices:
            Feedback.objects.get_or_create(
                user=student_user,
                notice=created_notices[0],
                defaults={
                    'rating': 5,
                    'comments': 'Clear timetable details and easy to read on mobile and lobby screen.',
                },
            )

        self.stdout.write(self.style.SUCCESS('Demo data seeded successfully.'))
