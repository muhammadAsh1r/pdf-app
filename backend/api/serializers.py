from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from .models import (
    SubscriptionPlan, UserSubscription, UsageTracking, 
    ConversionRecord, SavedFile, UserSettings
)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'date_joined')
        read_only_fields = ('id', 'date_joined')


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, 
        required=True, 
        validators=[validate_password]
    )
    password2 = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = ('username', 'password', 'password2', 'email', 'first_name', 'last_name')

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError(
                {"password": "Password fields didn't match."}
            )
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        
        # Create default subscription (Basic/Free plan)
        basic_plan = SubscriptionPlan.objects.get_or_create(
            name='basic',
            defaults={
                'display_name': 'Basic (Free)',
                'price': 0.00,
                'conversions_per_day': 10,
                'max_file_size_mb': 5,
                'features': {'unlimited_storage': False, 'priority_support': False}
            }
        )[0]
        
        UserSubscription.objects.create(user=user, plan=basic_plan, is_active=True)
        UserSettings.objects.create(user=user)
        
        return user


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = '__all__'


class UserSubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)
    plan_id = serializers.PrimaryKeyRelatedField(
        queryset=SubscriptionPlan.objects.all(), 
        source='plan', 
        write_only=True, 
        required=False
    )
    
    class Meta:
        model = UserSubscription
        fields = ('id', 'plan', 'plan_id', 'start_date', 'end_date', 'is_active', 'is_expired')
        read_only_fields = ('id', 'start_date', 'is_expired')


class UsageTrackingSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsageTracking
        fields = ('date', 'conversions_count', 'total_file_size_mb')


class ConversionRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConversionRecord
        fields = ('id', 'original_filename', 'pdf_filename', 'file_size', 
                 'conversion_date', 'conversion_type', 'status')
        read_only_fields = ('id', 'conversion_date')


class SavedFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedFile
        fields = ('id', 'filename', 'file_size', 'file_type', 'uploaded_at', 'description')
        read_only_fields = ('id', 'uploaded_at')


class UserSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserSettings
        fields = ('email_notifications', 'auto_delete_conversions', 
                 'conversion_retention_days', 'preferred_language', 'theme')


class UserProfileSerializer(serializers.ModelSerializer):
    subscription = UserSubscriptionSerializer(read_only=True)
    settings = UserSettingsSerializer(read_only=True)
    today_usage = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 
                 'date_joined', 'subscription', 'settings', 'today_usage')
        read_only_fields = ('id', 'date_joined')
    
    def get_today_usage(self, obj):
        today = timezone.now().date()
        usage = UsageTracking.objects.filter(user=obj, date=today).first()
        if usage:
            return {
                'conversions_count': usage.conversions_count,
                'total_file_size_mb': float(usage.total_file_size_mb)
            }
        return {'conversions_count': 0, 'total_file_size_mb': 0.0}
