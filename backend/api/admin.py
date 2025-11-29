from django.contrib import admin
from .models import (
    SubscriptionPlan, UserSubscription, UsageTracking,
    ConversionRecord, SavedFile, UserSettings
)


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'display_name', 'price', 'conversions_per_day', 'max_file_size_mb', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'display_name')


@admin.register(UserSubscription)
class UserSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'start_date', 'end_date', 'is_active', 'is_expired')
    list_filter = ('is_active', 'plan', 'start_date')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('start_date',)


@admin.register(UsageTracking)
class UsageTrackingAdmin(admin.ModelAdmin):
    list_display = ('user', 'date', 'conversions_count', 'total_file_size_mb')
    list_filter = ('date',)
    search_fields = ('user__username',)
    date_hierarchy = 'date'


@admin.register(ConversionRecord)
class ConversionRecordAdmin(admin.ModelAdmin):
    list_display = ('user', 'original_filename', 'conversion_type', 'status', 'conversion_date')
    list_filter = ('conversion_type', 'status', 'conversion_date')
    search_fields = ('user__username', 'original_filename', 'pdf_filename')
    date_hierarchy = 'conversion_date'
    readonly_fields = ('conversion_date',)


@admin.register(SavedFile)
class SavedFileAdmin(admin.ModelAdmin):
    list_display = ('user', 'filename', 'file_type', 'file_size', 'uploaded_at')
    list_filter = ('file_type', 'uploaded_at')
    search_fields = ('user__username', 'filename')
    date_hierarchy = 'uploaded_at'


@admin.register(UserSettings)
class UserSettingsAdmin(admin.ModelAdmin):
    list_display = ('user', 'email_notifications', 'theme', 'preferred_language')
    list_filter = ('email_notifications', 'theme')
    search_fields = ('user__username',)

