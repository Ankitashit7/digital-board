# pyrefly: ignore[missing-import]
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_redirect, name='dashboard_redirect'),
    path('student/dashboard/', views.student_dashboard, name='student_dashboard'),
    path('notices/<int:pk>/', views.notice_details, name='notice_details'),
    path('notices/<int:pk>/download/', views.download_attachment, name='download_attachment'),
    path('feedback/', views.feedback_view, name='feedback'),
    path('admin-panel/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-panel/notices/add/', views.add_notice, name='add_notice'),
    path('admin-panel/notices/<int:pk>/edit/', views.edit_notice, name='edit_notice'),
    path('admin-panel/notices/<int:pk>/delete/', views.delete_notice, name='delete_notice'),
    path('admin-panel/devices/', views.manage_devices, name='manage_devices'),
    path('admin-panel/devices/<int:pk>/status/', views.toggle_device_status, name='toggle_device_status'),
    path('admin-panel/schedules/<int:pk>/delete/', views.delete_schedule, name='delete_schedule'),
    path('admin-panel/users/', views.manage_users, name='manage_users'),
    path('display/', views.display_board, name='display_board'),
    path('display/<int:device_id>/', views.display_board, name='display_board_device'),
    path('api/display-notices/', views.display_notices_api, name='display_notices_api'),
    path('api/display-notices/<int:device_id>/', views.display_notices_api, name='display_notices_api_device'),
]
