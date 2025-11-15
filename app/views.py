from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, TemplateView
)
from django.urls import reverse_lazy
from django.db.models import Q, Avg, Count
from django.utils import timezone
from datetime import datetime, timedelta
from .models import (
    Stylist, Service, Appointment, Customer, Review, StylistSchedule
)
from .forms import (
    CustomerRegistrationForm, AppointmentForm, 
    ReviewForm, AppointmentCancelForm
)

User = get_user_model()

class HomeView(TemplateView):
    """Landing page"""
    template_name = 'home.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['top_stylists'] = Stylist.objects.filter(
            is_available=True
        ).order_by('-rating')[:3]
        context['featured_services'] = Service.objects.filter(
            is_active=True
        )[:6]
        context['recent_reviews'] = Review.objects.select_related(
            'appointment__stylist__user'
        ).order_by('-created_at')[:5]
        return context


class StylistListView(ListView):
    """List all available stylists"""
    model = Stylist
    template_name = 'stylists/list.html'
    context_object_name = 'stylists'
    paginate_by = 9
    
    def get_queryset(self):
        queryset = Stylist.objects.filter(
            is_available=True
        ).select_related('user').order_by('-rating')
        
        # Filter by specialization if provided
        specialization = self.request.GET.get('specialization')
        if specialization:
            queryset = queryset.filter(
                specialization__icontains=specialization
            )
        
        # Search by name
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(user__first_name__icontains=search) |
                Q(user__last_name__icontains=search)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get unique specializations for filter dropdown
        context['specializations'] = Stylist.objects.values_list(
            'specialization', flat=True
        ).distinct()
        return context


class StylistDetailView(DetailView):
    """Detailed view of a stylist"""
    model = Stylist
    template_name = 'stylists/detail.html'
    context_object_name = 'stylist'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stylist = self.get_object()
        
        # Get stylist's services
        context['services'] = stylist.services.filter(is_active=True)
        
        # Get reviews
        context['reviews'] = Review.objects.filter(
            appointment__stylist=stylist
        ).select_related('appointment__customer__user').order_by('-created_at')[:10]
        
        # Get schedule
        context['schedule'] = stylist.schedules.filter(
            is_available=True
        ).order_by('day_of_week', 'start_time')
        
        return context


class ServiceListView(ListView):
    """List all services"""
    model = Service
    template_name = 'services/list.html'
    context_object_name = 'services'
    
    def get_queryset(self):
        queryset = Service.objects.filter(is_active=True)
        
        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)
        
        return queryset.order_by('category', 'name')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Group services by category
        context['categories'] = Service.objects.filter(
            is_active=True
        ).values_list('category', flat=True).distinct()
        return context


class AppointmentCreateView(LoginRequiredMixin, CreateView):
    """Create a new appointment"""
    model = Appointment
    form_class = AppointmentForm
    template_name = 'appointments/create.html'
    success_url = reverse_lazy('appointment_list')
    
    def dispatch(self, request, *args, **kwargs):
        # Ensure user has a customer profile
        if not hasattr(request.user, 'customer_profile'):
            messages.error(request, 'Only customers can book appointments.')
            return redirect('home')
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        # Set the customer
        form.instance.customer = self.request.user.customer_profile
        
        # Set start_time from cleaned data
        form.instance.start_time = form.cleaned_data['start_time_obj']
        
        # Calculate end_time based on services
        services = form.cleaned_data['services']
        total_duration = sum(service.duration_minutes for service in services)
        
        start_datetime = datetime.combine(
            form.instance.appointment_date,
            form.instance.start_time
        )
        end_datetime = start_datetime + timedelta(minutes=total_duration)
        form.instance.end_time = end_datetime.time()
        
        # Save the appointment
        response = super().form_valid(form)
        
        # Add services (many-to-many relationship)
        self.object.services.set(services)
        
        # Calculate total price
        self.object.total_price = sum(service.price for service in services)
        self.object.save()
        
        messages.success(
            self.request,
            f'Appointment booked successfully for {self.object.appointment_date} '
            f'at {self.object.start_time.strftime("%I:%M %p")}!'
        )
        
        return response
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # If stylist_id is in URL, pre-select the stylist
        stylist_id = self.request.GET.get('stylist')
        if stylist_id:
            context['selected_stylist'] = get_object_or_404(
                Stylist, pk=stylist_id, is_available=True
            )
        
        return context


class AppointmentListView(LoginRequiredMixin, ListView):
    """List user's appointments"""
    model = Appointment
    template_name = 'appointments/list.html'
    context_object_name = 'appointments'
    paginate_by = 10
    
    def get_queryset(self):
        user = self.request.user
        
        if hasattr(user, 'customer_profile'):
            queryset = Appointment.objects.filter(
                customer=user.customer_profile
            )
        elif hasattr(user, 'stylist_profile'):
            stylist = user.stylist_profile
            if stylist.is_admin:
                queryset = Appointment.objects.all()
            else:
                queryset = Appointment.objects.filter(stylist=stylist)
        else:
            queryset = Appointment.objects.none()
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        return queryset.select_related(
            'customer__user', 'stylist__user'
        ).prefetch_related('services').order_by('-appointment_date', '-start_time')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Separate upcoming and past appointments
        now = timezone.now()
        context['upcoming_appointments'] = [
            apt for apt in context['appointments']
            if datetime.combine(apt.appointment_date, apt.start_time) > now.replace(tzinfo=None)
        ]
        context['past_appointments'] = [
            apt for apt in context['appointments']
            if datetime.combine(apt.appointment_date, apt.start_time) <= now.replace(tzinfo=None)
        ]
        
        return context


class AppointmentDetailView(LoginRequiredMixin, DetailView):
    """Detailed view of an appointment"""
    model = Appointment
    template_name = 'appointments/detail.html'
    context_object_name = 'appointment'
    
    def get_queryset(self):
        user = self.request.user
        
        if hasattr(user, 'customer_profile'):
            return Appointment.objects.filter(customer=user.customer_profile)
        elif hasattr(user, 'stylist_profile'):
            stylist = user.stylist_profile
            if stylist.is_admin:
                return Appointment.objects.all()
            else:
                return Appointment.objects.filter(stylist=stylist)
        
        return Appointment.objects.none()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        appointment = self.get_object()
        
        # Check if review exists
        try:
            context['review'] = appointment.review
        except Review.DoesNotExist:
            context['review'] = None
            # Show review form if appointment is completed and no review exists
            if appointment.status == 'completed':
                context['review_form'] = ReviewForm()
        
        # Cancel form
        if appointment.can_cancel() and appointment.status in ['pending', 'confirmed']:
            context['cancel_form'] = AppointmentCancelForm(appointment=appointment)
        
        return context


@login_required
def cancel_appointment(request, pk):
    """Cancel an appointment"""
    appointment = get_object_or_404(Appointment, pk=pk)
    
    # Check authorization
    if hasattr(request.user, 'customer_profile'):
        if appointment.customer != request.user.customer_profile:
            messages.error(request, 'You are not authorized to cancel this appointment.')
            return redirect('appointment_list')
    elif hasattr(request.user, 'stylist_profile'):
        if not request.user.stylist_profile.is_admin:
            messages.error(request, 'Only admins can cancel appointments.')
            return redirect('appointment_list')
    else:
        messages.error(request, 'Authorization error.')
        return redirect('home')
    
    if request.method == 'POST':
        form = AppointmentCancelForm(request.POST, appointment=appointment)
        if form.is_valid():
            appointment.status = 'cancelled'
            appointment.cancelled_at = timezone.now()
            appointment.cancellation_reason = form.cleaned_data.get('reason', '')
            appointment.save()
            
            messages.success(request, 'Appointment cancelled successfully.')
            return redirect('appointment_detail', pk=appointment.pk)
    else:
        messages.error(request, 'Invalid request method.')
    
    return redirect('appointment_detail', pk=appointment.pk)


@login_required
def submit_review(request, appointment_pk):
    """Submit a review for an appointment"""
    appointment = get_object_or_404(Appointment, pk=appointment_pk)
    
    # Only customer who made the appointment can review
    if not hasattr(request.user, 'customer_profile') or \
       appointment.customer != request.user.customer_profile:
        messages.error(request, 'You cannot review this appointment.')
        return redirect('appointment_detail', pk=appointment_pk)
    
    # Only completed appointments can be reviewed
    if appointment.status != 'completed':
        messages.error(request, 'Only completed appointments can be reviewed.')
        return redirect('appointment_detail', pk=appointment_pk)
    
    # Check if review already exists
    if hasattr(appointment, 'review'):
        messages.warning(request, 'You have already reviewed this appointment.')
        return redirect('appointment_detail', pk=appointment_pk)
    
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.appointment = appointment
            review.save()
            
            messages.success(request, 'Thank you for your review!')
            return redirect('appointment_detail', pk=appointment_pk)
    else:
        messages.error(request, 'Invalid request.')
    
    return redirect('appointment_detail', pk=appointment_pk)


class CustomerRegistrationView(CreateView):
    """Customer registration"""
    form_class = CustomerRegistrationForm
    template_name = 'auth/register.html'
    success_url = reverse_lazy('login')
    
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request,
            'Registration successful! You can now log in.'
        )
        return response


# Views for Stylists/Parlour
from .mixins import *

class StylistDashboardView(StylistRequiredMixin, TemplateView):
    """Dashboard for stylists to see their schedule and stats"""
    template_name = 'stylists/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stylist = self.request.user.stylist_profile
        today = date.today()
        
        # Today's appointments
        context['todays_appointments'] = Appointment.objects.filter(
            stylist=stylist,
            appointment_date=today,
            status__in=['pending', 'confirmed', 'in_progress']
        ).select_related('customer__user').prefetch_related('services').order_by('start_time')
        
        # Upcoming appointments (next 7 days)
        context['upcoming_appointments'] = Appointment.objects.filter(
            stylist=stylist,
            appointment_date__range=[today, today + timedelta(days=7)],
            status__in=['pending', 'confirmed']
        ).select_related('customer__user').prefetch_related('services').order_by('appointment_date', 'start_time')[:10]
        
        # Pending approvals
        context['pending_appointments'] = Appointment.objects.filter(
            stylist=stylist,
            status='pending'
        ).select_related('customer__user').order_by('appointment_date', 'start_time')
        
        # Statistics
        context['stats'] = {
            'total_appointments': Appointment.objects.filter(stylist=stylist).count(),
            'completed': Appointment.objects.filter(stylist=stylist, status='completed').count(),
            'this_month': Appointment.objects.filter(
                stylist=stylist,
                appointment_date__month=today.month,
                appointment_date__year=today.year
            ).count(),
            'rating': stylist.rating,
            'total_reviews': stylist.total_ratings,
        }
        
        # Revenue this month
        month_revenue = Appointment.objects.filter(
            stylist=stylist,
            appointment_date__month=today.month,
            appointment_date__year=today.year,
            status='completed'
        ).aggregate(total=Sum('total_price'))['total'] or 0
        context['stats']['month_revenue'] = month_revenue
        
        return context


class StylistScheduleView(StylistRequiredMixin, TemplateView):
    """Calendar view of stylist's schedule"""
    template_name = 'stylists/schedule.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stylist = self.request.user.stylist_profile
        
        # Get date from query params or default to today
        date_str = self.request.GET.get('date')
        if date_str:
            try:
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                selected_date = date.today()
        else:
            selected_date = date.today()
        
        context['selected_date'] = selected_date
        
        # Get appointments for the selected week
        week_start = selected_date - timedelta(days=selected_date.weekday())
        week_end = week_start + timedelta(days=6)
        
        context['week_start'] = week_start
        context['week_end'] = week_end
        
        # Get all appointments for this week
        appointments = Appointment.objects.filter(
            stylist=stylist,
            appointment_date__range=[week_start, week_end]
        ).select_related('customer__user').prefetch_related('services')
        
        # Organize by day
        week_appointments = {}
        for i in range(7):
            day = week_start + timedelta(days=i)
            week_appointments[day] = appointments.filter(appointment_date=day).order_by('start_time')
        
        context['week_appointments'] = week_appointments
        
        # Navigation dates
        context['prev_week'] = week_start - timedelta(days=7)
        context['next_week'] = week_start + timedelta(days=7)
        
        return context


class AdminDashboardView(AdminRequiredMixin, TemplateView):
    """Dashboard for parlour admins"""
    template_name = 'admin_panel/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        # Today's all appointments
        context['todays_appointments'] = Appointment.objects.filter(
            appointment_date=today
        ).select_related(
            'customer__user', 'stylist__user'
        ).prefetch_related('services').order_by('start_time')
        
        # Pending appointments across all stylists
        context['pending_appointments'] = Appointment.objects.filter(
            status='pending'
        ).select_related(
            'customer__user', 'stylist__user'
        ).order_by('appointment_date', 'start_time')[:20]
        
        # Overall statistics
        context['stats'] = {
            'total_customers': Customer.objects.count(),
            'total_stylists': Stylist.objects.count(),
            'total_appointments': Appointment.objects.count(),
            'today_appointments': Appointment.objects.filter(
                appointment_date=today
            ).count(),
            'pending_count': Appointment.objects.filter(status='pending').count(),
        }
        
        # Revenue statistics
        month_revenue = Appointment.objects.filter(
            appointment_date__month=today.month,
            appointment_date__year=today.year,
            status='completed'
        ).aggregate(total=Sum('total_price'))['total'] or 0
        context['stats']['month_revenue'] = month_revenue
        
        # Top performing stylists this month
        context['top_stylists'] = Stylist.objects.annotate(
            month_appointments=Count(
                'appointments',
                filter=Q(
                    appointments__appointment_date__month=today.month,
                    appointments__appointment_date__year=today.year,
                    appointments__status='completed'
                )
            )
        ).order_by('-month_appointments')[:5]
        
        # Recent reviews
        context['recent_reviews'] = Review.objects.select_related(
            'appointment__stylist__user',
            'appointment__customer__user'
        ).order_by('-created_at')[:10]
        
        return context


class ManageAppointmentsView(StylistRequiredMixin, ListView):
    """View for stylists to manage their appointments"""
    model = Appointment
    template_name = 'stylists/manage_appointments.html'
    context_object_name = 'appointments'
    paginate_by = 20
    
    def get_queryset(self):
        stylist = self.request.user.stylist_profile
        queryset = Appointment.objects.filter(stylist=stylist)
        
        # If admin, show all appointments
        if stylist.is_admin:
            queryset = Appointment.objects.all()
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by date range
        date_from = self.request.GET.get('date_from')
        date_to = self.request.GET.get('date_to')
        if date_from:
            queryset = queryset.filter(appointment_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(appointment_date__lte=date_to)
        
        return queryset.select_related(
            'customer__user', 'stylist__user'
        ).prefetch_related('services').order_by('-appointment_date', '-start_time')


@login_required
def update_appointment_status(request, pk):
    """Update appointment status (confirm, complete, etc.)"""
    appointment = get_object_or_404(Appointment, pk=pk)
    
    # Check authorization
    if not hasattr(request.user, 'stylist_profile'):
        messages.error(request, 'Only stylists can update appointments.')
        return redirect('appointment_detail', pk=pk)
    
    stylist = request.user.stylist_profile
    
    # Only assigned stylist or admin can update
    if appointment.stylist != stylist and not stylist.is_admin:
        messages.error(request, 'You are not authorized to update this appointment.')
        return redirect('appointment_detail', pk=pk)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        
        valid_statuses = ['pending', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show']
        if new_status in valid_statuses:
            old_status = appointment.status
            appointment.status = new_status
            
            if new_status == 'cancelled':
                appointment.cancelled_at = timezone.now()
                appointment.cancellation_reason = request.POST.get('reason', 'Cancelled by stylist')
            
            appointment.save()
            
            messages.success(
                request,
                f'Appointment status updated from {old_status} to {new_status}.'
            )
        else:
            messages.error(request, 'Invalid status.')
    
    # Redirect back to appropriate page
    redirect_to = request.POST.get('next', 'stylist_dashboard')
    return redirect(redirect_to)


class AdminAllAppointmentsView(AdminRequiredMixin, ListView):
    """Admin view of all appointments"""
    model = Appointment
    template_name = 'admin_panel/all_appointments.html'
    context_object_name = 'appointments'
    paginate_by = 50
    
    def get_queryset(self):
        queryset = Appointment.objects.all()
        
        # Filters
        status = self.request.GET.get('status')
        stylist_id = self.request.GET.get('stylist')
        date_from = self.request.GET.get('date_from')
        date_to = self.request.GET.get('date_to')
        
        if status:
            queryset = queryset.filter(status=status)
        if stylist_id:
            queryset = queryset.filter(stylist_id=stylist_id)
        if date_from:
            queryset = queryset.filter(appointment_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(appointment_date__lte=date_to)
        
        return queryset.select_related(
            'customer__user', 'stylist__user'
        ).prefetch_related('services').order_by('-appointment_date', '-start_time')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['stylists'] = Stylist.objects.all().select_related('user')
        context['status_choices'] = Appointment.STATUS_CHOICES
        return context


class AdminReportsView(AdminRequiredMixin, TemplateView):
    """Admin reports and analytics"""
    template_name = 'admin_panel/reports.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Date range from query params
        date_from_str = self.request.GET.get('date_from')
        date_to_str = self.request.GET.get('date_to')
        
        if date_from_str and date_to_str:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date()
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date()
        else:
            # Default to current month
            today = date.today()
            date_from = today.replace(day=1)
            date_to = today
        
        context['date_from'] = date_from
        context['date_to'] = date_to
        
        appointments = Appointment.objects.filter(
            appointment_date__range=[date_from, date_to]
        )
        
        # Revenue report
        context['revenue'] = {
            'total': appointments.filter(status='completed').aggregate(
                total=Sum('total_price')
            )['total'] or 0,
            'by_status': appointments.values('status').annotate(
                count=Count('id'),
                revenue=Sum('total_price')
            ),
        }
        
        # Stylist performance
        context['stylist_performance'] = Stylist.objects.annotate(
            appointment_count=Count(
                'appointments',
                filter=Q(
                    appointments__appointment_date__range=[date_from, date_to]
                )
            ),
            completed_count=Count(
                'appointments',
                filter=Q(
                    appointments__appointment_date__range=[date_from, date_to],
                    appointments__status='completed'
                )
            ),
            revenue=Sum(
                'appointments__total_price',
                filter=Q(
                    appointments__appointment_date__range=[date_from, date_to],
                    appointments__status='completed'
                )
            )
        ).order_by('-revenue')
        
        # Service popularity
        context['popular_services'] = Service.objects.annotate(
            booking_count=Count(
                'appointments',
                filter=Q(
                    appointments__appointment_date__range=[date_from, date_to]
                )
            )
        ).order_by('-booking_count')[:10]
        
        # Customer statistics
        context['customer_stats'] = {
            'new_customers': Customer.objects.filter(
                created_at__date__range=[date_from, date_to]
            ).count(),
            'returning_customers': Customer.objects.annotate(
                appointment_count=Count(
                    'appointments',
                    filter=Q(
                        appointments__appointment_date__range=[date_from, date_to]
                    )
                )
            ).filter(appointment_count__gt=1).count(),
        }
        
        return context

class ManageServicesView(AdminRequiredMixin, ListView):
    """Admin view to manage services"""
    model = Service
    template_name = 'admin_panel/manage_services.html'
    context_object_name = 'services'
    
    def get_queryset(self):
        return Service.objects.all().order_by('category', 'name')


@login_required
def add_service(request):
    """Add a new service"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can add services.')
        return redirect('home')
    
    if request.method == 'POST':
        try:
            service = Service.objects.create(
                name=request.POST['name'],
                description=request.POST['description'],
                category=request.POST['category'],
                duration_minutes=request.POST['duration_minutes'],
                price=request.POST['price'],
                is_active=True
            )
            
            if request.FILES.get('image'):
                service.image = request.FILES['image']
                service.save()
            
            messages.success(request, f'Service "{service.name}" added successfully!')
        except Exception as e:
            messages.error(request, f'Error adding service: {str(e)}')
    
    return redirect('manage_services')


@login_required
def edit_service(request, pk):
    """Edit an existing service"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can edit services.')
        return redirect('home')
    
    service = get_object_or_404(Service, pk=pk)
    
    if request.method == 'POST':
        try:
            service.name = request.POST['name']
            service.description = request.POST['description']
            service.category = request.POST['category']
            service.duration_minutes = request.POST['duration_minutes']
            service.price = request.POST['price']
            
            if request.FILES.get('image'):
                service.image = request.FILES['image']
            
            service.save()
            messages.success(request, f'Service "{service.name}" updated successfully!')
        except Exception as e:
            messages.error(request, f'Error updating service: {str(e)}')
    
    return redirect('manage_services')


@login_required
def delete_service(request, pk):
    """Delete a service"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can delete services.')
        return redirect('home')
    
    service = get_object_or_404(Service, pk=pk)
    
    if request.method == 'POST':
        service_name = service.name
        service.delete()
        messages.success(request, f'Service "{service_name}" deleted successfully!')
    
    return redirect('manage_services')


@login_required
def toggle_service_status(request, pk):
    """Toggle service active/inactive status"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can change service status.')
        return redirect('home')
    
    service = get_object_or_404(Service, pk=pk)
    
    if request.method == 'POST':
        service.is_active = not service.is_active
        service.save()
        status = "activated" if service.is_active else "deactivated"
        messages.success(request, f'Service "{service.name}" {status}!')
    
    return redirect('manage_services')


# ============= STYLIST MANAGEMENT =============

class ManageStylistsView(AdminRequiredMixin, ListView):
    """Admin view to manage stylists"""
    model = Stylist
    template_name = 'admin_panel/manage_stylists.html'
    context_object_name = 'stylists'
    
    def get_queryset(self):
        return Stylist.objects.all().select_related('user').order_by('user__first_name')


@login_required
def add_stylist(request):
    """Add a new stylist"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can add stylists.')
        return redirect('home')
    
    if request.method == 'POST':
        try:
            # Create user account
            user = User.objects.create_user(
                username=request.POST['username'],
                email=request.POST['email'],
                password=request.POST['password'],
                first_name=request.POST['first_name'],
                last_name=request.POST['last_name'],
                phone_number=request.POST.get('phone_number', ''),
                role='stylist'
            )
            
            # Create stylist profile
            stylist = Stylist.objects.create(
                user=user,
                specialization=request.POST['specialization'],
                experience_years=request.POST['experience_years'],
                bio=request.POST.get('bio', ''),
                hourly_rate=request.POST.get('hourly_rate', 0),
                is_admin=request.POST.get('is_admin') == 'on'
            )
            
            if request.FILES.get('profile_image'):
                stylist.profile_image = request.FILES['profile_image']
                stylist.save()
            
            messages.success(
                request, 
                f'Stylist "{user.get_full_name()}" added successfully! '
                f'Username: {user.username}'
            )
        except Exception as e:
            messages.error(request, f'Error adding stylist: {str(e)}')
    
    return redirect('manage_stylists')


@login_required
def edit_stylist(request, pk):
    """Edit an existing stylist"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can edit stylists.')
        return redirect('home')
    
    stylist = get_object_or_404(Stylist, pk=pk)
    
    if request.method == 'POST':
        try:
            # Update user info
            user = stylist.user
            user.first_name = request.POST['first_name']
            user.last_name = request.POST['last_name']
            user.email = request.POST['email']
            user.phone_number = request.POST.get('phone_number', '')
            user.save()
            
            # Update stylist info
            stylist.specialization = request.POST['specialization']
            stylist.experience_years = request.POST['experience_years']
            stylist.bio = request.POST.get('bio', '')
            stylist.hourly_rate = request.POST.get('hourly_rate', 0)
            stylist.is_admin = request.POST.get('is_admin') == 'on'
            
            if request.FILES.get('profile_image'):
                stylist.profile_image = request.FILES['profile_image']
            
            stylist.save()
            messages.success(request, f'Stylist "{user.get_full_name()}" updated successfully!')
        except Exception as e:
            messages.error(request, f'Error updating stylist: {str(e)}')
    
    return redirect('manage_stylists')


@login_required
def toggle_stylist_availability(request, pk):
    """Toggle stylist availability"""
    if not (hasattr(request.user, 'stylist_profile') and 
            request.user.stylist_profile.is_admin):
        messages.error(request, 'Only admins can change stylist availability.')
        return redirect('home')
    
    stylist = get_object_or_404(Stylist, pk=pk)
    
    if request.method == 'POST':
        stylist.is_available = not stylist.is_available
        stylist.save()
        status = "available" if stylist.is_available else "unavailable"
        messages.success(request, f'{stylist.user.get_full_name()} marked as {status}!')
    
    return redirect('manage_stylists')


# ============= STYLIST LOGIN =============
from django.contrib.auth import views as auth_views

class StylistLoginView(auth_views.LoginView):
    """Separate login view for stylists"""
    template_name = 'auth/stylist_login.html'
    
    def form_valid(self, form):
        # Check if user is a stylist
        user = form.get_user()
        if user.role != 'stylist':
            messages.error(self.request, 'This login is for stylists only. Please use customer login.')
            return redirect('stylist_login')
        
        return super().form_valid(form)
    
    def get_success_url(self):
        # Redirect to stylist dashboard after login
        return reverse_lazy('stylist_dashboard')

# AJAX view for getting available time slots (optional, for better UX)
from django.http import JsonResponse

@login_required
def get_available_slots(request):
    """Get available time slots for a stylist on a specific date"""
    stylist_id = request.GET.get('stylist_id')
    date_str = request.GET.get('date')
    
    if not stylist_id or not date_str:
        return JsonResponse({'error': 'Missing parameters'}, status=400)
    
    try:
        stylist = Stylist.objects.get(pk=stylist_id, is_available=True)
        appointment_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except (Stylist.DoesNotExist, ValueError):
        return JsonResponse({'error': 'Invalid data'}, status=400)
    
    # Get booked slots
    booked_slots = list(Appointment.objects.filter(
        stylist=stylist,
        appointment_date=appointment_date,
        status__in=['pending', 'confirmed', 'in_progress']
    ).values_list('start_time', flat=True))
    
    # Generate all possible slots
    all_slots = []
    current_time = datetime.strptime('09:00', '%H:%M').time()
    end_time = datetime.strptime('18:00', '%H:%M').time()
    
    while current_time <= end_time:
        all_slots.append(current_time.strftime('%H:%M'))
        dt = datetime.combine(appointment_date, current_time)
        dt += timedelta(minutes=30)
        current_time = dt.time()
    
    # Filter out booked slots
    available_slots = [
        slot for slot in all_slots
        if datetime.strptime(slot, '%H:%M').time() not in booked_slots
    ]
    
    return JsonResponse({'available_slots': available_slots})