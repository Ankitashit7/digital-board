from pathlib import Path

# pyrefly: ignore[missing-import]
from django.conf import settings
# pyrefly: ignore[missing-import]
from django.contrib.auth.models import AbstractUser
# pyrefly: ignore[missing-import]
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
# pyrefly: ignore[missing-import]
from django.db import models
# pyrefly: ignore[missing-import]
from django.db.models import Case, IntegerField, Q, Value, When
# pyrefly: ignore[missing-import]
from django.utils import timezone


class Department(models.Model):
    """Academic or administrative department (e.g., CSE, ECE, IT, ME)."""

    department_name = models.CharField(max_length=100, unique=True)
    department_code = models.CharField(max_length=20, unique=True)

    class Meta:
        ordering = ['department_name']

    def __str__(self):
        return f"{self.department_name} ({self.department_code})"


class User(AbstractUser):
    """D1: User Database storing admin and student/employee credentials and roles."""

    ROLE_ADMIN = 'admin'
    ROLE_STUDENT = 'student'
    ROLE_CHOICES = [
        (ROLE_ADMIN, 'Administrator'),
        (ROLE_STUDENT, 'Student / Employee'),
    ]

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_STUDENT)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
    )
    roll_no = models.CharField(max_length=30, blank=True)

    @property
    def is_admin_user(self):
        return self.role == self.ROLE_ADMIN or self.is_superuser or self.is_staff

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class NoticeQuerySet(models.QuerySet):
    """Reusable filters and ordering for notices."""

    def active(self, at_time=None):
        now = at_time or timezone.now()
        return self.filter(
            status=Notice.STATUS_PUBLISHED,
            publish_date__lte=now,
        ).filter(
            Q(expiry_date__isnull=True) | Q(expiry_date__gte=now)
        )

    def expired(self, at_time=None):
        now = at_time or timezone.now()
        return self.filter(expiry_date__isnull=False, expiry_date__lt=now)

    def ordered_by_priority(self):
        return self.annotate(
            priority_rank=Case(
                When(priority=Notice.PRIORITY_URGENT, then=Value(1)),
                When(priority=Notice.PRIORITY_IMPORTANT, then=Value(2)),
                When(priority=Notice.PRIORITY_NORMAL, then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            )
        ).order_by('priority_rank', '-publish_date', '-id')


class Notice(models.Model):
    """D2: Notice Database storing published and draft college notices."""

    PRIORITY_NORMAL = 'normal'
    PRIORITY_IMPORTANT = 'important'
    PRIORITY_URGENT = 'urgent'
    PRIORITY_CHOICES = [
        (PRIORITY_NORMAL, 'Normal'),
        (PRIORITY_IMPORTANT, 'Important'),
        (PRIORITY_URGENT, 'Urgent'),
    ]

    STATUS_PUBLISHED = 'published'
    STATUS_DRAFT = 'draft'
    STATUS_CHOICES = [
        (STATUS_PUBLISHED, 'Published'),
        (STATUS_DRAFT, 'Draft'),
    ]

    CATEGORY_CHOICES = [
        ('Academic', 'Academic'),
        ('Examination', 'Examination'),
        ('Events', 'Events & Seminars'),
        ('Placement', 'Training & Placement'),
        ('Holiday', 'Holiday & Circular'),
        ('Emergency', 'Emergency Alert'),
        ('General', 'General'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100, choices=CATEGORY_CHOICES, default='General')
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notices',
        help_text='Leave blank to publish for all departments.',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_notices',
    )
    attachment = models.FileField(
        upload_to='notices/',
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=['pdf', 'png', 'jpg', 'jpeg', 'webp', 'doc', 'docx']
            )
        ],
    )
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL)
    publish_date = models.DateTimeField(default=timezone.now)
    expiry_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PUBLISHED)
    view_count = models.PositiveIntegerField(default=0)
    download_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = NoticeQuerySet.as_manager()

    class Meta:
        ordering = ['-publish_date', '-id']

    @property
    def is_expired(self):
        return bool(self.expiry_date and self.expiry_date < timezone.now())

    @property
    def is_scheduled_future(self):
        return self.status == self.STATUS_PUBLISHED and self.publish_date > timezone.now()

    @property
    def is_active_now(self):
        now = timezone.now()
        if self.status != self.STATUS_PUBLISHED:
            return False
        if self.publish_date > now:
            return False
        if self.expiry_date and self.expiry_date < now:
            return False
        return True

    @property
    def effective_status_label(self):
        if self.status == self.STATUS_DRAFT:
            return 'Draft'
        if self.is_expired:
            return 'Expired'
        if self.is_scheduled_future:
            return 'Scheduled'
        return 'Active'

    @property
    def attachment_ext(self):
        if not self.attachment:
            return ''
        return Path(self.attachment.name).suffix.lower()

    @property
    def attachment_is_image(self):
        return self.attachment_ext in {'.png', '.jpg', '.jpeg', '.webp'}

    @property
    def attachment_is_pdf(self):
        return self.attachment_ext == '.pdf'

    @property
    def attachment_filename(self):
        if not self.attachment:
            return ''
        return Path(self.attachment.name).name

    def __str__(self):
        return self.title


class DisplayDevice(models.Model):
    """D3 (Device): Registered digital notice board screen terminals."""

    STATUS_ONLINE = 'online'
    STATUS_OFFLINE = 'offline'
    STATUS_MAINTENANCE = 'maintenance'
    SCREEN_STATUS_CHOICES = [
        (STATUS_ONLINE, 'Online'),
        (STATUS_OFFLINE, 'Offline'),
        (STATUS_MAINTENANCE, 'Maintenance'),
    ]

    device_name = models.CharField(max_length=100, unique=True)
    location = models.CharField(max_length=150)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='devices',
        help_text='Optional: restrict default feed to a specific department.',
    )
    screen_status = models.CharField(
        max_length=20,
        choices=SCREEN_STATUS_CHOICES,
        default=STATUS_ONLINE,
    )
    rotation_seconds = models.PositiveIntegerField(
        default=8,
        validators=[MinValueValidator(3), MaxValueValidator(120)],
    )
    playback_count = models.PositiveIntegerField(default=0)
    last_heartbeat = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['device_name']

    def __str__(self):
        return f"{self.device_name} — {self.location}"


class DisplaySchedule(models.Model):
    """D3 (Schedule): Display time slots, duration, and priority per device & notice."""

    device = models.ForeignKey(
        DisplayDevice,
        on_delete=models.CASCADE,
        related_name='schedules',
    )
    notice = models.ForeignKey(
        Notice,
        on_delete=models.CASCADE,
        related_name='schedules',
    )
    start_time = models.DateTimeField(default=timezone.now)
    end_time = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(3), MaxValueValidator(300)],
    )
    priority_override = models.CharField(
        max_length=20,
        choices=Notice.PRIORITY_CHOICES,
        blank=True,
        help_text='Optional priority override for this display schedule.',
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-start_time', '-id']

    def __str__(self):
        return f"{self.device.device_name}: {self.notice.title}"


class Feedback(models.Model):
    """D4: Feedback Database storing student/employee feedback on notices."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='feedbacks',
    )
    notice = models.ForeignKey(
        Notice,
        on_delete=models.CASCADE,
        related_name='feedbacks',
        null=True,
        blank=True,
    )
    rating = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comments = models.TextField()
    submission_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submission_date', '-id']

    def __str__(self):
        target = self.notice.title if self.notice else 'General Portal'
        return f"{self.user.username} on {target}"
