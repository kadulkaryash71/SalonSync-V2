from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from datetime import timedelta

class User(AbstractUser):
    """
    Extended User model for authentication
    """
    ROLE_CHOICES = [
        ('customer', 'Customer'),
        ('stylist', 'Stylist'),
    ]
    
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='customer')
    phone_number = models.IntegerField(blank=True, null=True, validators=[MinValueValidator(6999999999), MaxValueValidator(9999999999)])
    
    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['role']),
        ]

class Customer(models.Model):
    """
    Customer profile with booking history
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer_profile')
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    preferred_stylist = models.ForeignKey('Stylist', on_delete=models.SET_NULL, 
                                          null=True, blank=True, 
                                          related_name='frequent_customers')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'customers'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['preferred_stylist']),
        ]
    
    def __str__(self):
        return f"{self.user.get_full_name()}"


class Stylist(models.Model):
    """
    Stylist who provides services
    Can also be a parlour admin
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='stylist_profile')
    is_admin = models.BooleanField(default=False, help_text="Is this stylist a parlour admin?")
    specialization = models.CharField(max_length=200, help_text="e.g., Hair Styling, Makeup, Spa")
    experience_years = models.PositiveIntegerField(default=0)
    bio = models.TextField(blank=True)
    profile_image = models.ImageField(upload_to='stylists/', null=True, blank=True)
    is_available = models.BooleanField(default=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00, validators=[MinValueValidator(0), MaxValueValidator(5)])
    total_ratings = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'stylists'
        ordering = ['-rating', 'user__first_name']
        indexes = [
            models.Index(fields=['is_admin']),
            models.Index(fields=['is_available']),
            models.Index(fields=['-rating']),
        ]
    
    def __str__(self):
        admin_label = " (Admin)" if self.is_admin else ""
        return f"{self.user.get_full_name()}{admin_label}"
    
    def update_rating(self, new_rating):
        """Update average rating when new rating is added"""
        total = (self.rating * self.total_ratings) + new_rating
        self.total_ratings += 1
        self.rating = total / self.total_ratings
        self.save()


class Service(models.Model):
    """
    Services offered by the parlour
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField()
    duration_minutes = models.PositiveIntegerField(
        help_text="Duration in minutes"
    )
    price = models.DecimalField(max_digits=8, decimal_places=2)
    category = models.CharField(max_length=50, help_text="e.g., Hair, Skin, Nails, Makeup")
    is_active = models.BooleanField(default=True)
    image = models.ImageField(upload_to='services/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Services can be provided by multiple stylists
    stylists = models.ManyToManyField(Stylist, related_name='services', blank=True)
    
    class Meta:
        db_table = 'services'
        ordering = ['category', 'name']
        indexes = [
            models.Index(fields=['category']),
            models.Index(fields=['is_active']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.duration_minutes} mins) - ${self.price}"


class Appointment(models.Model):
    """
    Customer appointment bookings
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
    ]
    
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='appointments')
    stylist = models.ForeignKey(Stylist, on_delete=models.CASCADE, 
                               related_name='appointments')
    services = models.ManyToManyField(Service, related_name='appointments')
    
    appointment_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    notes = models.TextField(blank=True, help_text="Special requests or notes")
    
    # Cancellation info
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'appointments'
        ordering = ['-appointment_date', '-start_time']
        unique_together = [['stylist', 'appointment_date', 'start_time']]
        indexes = [
            models.Index(fields=['customer', '-appointment_date']),
            models.Index(fields=['stylist', 'appointment_date']),
            models.Index(fields=['status']),
            models.Index(fields=['appointment_date', 'start_time']),
        ]
    
    def __str__(self):
        return (f"{self.customer.user.get_full_name()} with "
                f"{self.stylist.user.get_full_name()} on "
                f"{self.appointment_date} at {self.start_time}")
    
    def save(self, *args, **kwargs):
        # Calculate total price from services
        if self.pk:  # If object already exists
            self.total_price = sum(service.price for service in self.services.all())
        super().save(*args, **kwargs)
    
    def is_upcoming(self):
        """Check if appointment is in the future"""
        appointment_datetime = timezone.make_aware(
            timezone.datetime.combine(self.appointment_date, self.start_time)
        )
        return appointment_datetime > timezone.now()
    
    def can_cancel(self):
        """Check if appointment can be cancelled (e.g., 24 hours before)"""
        appointment_datetime = timezone.make_aware(
            timezone.datetime.combine(self.appointment_date, self.start_time)
        )
        return (appointment_datetime - timezone.now()) > timedelta(hours=24)


class StylistSchedule(models.Model):
    """
    Working hours for each stylist
    """
    DAYS_OF_WEEK = [
        (0, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    ]
    
    stylist = models.ForeignKey(
        Stylist, on_delete=models.CASCADE, 
        related_name='schedules'
    )
    day_of_week = models.IntegerField(choices=DAYS_OF_WEEK)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'stylist_schedules'
        unique_together = [['stylist', 'day_of_week', 'start_time']]
        ordering = ['day_of_week', 'start_time']
        indexes = [
            models.Index(fields=['stylist', 'day_of_week']),
        ]
    
    def __str__(self):
        return (f"{self.stylist.user.get_full_name()} - "
                f"{self.get_day_of_week_display()} "
                f"{self.start_time} to {self.end_time}")


class Review(models.Model):
    """
    Customer reviews for stylists after appointments
    """
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, 
                                       related_name='review')
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'reviews'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['appointment']),
            models.Index(fields=['-created_at']),
        ]
    
    def __str__(self):
        return f"Review for {self.appointment.stylist.user.get_full_name()} - {self.rating}/5"
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update stylist's average rating
        self.appointment.stylist.update_rating(self.rating)