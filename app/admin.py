# parlour/admin.py

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, Customer, Stylist, Service, Appointment, 
    StylistSchedule, Review
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_staff']
    list_filter = ['role', 'is_staff', 'is_active']
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('role', 'phone_number')}),
    )


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['user', 'date_of_birth', 'preferred_stylist', 'created_at']
    list_filter = ['created_at', 'preferred_stylist']
    search_fields = ['user__username', 'user__email', 'user__first_name', 'user__last_name']
    raw_id_fields = ['user', 'preferred_stylist']


class StylistScheduleInline(admin.TabularInline):
    model = StylistSchedule
    extra = 1


@admin.register(Stylist)
class StylistAdmin(admin.ModelAdmin):
    list_display = ['user', 'specialization', 'is_admin', 'is_available', 'rating', 'experience_years']
    list_filter = ['is_admin', 'is_available', 'specialization']
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'specialization']
    raw_id_fields = ['user']
    inlines = [StylistScheduleInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('user', 'specialization', 'experience_years', 'bio')
        }),
        ('Status', {
            'fields': ('is_admin', 'is_available')
        }),
        ('Media', {
            'fields': ('profile_image',)
        }),
        ('Statistics', {
            'fields': ('rating', 'total_ratings', 'hourly_rate'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'duration_minutes', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['name', 'description']
    filter_horizontal = ['stylists']


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'customer', 'stylist', 'appointment_date', 'start_time', 'status', 'total_price']
    list_filter = ['status', 'appointment_date', 'created_at']
    search_fields = ['customer__user__username', 'stylist__user__username']
    raw_id_fields = ['customer', 'stylist']
    filter_horizontal = ['services']
    date_hierarchy = 'appointment_date'
    
    fieldsets = (
        ('Appointment Details', {
            'fields': ('customer', 'stylist', 'services', 'appointment_date', 'start_time', 'end_time')
        }),
        ('Status & Payment', {
            'fields': ('status', 'total_price', 'notes')
        }),
        ('Cancellation', {
            'fields': ('cancelled_at', 'cancellation_reason'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['mark_as_confirmed', 'mark_as_completed', 'mark_as_cancelled']
    
    def mark_as_confirmed(self, request, queryset):
        queryset.update(status='confirmed')
    mark_as_confirmed.short_description = "Mark selected appointments as confirmed"
    
    def mark_as_completed(self, request, queryset):
        queryset.update(status='completed')
    mark_as_completed.short_description = "Mark selected appointments as completed"
    
    def mark_as_cancelled(self, request, queryset):
        from django.utils import timezone
        queryset.update(status='cancelled', cancelled_at=timezone.now())
    mark_as_cancelled.short_description = "Mark selected appointments as cancelled"


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['appointment', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['appointment__customer__user__username', 'comment']
    raw_id_fields = ['appointment']