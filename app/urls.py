# parlour/urls.py

from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Home
    path('', views.HomeView.as_view(), name='home'),
    
    # Authentication
    path('register/', views.CustomerRegistrationView.as_view(), name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='auth/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(
        template_name='auth/logout.html',
        next_page='home'
    ), name='logout'),
        
    # Password Reset
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='auth/password_reset_form.html'
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='auth/password_reset_done.html'
    ), name='password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='auth/password_reset_confirm.html'
    ), name='password_reset_confirm'),
    path('password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='auth/password_reset_complete.html'
    ), name='password_reset_complete'),
    

    # Stylists
    path('stylists/', views.StylistListView.as_view(), name='stylist_list'),
    path('stylists/<int:pk>/', views.StylistDetailView.as_view(), name='stylist_detail'),
    
    # Services
    path('services/', views.ServiceListView.as_view(), name='service_list'),
    
    # Appointments
    path('appointments/', views.AppointmentListView.as_view(), name='appointment_list'),
    path('appointments/create/', views.AppointmentCreateView.as_view(), name='appointment_create'),
    path('appointments/<int:pk>/', views.AppointmentDetailView.as_view(), name='appointment_detail'),
    path('appointments/<int:pk>/cancel/', views.cancel_appointment, name='appointment_cancel'),
    path('appointments/<int:appointment_pk>/review/', views.submit_review, name='submit_review'),

    # Stylist Dashboard
    path('stylist/dashboard/', views.StylistDashboardView.as_view(), name='stylist_dashboard'),
    path('stylist/schedule/', views.StylistScheduleView.as_view(), name='stylist_schedule'),
    path('stylist/appointments/', views.ManageAppointmentsView.as_view(), name='stylist_manage_appointments'),
    path('stylist/appointments/<int:pk>/update-status/', views.update_appointment_status, name='update_appointment_status'),
    
    # Admin Panel
    path('admin-panel/dashboard/', views.AdminDashboardView.as_view(), name='admin_dashboard'),
    path('admin-panel/appointments/', views.AdminAllAppointmentsView.as_view(), name='admin_all_appointments'),
    path('admin-panel/reports/', views.AdminReportsView.as_view(), name='admin_reports'),

    # Stylist Authentication
    path('stylist/login/', views.StylistLoginView.as_view(), name='stylist_login'),
    path('stylist/password-reset/', auth_views.PasswordResetView.as_view(
        template_name='auth/password_reset_form.html'
    ), name='stylist_password_reset'),
    
    # Admin - Service Management
    path('admin-panel/services/', views.ManageServicesView.as_view(), name='manage_services'),
    path('admin-panel/services/add/', views.add_service, name='add_service'),
    path('admin-panel/services/<int:pk>/edit/', views.edit_service, name='edit_service'),
    path('admin-panel/services/<int:pk>/delete/', views.delete_service, name='delete_service'),
    path('admin-panel/services/<int:pk>/toggle/', views.toggle_service_status, name='toggle_service_status'),
    
    # Admin - Stylist Management
    path('admin-panel/stylists/', views.ManageStylistsView.as_view(), name='manage_stylists'),
    path('admin-panel/stylists/add/', views.add_stylist, name='add_stylist'),
    path('admin-panel/stylists/<int:pk>/edit/', views.edit_stylist, name='edit_stylist'),
    path('admin-panel/stylists/<int:pk>/toggle/', views.toggle_stylist_availability, name='toggle_stylist_availability'),
    
    # AJAX endpoints
    path('api/available-slots/', views.get_available_slots, name='get_available_slots'),
]