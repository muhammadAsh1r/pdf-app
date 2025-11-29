from django.core.management.base import BaseCommand
from api.models import SubscriptionPlan


class Command(BaseCommand):
    help = 'Initialize subscription plans'

    def handle(self, *args, **options):
        plans = [
            {
                'name': 'basic',
                'display_name': 'Basic (Free)',
                'price': 0.00,
                'conversions_per_day': 10,
                'max_file_size_mb': 5,
                'features': {
                    'unlimited_storage': False,
                    'priority_support': False,
                    'batch_conversion': True,
                    'advanced_tools': False
                }
            },
            {
                'name': 'pro',
                'display_name': 'Pro',
                'price': 9.99,
                'conversions_per_day': -1,  # Unlimited
                'max_file_size_mb': -1,  # Unlimited
                'features': {
                    'unlimited_storage': True,
                    'priority_support': True,
                    'batch_conversion': True,
                    'advanced_tools': True
                }
            },
            {
                'name': 'business',
                'display_name': 'Business',
                'price': 29.99,
                'conversions_per_day': -1,  # Unlimited
                'max_file_size_mb': -1,  # Unlimited
                'features': {
                    'unlimited_storage': True,
                    'priority_support': True,
                    'batch_conversion': True,
                    'advanced_tools': True,
                    'team_features': True,
                    'api_access': True
                }
            }
        ]
        
        for plan_data in plans:
            plan, created = SubscriptionPlan.objects.update_or_create(
                name=plan_data['name'],
                defaults=plan_data
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Created plan: {plan.display_name}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Updated plan: {plan.display_name}')
                )

