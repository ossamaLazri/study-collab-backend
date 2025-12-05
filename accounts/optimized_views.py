from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q, Prefetch
from django.utils import timezone
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
import hashlib
import json
import time
from .models import User
from .serializers import UserSerializer, UserRegistrationSerializer, UserListSerializer
class AuthCacheManager:
    @staticmethod
    def get_user_cache_key(user_id):
        return f"user_profile:{user_id}"
    @staticmethod
    def get_search_cache_key(query):
        query_hash = hashlib.md5(query.encode()).hexdigest()[:12]
        return f"user_search:{query_hash}"
    @staticmethod
    def cache_user_profile(user):
        cache_key = AuthCacheManager.get_user_cache_key(user.id)
        user_data = UserSerializer(user).data
        cache.set(cache_key, user_data, 600)
        return user_data
    @staticmethod
    def get_cached_user_profile(user_id):
        cache_key = AuthCacheManager.get_user_cache_key(user_id)
        return cache.get(cache_key)
    @staticmethod
    def invalidate_user_cache(user_id):
        cache_key = AuthCacheManager.get_user_cache_key(user_id)
        cache.delete(cache_key)
@api_view(['POST'])
@permission_classes([AllowAny])
def optimized_login(request):
    start_time = time.time()
    try:
        email = request.data.get('email', '').strip().lower()
        password = request.data.get('password', '')
        if not email or not password:
            return Response({
                'message': 'البريد الإلكتروني وكلمة المرور مطلوبان'
            }, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_email(email)
        except ValidationError:
            return Response({
                'message': 'البريد الإلكتروني غير صحيح'
            }, status=status.HTTP_400_BAD_REQUEST)
        rate_limit_key = f"login_attempts:{email}"
        attempts = cache.get(rate_limit_key, 0)
        if attempts >= 5:
            return Response({
                'message': 'تم تجاوز عدد محاولات تسجيل الدخول المسموح'
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)
        user = authenticate(request, username=email, password=password)
        if not user:
            cache.set(rate_limit_key, attempts + 1, 60)
            return Response({
                'message': 'البريد الإلكتروني أو كلمة المرور غير صحيحة'
            }, status=status.HTTP_401_UNAUTHORIZED)
        if not user.is_active:
            return Response({
                'message': 'الحساب غير مفعل'
            }, status=status.HTTP_401_UNAUTHORIZED)
        cache.delete(rate_limit_key)
        refresh = RefreshToken.for_user(user)
        access_token = refresh.access_token
        user_data = AuthCacheManager.cache_user_profile(user)
        from django.db import connection
        if connection.features.has_select_for_update:
            User.objects.filter(id=user.id).update(last_login=timezone.now())
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'message': 'تم تسجيل الدخول بنجاح',
            'user': user_data,
            'tokens': {
                'access': str(access_token),
                'refresh': str(refresh),
            },
            'performance': {
                'processing_time_ms': round(processing_time, 2)
            }
        })
    except Exception as e:
        return Response({
            'message': f'خطأ في تسجيل الدخول: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([AllowAny])
def optimized_register(request):
    start_time = time.time()
    try:
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response({
                'message': 'البريد الإلكتروني مطلوب',
                'errors': {'email': ['البريد الإلكتروني مطلوب']}
            }, status=status.HTTP_400_BAD_REQUEST)
        email_exists_key = f"email_exists:{email}"
        email_exists = cache.get(email_exists_key)
        if email_exists is None:
            email_exists = User.objects.filter(email__iexact=email).exists()
            cache.set(email_exists_key, email_exists, 300)
        if email_exists:
            return Response({
                'message': 'البريد الإلكتروني مستخدم بالفعل',
                'errors': {'email': ['البريد الإلكتروني مستخدم بالفعل']}
            }, status=status.HTTP_400_BAD_REQUEST)
        optimized_data = {
            **request.data,
            'email': email,
            'username': email,
            'first_name': request.data.get('first_name', '').strip(),
            'last_name': request.data.get('last_name', '').strip(),
        }
        serializer = UserRegistrationSerializer(data=optimized_data)
        if not serializer.is_valid():
            return Response({
                'message': 'بيانات التسجيل غير صحيحة',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            user = serializer.save()
            refresh = RefreshToken.for_user(user)
            access_token = refresh.access_token
            user_data = AuthCacheManager.cache_user_profile(user)
            cache.delete(email_exists_key)
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'message': 'تم إنشاء الحساب بنجاح',
            'user': user_data,
            'tokens': {
                'access': str(access_token),
                'refresh': str(refresh),
            },
            'performance': {
                'processing_time_ms': round(processing_time, 2)
            }
        }, status=status.HTTP_201_CREATED)
    except Exception as e:
        return Response({
            'message': f'خطأ في إنشاء الحساب: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def optimized_profile(request):
    try:
        cached_profile = AuthCacheManager.get_cached_user_profile(request.user.id)
        if cached_profile:
            return Response({
                'user': cached_profile,
                'cached': True
            })
        user = User.objects.select_related().get(id=request.user.id)
        user_data = AuthCacheManager.cache_user_profile(user)
        return Response({
            'user': user_data,
            'cached': False
        })
    except Exception as e:
        return Response({
            'message': f'خطأ في جلب الملف الشخصي: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def optimized_update_profile(request):
    try:
        user = request.user
        update_fields = []
        allowed_fields = ['first_name', 'last_name', 'phone', 'bio', 'major', 'university']
        for field in allowed_fields:
            if field in request.data:
                setattr(user, field, request.data[field])
                update_fields.append(field)
        if 'avatar' in request.FILES:
            user.avatar = request.FILES['avatar']
            update_fields.append('avatar')
        if not update_fields:
            return Response({
                'message': 'لا توجد حقول للتحديث'
            }, status=status.HTTP_400_BAD_REQUEST)
        user.save(update_fields=update_fields)
        user_data = AuthCacheManager.cache_user_profile(user)
        return Response({
            'message': 'تم تحديث الملف الشخصي بنجاح',
            'user': user_data
        })
    except Exception as e:
        return Response({
            'message': f'خطأ في تحديث الملف الشخصي: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def optimized_search_users(request):
    try:
        query = request.query_params.get('q', '').strip()
        if not query or len(query) < 2:
            return Response({
                'users': [],
                'message': 'يجب أن يكون البحث أكثر من حرف واحد'
            })
        cache_key = AuthCacheManager.get_search_cache_key(query)
        cached_results = cache.get(cache_key)
        if cached_results:
            return Response({
                'users': cached_results,
                'query': query,
                'cached': True
            })
        search_fields = Q(first_name__icontains=query) | Q(last_name__icontains=query)
        if '@' in query:
            search_fields |= Q(email__icontains=query)
        else:
            search_fields |= Q(username__icontains=query)
        users = User.objects.filter(
            search_fields,
            is_active=True
        ).exclude(
            id=request.user.id
        ).select_related().order_by('first_name', 'last_name')[:20]
        serializer = UserListSerializer(users, many=True)
        results = serializer.data
        cache.set(cache_key, results, 120)
        return Response({
            'users': results,
            'query': query,
            'total_found': len(results),
            'cached': False
        })
    except Exception as e:
        return Response({
            'message': f'خطأ في البحث: {str(e)}',
            'users': []
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def optimized_logout(request):
    try:
        refresh_token = request.data.get('refresh_token')
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except (TokenError, InvalidToken):
                pass
        AuthCacheManager.invalidate_user_cache(request.user.id)
        return Response({
            'message': 'تم تسجيل الخروج بنجاح'
        })
    except Exception as e:
        return Response({
            'message': f'خطأ في تسجيل الخروج: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([AllowAny])
def optimized_token_refresh(request):
    try:
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response({
                'message': 'رمز التحديث مطلوب'
            }, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            access_token = token.access_token
            return Response({
                'access': str(access_token),
                'message': 'تم تحديث الرمز بنجاح'
            })
        except (TokenError, InvalidToken):
            return Response({
                'message': 'رمز التحديث غير صحيح'
            }, status=status.HTTP_401_UNAUTHORIZED)
    except Exception as e:
        return Response({
            'message': f'خطأ في تحديث الرمز: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def batch_get_users(request):
    try:
        user_ids = request.data.get('user_ids', [])
        if not user_ids:
            return Response({
                'users': {},
                'message': 'لا توجد معرفات مستخدمين'
            })
        cached_users = {}
        missing_ids = []
        for user_id in user_ids:
            cached_user = AuthCacheManager.get_cached_user_profile(user_id)
            if cached_user:
                cached_users[str(user_id)] = cached_user
            else:
                missing_ids.append(user_id)
        if missing_ids:
            users = User.objects.filter(id__in=missing_ids).select_related()
            for user in users:
                user_data = AuthCacheManager.cache_user_profile(user)
                cached_users[str(user.id)] = user_data
        return Response({
            'users': cached_users,
            'total_found': len(cached_users)
        })
    except Exception as e:
        return Response({
            'message': f'خطأ في جلب المستخدمين: {str(e)}',
            'users': {}
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def auth_performance_stats(request):
    try:
        from django.db import connection
        stats = {
            'db_queries': len(connection.queries),
            'cache_backend': cache.__class__.__name__,
            'current_user_cached': AuthCacheManager.get_cached_user_profile(request.user.id) is not None,
            'timestamp': timezone.now().isoformat()
        }
        return Response(stats)
    except Exception as e:
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)