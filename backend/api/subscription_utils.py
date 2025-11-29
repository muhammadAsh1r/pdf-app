from django.utils import timezone
from datetime import date
from .models import UserSubscription, UsageTracking, SubscriptionPlan


def get_user_subscription(user):
    """Get user's active subscription"""
    try:
        subscription = UserSubscription.objects.get(user=user, is_active=True)
        if subscription.is_expired:
            subscription.is_active = False
            subscription.save()
            # Revert to basic plan
            basic_plan = SubscriptionPlan.objects.get(name='basic')
            subscription.plan = basic_plan
            subscription.is_active = True
            subscription.save()
        return subscription
    except UserSubscription.DoesNotExist:
        # Create default basic subscription
        basic_plan = SubscriptionPlan.objects.get_or_create(
            name='basic',
            defaults={
                'display_name': 'Basic (Free)',
                'price': 0.00,
                'conversions_per_day': 10,
                'max_file_size_mb': 5,
                'features': {}
            }
        )[0]
        subscription = UserSubscription.objects.create(
            user=user,
            plan=basic_plan,
            is_active=True
        )
        return subscription


def check_conversion_limit(user):
    """Check if user has reached daily conversion limit"""
    subscription = get_user_subscription(user)
    plan = subscription.plan
    
    # Unlimited conversions
    if plan.conversions_per_day == -1:
        return True, None
    
    # Check today's usage
    today = timezone.now().date()
    usage, created = UsageTracking.objects.get_or_create(
        user=user,
        date=today,
        defaults={'conversions_count': 0, 'total_file_size_mb': 0.00}
    )
    
    if usage.conversions_count >= plan.conversions_per_day:
        return False, f"Daily conversion limit reached ({plan.conversions_per_day} conversions/day). Upgrade to Pro for unlimited conversions."
    
    return True, None


def check_file_size_limit(user, file_size_bytes):
    """Check if file size is within plan limits"""
    subscription = get_user_subscription(user)
    plan = subscription.plan
    
    # Unlimited file size
    if plan.max_file_size_mb == -1:
        return True, None
    
    file_size_mb = file_size_bytes / (1024 * 1024)
    if file_size_mb > plan.max_file_size_mb:
        return False, f"File size ({file_size_mb:.2f}MB) exceeds plan limit ({plan.max_file_size_mb}MB). Upgrade to Pro for larger files."
    
    return True, None


def record_conversion(user, file_size_bytes, conversion_type='single'):
    """Record a conversion for usage tracking"""
    today = timezone.now().date()
    file_size_mb = file_size_bytes / (1024 * 1024)
    
    usage, created = UsageTracking.objects.get_or_create(
        user=user,
        date=today,
        defaults={'conversions_count': 0, 'total_file_size_mb': 0.00}
    )
    
    usage.conversions_count += 1
    usage.total_file_size_mb += file_size_mb
    usage.save()


def get_user_usage_stats(user, days=30):
    """Get user usage statistics for the last N days"""
    from_date = timezone.now().date() - timezone.timedelta(days=days)
    
    usage_records = UsageTracking.objects.filter(
        user=user,
        date__gte=from_date
    ).order_by('date')
    
    total_conversions = sum(record.conversions_count for record in usage_records)
    total_size_mb = sum(float(record.total_file_size_mb) for record in usage_records)
    
    return {
        'total_conversions': total_conversions,
        'total_size_mb': total_size_mb,
        'daily_breakdown': [
            {
                'date': record.date.isoformat(),
                'conversions': record.conversions_count,
                'size_mb': float(record.total_file_size_mb)
            }
            for record in usage_records
        ]
    }

