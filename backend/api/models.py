from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import datetime, timedelta


class SubscriptionPlan(models.Model):
    """Subscription plan definitions"""
    PLAN_CHOICES = [
        ('basic', 'Basic (Free)'),
        ('pro', 'Pro'),
        ('business', 'Business'),
    ]
    
    name = models.CharField(max_length=50, choices=PLAN_CHOICES, unique=True)
    display_name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    conversions_per_day = models.IntegerField(default=10)  # -1 for unlimited
    max_file_size_mb = models.IntegerField(default=5)  # -1 for unlimited
    features = models.JSONField(default=dict)  # Store feature flags
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return self.display_name


class UserSubscription(models.Model):
    """User subscription information"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='subscription')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.SET_NULL, null=True)
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField(null=True, blank=True)  # For paid plans
    is_active = models.BooleanField(default=True)
    stripe_subscription_id = models.CharField(max_length=255, blank=True, null=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.plan.display_name if self.plan else 'No Plan'}"
    
    @property
    def is_expired(self):
        if self.end_date and timezone.now() > self.end_date:
            return True
        return False


class UsageTracking(models.Model):
    """Track user usage for limits"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='usage')
    date = models.DateField(default=timezone.now)
    conversions_count = models.IntegerField(default=0)
    total_file_size_mb = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    class Meta:
        unique_together = ['user', 'date']
        indexes = [
            models.Index(fields=['user', 'date']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.date} - {self.conversions_count} conversions"


class ConversionRecord(models.Model):
    """Store conversion history with details"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conversions')
    original_filename = models.CharField(max_length=255)
    pdf_filename = models.CharField(max_length=255)
    file_size = models.BigIntegerField()  # in bytes
    conversion_date = models.DateTimeField(auto_now_add=True)
    conversion_type = models.CharField(max_length=50)  # 'single' or 'batch'
    status = models.CharField(max_length=20, default='success')  # 'success', 'failed'
    
    class Meta:
        ordering = ['-conversion_date']
        indexes = [
            models.Index(fields=['user', '-conversion_date']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.original_filename} - {self.conversion_date}"


class SavedFile(models.Model):
    """User's saved files"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_files')
    filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    file_size = models.BigIntegerField()
    file_type = models.CharField(max_length=50)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    description = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.filename}"


class UserSettings(models.Model):
    """User preferences and settings"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='settings')
    email_notifications = models.BooleanField(default=True)
    auto_delete_conversions = models.BooleanField(default=False)
    conversion_retention_days = models.IntegerField(default=30)
    preferred_language = models.CharField(max_length=10, default='en')
    theme = models.CharField(max_length=20, default='light')  # 'light', 'dark', 'auto'
    
    def __str__(self):
        return f"{self.user.username} - Settings"

