# pyrefly: ignore[missing-import]
from django.contrib import admin
# pyrefly: ignore[missing-import]
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Department, DisplayDevice, DisplaySchedule, Feedback, Notice, User


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('department_code', 'department_name')
    search_fields = ('department_code', 'department_name')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'role', 'department', 'roll_no', 'is_active')
    list_filter = ('role', 'department', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Notice Board Profile', {'fields': ('role', 'department', 'roll_no')}),
    )


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'department', 'priority', 'status', 'publish_date', 'expiry_date', 'view_count')
    list_filter = ('status', 'priority', 'category', 'department')
    search_fields = ('title', 'description')


@admin.register(DisplayDevice)
class DisplayDeviceAdmin(admin.ModelAdmin):
    list_display = ('device_name', 'location', 'screen_status', 'rotation_seconds', 'playback_count', 'last_heartbeat')
    list_filter = ('screen_status', 'department')


@admin.register(DisplaySchedule)
class DisplayScheduleAdmin(admin.ModelAdmin):
    list_display = ('device', 'notice', 'start_time', 'end_time', 'duration_seconds', 'is_active')
    list_filter = ('device', 'is_active')


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('user', 'notice', 'rating', 'submission_date')
    list_filter = ('rating', 'submission_date')
    search_fields = ('comments', 'user__username', 'notice__title')
