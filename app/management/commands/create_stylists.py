# parlour/management/commands/create_stylists.py

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from app.models import Stylist

User = get_user_model()

class Command(BaseCommand):
    help = 'Create sample stylist users'

    def handle(self, *args, **options):
        # Create admin stylist
        admin_user, created = User.objects.get_or_create(
            username='admin_stylist',
            defaults={
                'email': 'admin@beautyparlour.com',
                'first_name': 'Sarah',
                'last_name': 'Admin',
                'role': 'stylist',
                'is_staff': True,
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            
            Stylist.objects.create(
                user=admin_user,
                is_admin=True,
                specialization='Hair Styling & Management',
                experience_years=10,
                bio='Parlour owner and master stylist'
            )
            self.stdout.write(self.style.SUCCESS('Created admin stylist'))
        
        # Create regular stylist
        stylist_user, created = User.objects.get_or_create(
            username='stylist1',
            defaults={
                'email': 'stylist1@beautyparlour.com',
                'first_name': 'Emma',
                'last_name': 'Johnson',
                'role': 'stylist',
            }
        )
        if created:
            stylist_user.set_password('stylist123')
            stylist_user.save()
            
            Stylist.objects.create(
                user=stylist_user,
                is_admin=False,
                specialization='Makeup & Bridal',
                experience_years=5,
                bio='Specialist in bridal makeup and special occasions'
            )
            self.stdout.write(self.style.SUCCESS('Created regular stylist'))