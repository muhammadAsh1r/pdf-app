from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

urlpatterns = [
    # Authentication
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/me/', views.UserProfileView.as_view(), name='user_profile'),
    path('auth/google/', views.GoogleOAuthView.as_view(), name='google_oauth'),
    
    # Conversion
    path('convert/', views.ConvertToPDFView.as_view(), name='convert_to_pdf'),
    path('convert/batch/', views.BatchConvertToPDFView.as_view(), name='batch_convert_to_pdf'),
    path('history/', views.ConversionHistoryView.as_view(), name='conversion_history'),
    path('history/<str:history_id>/download/', views.DownloadHistoryPDFView.as_view(), name='download_history_pdf'),
    
    # Premium Features
    path('subscription/plans/', views.SubscriptionPlansView.as_view(), name='subscription_plans'),
    path('subscription/', views.UserSubscriptionView.as_view(), name='user_subscription'),
    path('analytics/', views.UsageAnalyticsView.as_view(), name='usage_analytics'),
    path('settings/', views.UserSettingsView.as_view(), name='user_settings'),
    path('files/', views.SavedFilesView.as_view(), name='saved_files'),
    path('files/<int:file_id>/', views.SavedFilesView.as_view(), name='delete_saved_file'),
    path('admin/dashboard/', views.AdminDashboardView.as_view(), name='admin_dashboard'),
]

