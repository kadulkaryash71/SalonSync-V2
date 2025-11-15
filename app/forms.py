# parlour/forms.py

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model
from .models import Customer, Appointment, Review, Stylist
from datetime import date, time, datetime, timedelta

User = get_user_model()


# app/forms.py

class CustomerRegistrationForm(UserCreationForm):
    """Customer registration form"""
    first_name = forms.CharField(
        max_length=30, 
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your first name'
        })
    )
    last_name = forms.CharField(
        max_length=30, 
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your last name'
        })
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'your.email@example.com'
        })
    )
    phone_number = forms.CharField(
        max_length=15, 
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '+353 XX XXX XXXX'
        })
    )
    date_of_birth = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control'
        })
    )
    
    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 
                  'phone_number', 'password1', 'password2']
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Choose a username'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add Bootstrap classes to password fields
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Create a strong password'
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm your password'
        })
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.phone_number = self.cleaned_data.get('phone_number', '')
        user.role = 'customer'
        
        if commit:
            user.save()
            # Create customer profile
            Customer.objects.create(
                user=user,
                date_of_birth=self.cleaned_data.get('date_of_birth')
            )
        return user

class AppointmentForm(forms.ModelForm):
    """Form for creating appointments"""
    appointment_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'type': 'date',
            'min': date.today().isoformat(),
            'class': 'form-control'
        })
    )
    
    start_time = forms.ChoiceField(
        choices=[],  # Will be populated dynamically
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = Appointment
        fields = ['stylist', 'services', 'appointment_date', 'start_time', 'notes']
        widgets = {
            'stylist': forms.Select(attrs={'class': 'form-control'}),
            'services': forms.CheckboxSelectMultiple(),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Any special requests or preferences...'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Only show available stylists
        self.fields['stylist'].queryset = Stylist.objects.filter(
            is_available=True
        ).select_related('user')
        
        # Only show active services
        self.fields['services'].queryset = Service.objects.filter(
            is_active=True
        )
        
        # Generate time slots (9 AM to 6 PM, 30-min intervals)
        time_slots = []
        current_time = time(9, 0)
        end_time = time(18, 0)
        
        while current_time <= end_time:
            time_slots.append((
                current_time.strftime('%H:%M'),
                current_time.strftime('%I:%M %p')
            ))
            # Add 30 minutes
            dt = datetime.combine(date.today(), current_time)
            dt += timedelta(minutes=30)
            current_time = dt.time()
        
        self.fields['start_time'].choices = time_slots
    
    def clean(self):
        cleaned_data = super().clean()
        stylist = cleaned_data.get('stylist')
        appointment_date = cleaned_data.get('appointment_date')
        start_time_str = cleaned_data.get('start_time')
        
        if all([stylist, appointment_date, start_time_str]):
            # Convert string time to time object
            start_time = datetime.strptime(start_time_str, '%H:%M').time()
            
            # Check if appointment is in the past
            appointment_datetime = datetime.combine(appointment_date, start_time)
            if appointment_datetime <= datetime.now():
                raise forms.ValidationError(
                    "Cannot book appointments in the past."
                )
            
            # Check for conflicts
            conflicts = Appointment.objects.filter(
                stylist=stylist,
                appointment_date=appointment_date,
                start_time=start_time,
                status__in=['pending', 'confirmed', 'in_progress']
            ).exists()
            
            if conflicts:
                raise forms.ValidationError(
                    "This time slot is already booked. Please choose another time."
                )
            
            # Store the time object for later use
            cleaned_data['start_time_obj'] = start_time
        
        return cleaned_data


class ReviewForm(forms.ModelForm):
    """Form for submitting reviews"""
    rating = forms.ChoiceField(
        choices=[(i, f'{i} Star{"s" if i > 1 else ""}') for i in range(1, 6)],
        widget=forms.RadioSelect(attrs={'class': 'rating-radio'})
    )
    
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Share your experience...'
            })
        }


class AppointmentCancelForm(forms.Form):
    """Form for canceling appointments"""
    reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Reason for cancellation (optional)...'
        })
    )
    
    def __init__(self, *args, appointment=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.appointment = appointment
    
    def clean(self):
        cleaned_data = super().clean()
        
        if self.appointment and not self.appointment.can_cancel():
            raise forms.ValidationError(
                "Cannot cancel appointments within 24 hours of the scheduled time."
            )
        
        return cleaned_data