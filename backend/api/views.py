from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import UserRateThrottle
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.http import HttpResponse, FileResponse
from django.views.decorators.cache import cache_page
from django.core.cache import cache
from .serializers import (
    UserSerializer, UserRegistrationSerializer, UserProfileSerializer,
    SubscriptionPlanSerializer, UserSubscriptionSerializer, UsageTrackingSerializer,
    ConversionRecordSerializer, SavedFileSerializer, UserSettingsSerializer
)
from .utils import convert_document_to_pdf, validate_file
from .subscription_utils import (
    get_user_subscription, check_conversion_limit, check_file_size_limit,
    record_conversion, get_user_usage_stats
)
from .models import ConversionRecord, SavedFile, UserSettings, SubscriptionPlan
import os
import mimetypes
import zipfile
import uuid
import json
from datetime import datetime, timedelta
from django.utils import timezone
from django.conf import settings


class RegisterView(generics.CreateAPIView):
    """
    User registration endpoint
    """
    queryset = User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = UserRegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({
            'user': UserSerializer(user).data,
            'message': 'User created successfully'
        }, status=status.HTTP_201_CREATED)


class UserProfileView(APIView):
    """
    Get current user profile
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class ConvertRateThrottle(UserRateThrottle):
    rate = '10/m'  # 10 requests per minute


class BatchConvertRateThrottle(UserRateThrottle):
    rate = '5/m'  # 5 requests per minute


class ConvertToPDFView(APIView):
    """
    Convert uploaded document to PDF
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [ConvertRateThrottle]
    
    # Maximum file size: 10MB
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB in bytes

    def post(self, request):
        if 'file' not in request.FILES:
            return Response(
                {'error': 'No file provided. Please select a file to convert.'}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        uploaded_file = request.FILES['file']
        file_extension = os.path.splitext(uploaded_file.name)[1].lower()
        
        # Check subscription limits
        can_convert, error_msg = check_conversion_limit(request.user)
        if not can_convert:
            return Response(
                {'error': error_msg}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check file size limit based on subscription
        can_upload, error_msg = check_file_size_limit(request.user, uploaded_file.size)
        if not can_upload:
            return Response(
                {'error': error_msg}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate file size (absolute max)
        if uploaded_file.size > self.MAX_FILE_SIZE:
            return Response(
                {'error': f'File too large. Maximum file size is 10MB. Your file is {(uploaded_file.size / 1024 / 1024):.2f}MB.'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if uploaded_file.size == 0:
            return Response(
                {'error': 'File is empty. Please select a valid file.'}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate file type
        validation_error = validate_file(uploaded_file, file_extension)
        if validation_error:
            return Response(
                {'error': validation_error}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create media directory if it doesn't exist
        media_dir = settings.MEDIA_ROOT
        os.makedirs(media_dir, exist_ok=True)

        # Generate unique filename to avoid conflicts
        import uuid
        unique_filename = f"{uuid.uuid4()}_{uploaded_file.name}"
        temp_file_path = os.path.join(media_dir, unique_filename)
        pdf_path = None

        try:
            # Save uploaded file temporarily
            with open(temp_file_path, 'wb+') as destination:
                for chunk in uploaded_file.chunks():
                    destination.write(chunk)

            # Convert to PDF
            pdf_path = convert_document_to_pdf(temp_file_path, file_extension)
            
            # Read the PDF file and return as binary response
            with open(pdf_path, 'rb') as pdf_file:
                pdf_content = pdf_file.read()
            
            # Create HttpResponse with PDF content
            pdf_filename = os.path.splitext(uploaded_file.name)[0] + '.pdf'
            response = HttpResponse(pdf_content, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{pdf_filename}"'
            
            # Record conversion for usage tracking
            record_conversion(request.user, uploaded_file.size, 'single')
            
            # Store conversion record
            ConversionRecord.objects.create(
                user=request.user,
                original_filename=uploaded_file.name,
                pdf_filename=pdf_filename,
                file_size=uploaded_file.size,
                conversion_type='single',
                status='success'
            )
            
            # Store conversion history (session-based)
            store_conversion_history(request.user.id, uploaded_file.name, pdf_filename, pdf_content)
            
            return response

        except ValueError as e:
            # Handle unsupported file format
            error_msg = str(e)
            if 'Unsupported file format' in error_msg:
                return Response(
                    {'error': f'Unsupported file format. Please upload a .docx, .doc, .txt, or image file (JPG, PNG, GIF, BMP).'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            return Response(
                {'error': f'Invalid file: {error_msg}'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            # Generic error handling
            return Response(
                {'error': f'Conversion failed: {str(e)}. Please ensure your file is not corrupted and try again.'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        finally:
            # Always clean up temporary files
            if os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                except:
                    pass
            if pdf_path and os.path.exists(pdf_path):
                try:
                    os.remove(pdf_path)
                except:
                    pass


def store_conversion_history(user_id, original_filename, pdf_filename, pdf_content):
    """
    Store conversion history in cache (session-based, expires after 24 hours)
    """
    cache_key = f'conversion_history_{user_id}'
    history = cache.get(cache_key, [])
    
    # Add new conversion
    history.append({
        'id': str(uuid.uuid4()),
        'original_filename': original_filename,
        'pdf_filename': pdf_filename,
        'timestamp': datetime.now().isoformat(),
        'size': len(pdf_content)
    })
    
    # Keep only last 20 conversions
    if len(history) > 20:
        history = history[-20:]
    
    # Store for 24 hours
    cache.set(cache_key, history, 86400)


class BatchConvertToPDFView(APIView):
    """
    Convert multiple files to PDF and return as ZIP
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [BatchConvertRateThrottle]
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB per file
    MAX_FILES = 10  # Maximum 10 files per batch

    def post(self, request):
        if 'files' not in request.FILES:
            return Response(
                {'error': 'No files provided. Please select files to convert.'}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        uploaded_files = request.FILES.getlist('files')
        
        if len(uploaded_files) == 0:
            return Response(
                {'error': 'No files provided. Please select at least one file.'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check subscription limits for batch conversion
        can_convert, error_msg = check_conversion_limit(request.user)
        if not can_convert:
            return Response(
                {'error': error_msg}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check each file size
        total_size = 0
        for file in uploaded_files:
            can_upload, error_msg = check_file_size_limit(request.user, file.size)
            if not can_upload:
                return Response(
                    {'error': f'{file.name}: {error_msg}'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            total_size += file.size
        
        if len(uploaded_files) > self.MAX_FILES:
            return Response(
                {'error': f'Too many files. Maximum {self.MAX_FILES} files per batch.'}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        media_dir = settings.MEDIA_ROOT
        os.makedirs(media_dir, exist_ok=True)
        
        zip_filename = f"converted_pdfs_{uuid.uuid4()}.zip"
        zip_path = os.path.join(media_dir, zip_filename)
        temp_files = []
        pdf_files = []
        errors = []

        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for uploaded_file in uploaded_files:
                    file_extension = os.path.splitext(uploaded_file.name)[1].lower()
                    temp_file_path = None
                    pdf_path = None
                    
                    try:
                        # Validate file size
                        if uploaded_file.size > self.MAX_FILE_SIZE:
                            errors.append(f"{uploaded_file.name}: File too large (max 10MB)")
                            continue
                        
                        if uploaded_file.size == 0:
                            errors.append(f"{uploaded_file.name}: File is empty")
                            continue

                        # Validate file type
                        validation_error = validate_file(uploaded_file, file_extension)
                        if validation_error:
                            errors.append(f"{uploaded_file.name}: {validation_error}")
                            continue

                        # Save uploaded file temporarily
                        unique_filename = f"{uuid.uuid4()}_{uploaded_file.name}"
                        temp_file_path = os.path.join(media_dir, unique_filename)
                        temp_files.append(temp_file_path)
                        
                        with open(temp_file_path, 'wb+') as destination:
                            for chunk in uploaded_file.chunks():
                                destination.write(chunk)

                        # Convert to PDF
                        pdf_path = convert_document_to_pdf(temp_file_path, file_extension)
                        pdf_files.append(pdf_path)
                        
                        # Read PDF and add to zip
                        with open(pdf_path, 'rb') as pdf_file:
                            pdf_content = pdf_file.read()
                        
                        # Use original filename with .pdf extension
                        pdf_filename = os.path.splitext(uploaded_file.name)[0] + '.pdf'
                        zip_file.writestr(pdf_filename, pdf_content)
                        
                        # Record conversion
                        record_conversion(request.user, uploaded_file.size, 'batch')
                        ConversionRecord.objects.create(
                            user=request.user,
                            original_filename=uploaded_file.name,
                            pdf_filename=pdf_filename,
                            file_size=uploaded_file.size,
                            conversion_type='batch',
                            status='success'
                        )
                        # Store in history
                        store_conversion_history(request.user.id, uploaded_file.name, pdf_filename, pdf_content)
                        
                    except Exception as e:
                        errors.append(f"{uploaded_file.name}: {str(e)}")
                    finally:
                        # Clean up temp files
                        if temp_file_path and os.path.exists(temp_file_path):
                            try:
                                os.remove(temp_file_path)
                            except:
                                pass

            # Read zip file
            with open(zip_path, 'rb') as zip_file:
                zip_content = zip_file.read()
            
            # Create response
            response = HttpResponse(zip_content, content_type='application/zip')
            response['Content-Disposition'] = f'attachment; filename="converted_pdfs.zip"'
            
            # Add errors to response headers if any
            if errors:
                response['X-Conversion-Errors'] = json.dumps(errors)
            
            return response

        except Exception as e:
            return Response(
                {'error': f'Batch conversion failed: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        finally:
            # Clean up zip file
            if os.path.exists(zip_path):
                try:
                    os.remove(zip_path)
                except:
                    pass
            # Clean up PDF files
            for pdf_file in pdf_files:
                if os.path.exists(pdf_file):
                    try:
                        os.remove(pdf_file)
                    except:
                        pass


class ConversionHistoryView(APIView):
    """
    Get conversion history for the current user
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cache_key = f'conversion_history_{request.user.id}'
        history = cache.get(cache_key, [])
        return Response({'history': history})


class DownloadHistoryPDFView(APIView):
    """
    Re-download a PDF from conversion history
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, history_id):
        cache_key = f'conversion_history_{request.user.id}'
        history = cache.get(cache_key, [])
        
        # Find the conversion in history
        conversion = next((item for item in history if item['id'] == history_id), None)
        
        if not conversion:
            return Response(
                {'error': 'Conversion not found in history'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Note: In a real implementation, you'd store the PDF content or regenerate it
        # For now, we'll return an error suggesting to convert again
        return Response(
            {'error': 'PDF not available for re-download. Please convert the file again.'}, 
            status=status.HTTP_404_NOT_FOUND
        )


# ==================== PREMIUM FEATURES ====================

class SubscriptionPlansView(APIView):
    """Get all available subscription plans"""
    permission_classes = [AllowAny]

    def get(self, request):
        plans = SubscriptionPlan.objects.filter(is_active=True)
        serializer = SubscriptionPlanSerializer(plans, many=True)
        return Response(serializer.data)


class UserSubscriptionView(APIView):
    """Get or update user subscription"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        subscription = get_user_subscription(request.user)
        serializer = UserSubscriptionSerializer(subscription)
        return Response(serializer.data)

    def post(self, request):
        """Upgrade subscription (in real app, this would integrate with payment)"""
        plan_name = request.data.get('plan')
        try:
            plan = SubscriptionPlan.objects.get(name=plan_name, is_active=True)
            subscription = get_user_subscription(request.user)
            subscription.plan = plan
            subscription.save()
            serializer = UserSubscriptionSerializer(subscription)
            return Response(serializer.data)
        except SubscriptionPlan.DoesNotExist:
            return Response(
                {'error': 'Invalid subscription plan'}, 
                status=status.HTTP_400_BAD_REQUEST
            )


class UsageAnalyticsView(APIView):
    """Get user usage analytics"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        days = int(request.query_params.get('days', 30))
        stats = get_user_usage_stats(request.user, days)
        
        # Get conversion records
        conversions = ConversionRecord.objects.filter(
            user=request.user
        ).order_by('-conversion_date')[:100]
        
        conversion_serializer = ConversionRecordSerializer(conversions, many=True)
        
        return Response({
            'usage_stats': stats,
            'recent_conversions': conversion_serializer.data,
            'subscription': UserSubscriptionSerializer(get_user_subscription(request.user)).data
        })


class UserSettingsView(APIView):
    """Get or update user settings"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        settings, created = UserSettings.objects.get_or_create(user=request.user)
        serializer = UserSettingsSerializer(settings)
        return Response(serializer.data)

    def put(self, request):
        settings, created = UserSettings.objects.get_or_create(user=request.user)
        serializer = UserSettingsSerializer(settings, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SavedFilesView(APIView):
    """Manage user's saved files"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        files = SavedFile.objects.filter(user=request.user)
        serializer = SavedFileSerializer(files, many=True)
        return Response(serializer.data)

    def post(self, request):
        """Save a file"""
        if 'file' not in request.FILES:
            return Response(
                {'error': 'No file provided'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        uploaded_file = request.FILES['file']
        media_dir = settings.MEDIA_ROOT / 'saved_files' / str(request.user.id)
        os.makedirs(media_dir, exist_ok=True)
        
        # Save file
        file_path = os.path.join(media_dir, uploaded_file.name)
        with open(file_path, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)
        
        # Create record
        saved_file = SavedFile.objects.create(
            user=request.user,
            filename=uploaded_file.name,
            file_path=file_path,
            file_size=uploaded_file.size,
            file_type=os.path.splitext(uploaded_file.name)[1],
            description=request.data.get('description', '')
        )
        
        serializer = SavedFileSerializer(saved_file)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def delete(self, request, file_id):
        """Delete a saved file"""
        try:
            saved_file = SavedFile.objects.get(id=file_id, user=request.user)
            if os.path.exists(saved_file.file_path):
                os.remove(saved_file.file_path)
            saved_file.delete()
            return Response({'message': 'File deleted successfully'})
        except SavedFile.DoesNotExist:
            return Response(
                {'error': 'File not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )


class AdminDashboardView(APIView):
    """Admin dashboard statistics"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Check if user is admin/staff
        if not request.user.is_staff:
            return Response(
                {'error': 'Admin access required'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        from django.db.models import Count, Sum
        from django.utils import timezone
        from datetime import timedelta
        
        # Total statistics
        total_users = User.objects.count()
        total_conversions = ConversionRecord.objects.count()
        total_subscriptions = UserSubscription.objects.filter(is_active=True).count()
        
        # Recent activity (last 30 days)
        thirty_days_ago = timezone.now() - timedelta(days=30)
        recent_conversions = ConversionRecord.objects.filter(
            conversion_date__gte=thirty_days_ago
        ).count()
        
        # Subscription breakdown
        subscription_breakdown = UserSubscription.objects.filter(
            is_active=True
        ).values('plan__name').annotate(
            count=Count('id')
        )
        
        # Daily conversions (last 30 days)
        daily_conversions = ConversionRecord.objects.filter(
            conversion_date__gte=thirty_days_ago
        ).extra(
            select={'day': 'date(conversion_date)'}
        ).values('day').annotate(
            count=Count('id')
        ).order_by('day')
        
        return Response({
            'total_users': total_users,
            'total_conversions': total_conversions,
            'total_subscriptions': total_subscriptions,
            'recent_conversions_30d': recent_conversions,
            'subscription_breakdown': list(subscription_breakdown),
            'daily_conversions': list(daily_conversions)
        })


class GoogleOAuthView(APIView):
    """Google OAuth login endpoint"""
    permission_classes = [AllowAny]

    def post(self, request):
        # In a real implementation, you would:
        # 1. Verify the Google token
        # 2. Get user info from Google
        # 3. Create or get user
        # 4. Return JWT tokens
        
        # For now, return a placeholder
        return Response(
            {'error': 'Google OAuth not fully implemented. Please use regular login.'}, 
            status=status.HTTP_501_NOT_IMPLEMENTED
        )

