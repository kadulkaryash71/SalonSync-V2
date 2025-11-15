from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count, Sum, Q
from datetime import date, timedelta

class StylistRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin to ensure user is a stylist"""
    def test_func(self):
        return hasattr(self.request.user, 'stylist_profile')


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin to ensure user is a parlour admin"""
    def test_func(self):
        return (hasattr(self.request.user, 'stylist_profile') and 
                self.request.user.stylist_profile.is_admin)