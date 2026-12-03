from functools import wraps

# pyrefly: ignore[missing-import]
from django.contrib import messages
# pyrefly: ignore[missing-import]
from django.contrib.auth import login, logout
# pyrefly: ignore[missing-import]
from django.contrib.auth.decorators import login_required
# pyrefly: ignore[missing-import]
from django.db.models import F, Q, Sum
# pyrefly: ignore[missing-import]
from django.http import FileResponse, Http404, JsonResponse
# pyrefly: ignore[missing-import]
from django.shortcuts import get_object_or_404, redirect, render
# pyrefly: ignore[missing-import]
from django.urls import reverse
# pyrefly: ignore[missing-import]
from django.utils import timezone
# pyrefly: ignore[missing-import]
from django.views.decorators.http import require_POST

from .forms import (
    DisplayDeviceForm,
    DisplayScheduleForm,
    FeedbackForm,
    LoginForm,
    NoticeForm,
    StudentRegistrationForm,
)
from .models import Department, DisplayDevice, DisplaySchedule, Feedback, Notice, User


def admin_required(view_func):
    """Restrict access to authenticated administrators."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_admin_user:
            messages.error(request, 'Access denied. Administrator privileges are required.')
            return redirect('student_dashboard')
        return view_func(request, *args, **kwargs)

    return _wrapped


def _get_display_notices_for_device(device=None):
    """Return active notices ordered for a display screen, honoring active schedules."""
    now = timezone.now()
    active_notices_qs = Notice.objects.active(now).select_related('department', 'created_by')

    if device is not None:
        active_schedules = (
            DisplaySchedule.objects.filter(
                device=device,
                is_active=True,
                start_time__lte=now,
                notice__status=Notice.STATUS_PUBLISHED,
                notice__publish_date__lte=now,
            )
            .filter(Q(end_time__isnull=True) | Q(end_time__gte=now))
            .filter(Q(notice__expiry_date__isnull=True) | Q(notice__expiry_date__gte=now))
            .select_related('notice', 'notice__department', 'notice__created_by')
        )
        if active_schedules.exists():
            priority_order = {
                Notice.PRIORITY_URGENT: 1,
                Notice.PRIORITY_IMPORTANT: 2,
                Notice.PRIORITY_NORMAL: 3,
            }
            scheduled_items = []
            seen_ids = set()
            for sched in active_schedules:
                notice = sched.notice
                if notice.id in seen_ids:
                    continue
                seen_ids.add(notice.id)
                eff_priority = sched.priority_override or notice.priority
                scheduled_items.append((notice, eff_priority, sched.duration_seconds))
            scheduled_items.sort(
                key=lambda item: (
                    priority_order.get(item[1], 4),
                    -item[0].publish_date.timestamp(),
                )
            )
            return scheduled_items

        if device.department_id:
            active_notices_qs = active_notices_qs.filter(
                Q(department__isnull=True) | Q(department_id=device.department_id)
            )

    default_duration = device.rotation_seconds if device else 8
    return [(n, n.priority, default_duration) for n in active_notices_qs.ordered_by_priority()]


def home(request):
    """Public landing page showing latest active notices and urgent announcements."""
    active_notices = Notice.objects.active().select_related('department', 'created_by').ordered_by_priority()
    urgent_notices = active_notices.filter(priority__in=[Notice.PRIORITY_URGENT, Notice.PRIORITY_IMPORTANT])[:5]
    latest_notices = active_notices[:6]
    departments = Department.objects.all()
    devices = DisplayDevice.objects.filter(screen_status=DisplayDevice.STATUS_ONLINE)

    context = {
        'urgent_notices': urgent_notices,
        'latest_notices': latest_notices,
        'departments': departments,
        'active_count': active_notices.count(),
        'online_device_count': devices.count(),
        'student_count': User.objects.filter(role=User.ROLE_STUDENT).count(),
    }
    return render(request, 'home.html', context)


def login_view(request):
    """Unified login page for Administrators and Students/Employees."""
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')

    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.get_user()
        login(request, user)
        messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
        next_url = request.GET.get('next')
        if next_url:
            return redirect(next_url)
        return redirect('dashboard_redirect')

    return render(request, 'login.html', {'form': form})


def register_view(request):
    """Student/Employee account registration."""
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')

    form = StudentRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Registration successful! Welcome to the Digital Notice Board.')
        return redirect('student_dashboard')

    return render(request, 'register.html', {'form': form})


def logout_view(request):
    """Log out current user and return to home page."""
    logout(request)
    messages.info(request, 'You have been logged out safely.')
    return redirect('home')


@login_required
def dashboard_redirect(request):
    """Redirect authenticated user to Admin or Student dashboard based on role."""
    if request.user.is_admin_user:
        return redirect('admin_dashboard')
    return redirect('student_dashboard')


@login_required
def student_dashboard(request):
    """Student & employee notice board with search, department & category filters."""
    notices = Notice.objects.active().select_related('department', 'created_by').ordered_by_priority()

    query = request.GET.get('q', '').strip()
    dept_id = request.GET.get('department', '').strip()
    category = request.GET.get('category', '').strip()
    priority = request.GET.get('priority', '').strip()
    my_dept_only = request.GET.get('my_dept', '') == '1'

    if query:
        notices = notices.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if my_dept_only and request.user.department_id:
        notices = notices.filter(Q(department_id=request.user.department_id) | Q(department__isnull=True))
    elif dept_id:
        if dept_id == 'all':
            notices = notices.filter(department__isnull=True)
        else:
            notices = notices.filter(department_id=dept_id)
    if category:
        notices = notices.filter(category=category)
    if priority:
        notices = notices.filter(priority=priority)

    departments = Department.objects.all()
    urgent_alerts = Notice.objects.active().filter(priority=Notice.PRIORITY_URGENT).order_by('-publish_date')[:3]

    context = {
        'notices': notices,
        'departments': departments,
        'categories': Notice.CATEGORY_CHOICES,
        'priorities': Notice.PRIORITY_CHOICES,
        'urgent_alerts': urgent_alerts,
        'filters': {
            'q': query,
            'department': dept_id,
            'category': category,
            'priority': priority,
            'my_dept': my_dept_only,
        },
        'my_dept_notice_count': (
            Notice.objects.active()
            .filter(Q(department_id=request.user.department_id) | Q(department__isnull=True))
            .count()
            if request.user.department_id
            else Notice.objects.active().count()
        ),
        'total_active_count': Notice.objects.active().count(),
    }
    return render(request, 'student_dashboard.html', context)


def notice_details(request, pk):
    """Detailed view of a notice with attachment preview and feedback submission."""
    notice = get_object_or_404(Notice.objects.select_related('department', 'created_by'), pk=pk)

    is_admin = request.user.is_authenticated and request.user.is_admin_user
    if not notice.is_active_now and not is_admin:
        raise Http404('This notice is no longer active.')

    Notice.objects.filter(pk=notice.pk).update(view_count=F('view_count') + 1)
    notice.refresh_from_db(fields=['view_count'])

    feedback_form = None
    if request.user.is_authenticated and not request.user.is_admin_user:
        if request.method == 'POST':
            feedback_form = FeedbackForm(request.POST, hide_notice_select=True)
            if feedback_form.is_valid():
                fb = feedback_form.save(commit=False)
                fb.user = request.user
                fb.notice = notice
                fb.save()
                messages.success(request, 'Thank you! Your feedback has been submitted.')
                return redirect('notice_details', pk=notice.pk)
        else:
            feedback_form = FeedbackForm(initial={'notice': notice}, hide_notice_select=True)

    feedbacks = notice.feedbacks.select_related('user')
    if not is_admin and request.user.is_authenticated:
        feedbacks = feedbacks.filter(user=request.user)
    elif not is_admin:
        feedbacks = Feedback.objects.none()

    context = {
        'notice': notice,
        'feedback_form': feedback_form,
        'feedbacks': feedbacks,
    }
    return render(request, 'notice_details.html', context)


def download_attachment(request, pk):
    """Track downloads and serve uploaded notice attachments safely."""
    notice = get_object_or_404(Notice, pk=pk)
    is_admin = request.user.is_authenticated and request.user.is_admin_user
    if not notice.is_active_now and not is_admin:
        raise Http404('Attachment is not available.')
    if not notice.attachment:
        raise Http404('No attachment found for this notice.')

    Notice.objects.filter(pk=notice.pk).update(download_count=F('download_count') + 1)
    return FileResponse(
        notice.attachment.open('rb'),
        as_attachment=True,
        filename=notice.attachment_filename,
    )


@login_required
def feedback_view(request):
    """Student feedback submission page and personal submission history."""
    if request.user.is_admin_user:
        feedbacks = Feedback.objects.select_related('user', 'notice').all()
        return render(
            request,
            'feedback.html',
            {'form': None, 'feedbacks': feedbacks, 'is_admin_view': True},
        )

    form = FeedbackForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        fb = form.save(commit=False)
        fb.user = request.user
        fb.save()
        messages.success(request, 'Feedback submitted successfully and recorded in the system.')
        return redirect('feedback')

    my_feedbacks = Feedback.objects.filter(user=request.user).select_related('notice')
    return render(
        request,
        'feedback.html',
        {'form': form, 'feedbacks': my_feedbacks, 'is_admin_view': False},
    )


@admin_required
def admin_dashboard(request):
    """Administrator overview, notice management table, device health & reports."""
    now = timezone.now()
    all_notices = Notice.objects.select_related('department', 'created_by').all()

    status_filter = request.GET.get('status', '').strip()
    search_q = request.GET.get('q', '').strip()
    dept_filter = request.GET.get('department', '').strip()

    filtered_notices = all_notices
    if search_q:
        filtered_notices = filtered_notices.filter(Q(title__icontains=search_q) | Q(description__icontains=search_q))
    if dept_filter:
        filtered_notices = filtered_notices.filter(department_id=dept_filter)

    if status_filter == 'active':
        filtered_notices = filtered_notices.filter(
            status=Notice.STATUS_PUBLISHED, publish_date__lte=now
        ).filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=now))
    elif status_filter == 'expired':
        filtered_notices = filtered_notices.filter(expiry_date__isnull=False, expiry_date__lt=now)
    elif status_filter == 'scheduled':
        filtered_notices = filtered_notices.filter(status=Notice.STATUS_PUBLISHED, publish_date__gt=now)
    elif status_filter == 'draft':
        filtered_notices = filtered_notices.filter(status=Notice.STATUS_DRAFT)

    active_count = Notice.objects.active(now).count()
    expired_count = Notice.objects.expired(now).count()
    draft_count = Notice.objects.filter(status=Notice.STATUS_DRAFT).count()
    total_views = all_notices.aggregate(total=Sum('view_count'))['total'] or 0
    total_downloads = all_notices.aggregate(total=Sum('download_count'))['total'] or 0

    devices = DisplayDevice.objects.select_related('department').all()
    recent_feedbacks = Feedback.objects.select_related('user', 'notice')[:8]

    context = {
        'notices': filtered_notices,
        'departments': Department.objects.all(),
        'devices': devices,
        'recent_feedbacks': recent_feedbacks,
        'stats': {
            'total_notices': all_notices.count(),
            'active_notices': active_count,
            'expired_notices': expired_count,
            'draft_notices': draft_count,
            'student_count': User.objects.filter(role=User.ROLE_STUDENT).count(),
            'online_devices': devices.filter(screen_status=DisplayDevice.STATUS_ONLINE).count(),
            'total_devices': devices.count(),
            'feedback_count': Feedback.objects.count(),
            'total_views': total_views,
            'total_downloads': total_downloads,
        },
        'filters': {
            'status': status_filter,
            'q': search_q,
            'department': dept_filter,
        },
    }
    return render(request, 'admin_dashboard.html', context)


@admin_required
def add_notice(request):
    """Create and publish (or save as draft) a new notice."""
    form = NoticeForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        notice = form.save(commit=False)
        notice.created_by = request.user
        notice.save()
        action = 'published' if notice.status == Notice.STATUS_PUBLISHED else 'saved as draft'
        messages.success(request, f'Notice #{notice.id} "{notice.title}" has been {action} successfully.')
        return redirect('admin_dashboard')

    return render(request, 'add_notice.html', {'form': form, 'is_edit': False})


@admin_required
def edit_notice(request, pk):
    """Edit an existing notice."""
    notice = get_object_or_404(Notice, pk=pk)
    form = NoticeForm(request.POST or None, request.FILES or None, instance=notice)
    if request.method == 'POST' and form.is_valid():
        if request.POST.get('clear_attachment') == '1' and notice.attachment:
            notice.attachment.delete(save=False)
            form.instance.attachment = None
        updated = form.save()
        messages.success(request, f'Notice #{updated.id} "{updated.title}" updated successfully.')
        return redirect('admin_dashboard')

    return render(request, 'add_notice.html', {'form': form, 'notice': notice, 'is_edit': True})


@admin_required
@require_POST
def delete_notice(request, pk):
    """Delete an outdated or unwanted notice."""
    notice = get_object_or_404(Notice, pk=pk)
    title = notice.title
    if notice.attachment:
        notice.attachment.delete(save=False)
    notice.delete()
    messages.success(request, f'Notice "{title}" has been deleted.')
    return redirect('admin_dashboard')


@admin_required
def manage_devices(request):
    """Manage Digital Display Board devices and display schedules (D3)."""
    device_form = DisplayDeviceForm()
    schedule_form = DisplayScheduleForm()

    if request.method == 'POST':
        form_type = request.POST.get('form_type')
        if form_type == 'device':
            device_form = DisplayDeviceForm(request.POST)
            if device_form.is_valid():
                dev = device_form.save()
                messages.success(request, f'Display device "{dev.device_name}" registered successfully.')
                return redirect('manage_devices')
        elif form_type == 'schedule':
            schedule_form = DisplayScheduleForm(request.POST)
            if schedule_form.is_valid():
                sched = schedule_form.save()
                messages.success(
                    request,
                    f'Scheduled "{sched.notice.title}" on "{sched.device.device_name}".',
                )
                return redirect('manage_devices')

    devices = DisplayDevice.objects.select_related('department').all()
    schedules = DisplaySchedule.objects.select_related('device', 'notice').all()
    return render(
        request,
        'manage_devices.html',
        {
            'device_form': device_form,
            'schedule_form': schedule_form,
            'devices': devices,
            'schedules': schedules,
        },
    )


@admin_required
@require_POST
def toggle_device_status(request, pk):
    """Cycle or update screen status for a display board terminal."""
    device = get_object_or_404(DisplayDevice, pk=pk)
    new_status = request.POST.get('screen_status')
    valid_statuses = {choice[0] for choice in DisplayDevice.SCREEN_STATUS_CHOICES}
    if new_status in valid_statuses:
        device.screen_status = new_status
        device.save(update_fields=['screen_status'])
        messages.success(request, f'{device.device_name} status changed to {device.get_screen_status_display()}.')
    return redirect('manage_devices')


@admin_required
@require_POST
def delete_schedule(request, pk):
    """Remove a display schedule slot."""
    sched = get_object_or_404(DisplaySchedule, pk=pk)
    sched.delete()
    messages.success(request, 'Display schedule removed.')
    return redirect('manage_devices')


@admin_required
def manage_users(request):
    """User account & role administration (D1, PDF 1.2)."""
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        action = request.POST.get('action')
        target = get_object_or_404(User, pk=user_id)

        if target.pk == request.user.pk:
            messages.warning(request, 'You cannot modify your own active status or role here.')
            return redirect('manage_users')

        if action == 'toggle_active':
            target.is_active = not target.is_active
            target.save(update_fields=['is_active'])
            state = 'activated' if target.is_active else 'deactivated'
            messages.success(request, f'Account "{target.username}" has been {state}.')
        elif action == 'toggle_role':
            target.role = User.ROLE_ADMIN if target.role == User.ROLE_STUDENT else User.ROLE_STUDENT
            target.save(update_fields=['role'])
            messages.success(request, f'Role for "{target.username}" updated to {target.get_role_display()}.')
        return redirect('manage_users')

    users = User.objects.select_related('department').order_by('role', 'username')
    return render(request, 'manage_users.html', {'users': users})


def display_board(request, device_id=None):
    """Full-screen public digital signage page (no login required)."""
    devices = DisplayDevice.objects.all()
    selected_device = None
    if device_id is not None:
        selected_device = get_object_or_404(DisplayDevice, pk=device_id)
    elif devices.exists():
        selected_device = devices.filter(screen_status=DisplayDevice.STATUS_ONLINE).first() or devices.first()

    if selected_device:
        DisplayDevice.objects.filter(pk=selected_device.pk).update(
            last_heartbeat=timezone.now(),
            playback_count=F('playback_count') + 1,
        )
        selected_device.refresh_from_db()

    notice_entries = _get_display_notices_for_device(selected_device)
    urgent_ticker = [n for n, prio, _ in notice_entries if prio == Notice.PRIORITY_URGENT]

    context = {
        'device': selected_device,
        'devices': devices,
        'notice_entries': notice_entries,
        'urgent_ticker': urgent_ticker,
        'api_url': (
            reverse('display_notices_api_device', kwargs={'device_id': selected_device.pk})
            if selected_device
            else reverse('display_notices_api')
        ),
    }
    return render(request, 'display_board.html', context)


def display_notices_api(request, device_id=None):
    """JSON feed consumed by display_board.html for automatic live refresh."""
    device = None
    if device_id is not None:
        device = get_object_or_404(DisplayDevice, pk=device_id)
        DisplayDevice.objects.filter(pk=device.pk).update(
            last_heartbeat=timezone.now(),
            playback_count=F('playback_count') + 1,
        )
        device.refresh_from_db()

    notice_entries = _get_display_notices_for_device(device)
    payload = []
    for notice, eff_priority, duration in notice_entries:
        payload.append(
            {
                'id': notice.id,
                'title': notice.title,
                'description': notice.description,
                'category': notice.category,
                'department': notice.department.department_name if notice.department else 'All Departments',
                'department_code': notice.department.department_code if notice.department else 'ALL',
                'priority': eff_priority,
                'priority_label': dict(Notice.PRIORITY_CHOICES).get(eff_priority, 'Normal'),
                'publish_date': timezone.localtime(notice.publish_date).strftime('%d %b %Y, %I:%M %p'),
                'expiry_date': (
                    timezone.localtime(notice.expiry_date).strftime('%d %b %Y, %I:%M %p')
                    if notice.expiry_date
                    else 'No Expiry'
                ),
                'duration_seconds': duration,
                'detail_url': reverse('notice_details', kwargs={'pk': notice.pk}),
                'attachment_url': notice.attachment.url if notice.attachment else '',
                'attachment_is_image': notice.attachment_is_image,
                'attachment_is_pdf': notice.attachment_is_pdf,
                'attachment_filename': notice.attachment_filename,
            }
        )

    return JsonResponse(
        {
            'device': {
                'id': device.id if device else None,
                'name': device.device_name if device else 'Main Digital Notice Board',
                'location': device.location if device else 'Central Campus',
                'screen_status': device.screen_status if device else 'online',
            },
            'server_time': timezone.localtime(timezone.now()).strftime('%A, %d %B %Y · %I:%M:%S %p'),
            'count': len(payload),
            'notices': payload,
        }
    )
