from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.conf import settings
import time
import logging
from .models import User
from utils.async_email_service import async_email_service
from .serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    UserUpdateSerializer,
    UserListSerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
    ChangePasswordSerializer
)
logger = logging.getLogger(__name__)
@api_view(['POST'])
@permission_classes([AllowAny])
def fast_register(request):
    start_time = time.time()
    try:
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            refresh = RefreshToken.for_user(user)
            try:
                success, message = async_email_service.send_welcome_email(user)
                if success:
                    logger.info(f"📧 Welcome email queued for {user.email}")
                else:
                    logger.warning(f"⚠️ Welcome email queue failed for {user.email}: {message}")
            except Exception as e:
                logger.error(f"❌ Welcome email queue error for {user.email}: {e}")
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'message': 'Compte créé avec succès! Un email de bienvenue vous sera envoyé.',
                'user': UserProfileSerializer(user).data,
                'tokens': {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                },
                'performance': {
                    'response_time_ms': round(processing_time, 2),
                    'email_queued': True
                }
            }, status=status.HTTP_201_CREATED)
        else:
            return Response({
                'message': 'Données invalides',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Registration error: {e}")
        return Response({
            'message': f'Erreur lors de la création du compte: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([AllowAny])
def fast_login(request):
    start_time = time.time()
    try:
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email'].lower().strip()
            password = serializer.validated_data['password']
            user = authenticate(request, username=email, password=password)
            if user:
                if user.is_active:
                    refresh = RefreshToken.for_user(user)
                    from django.utils import timezone
                    try:
                        User.objects.filter(id=user.id).update(last_login=timezone.now())
                    except:
                        pass
                    processing_time = (time.time() - start_time) * 1000
                    return Response({
                        'message': 'Connexion réussie',
                        'user': UserProfileSerializer(user).data,
                        'tokens': {
                            'access': str(refresh.access_token),
                            'refresh': str(refresh),
                        },
                        'performance': {
                            'response_time_ms': round(processing_time, 2)
                        }
                    })
                else:
                    return Response({
                        'message': 'Compte désactivé'
                    }, status=status.HTTP_401_UNAUTHORIZED)
            else:
                return Response({
                    'message': 'Email ou mot de passe incorrect'
                }, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({
                'message': 'Données invalides',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Login error: {e}")
        return Response({
            'message': f'Erreur de connexion: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([AllowAny])
def fast_password_reset(request):
    start_time = time.time()
    try:
        serializer = PasswordResetRequestSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email'].lower().strip()
            try:
                user = User.objects.get(email__iexact=email)
                token = default_token_generator.make_token(user)
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
                reset_url = f"{frontend_url}/reset-password/{uid}/{token}/"
                try:
                    success, message = async_email_service.send_password_reset_email(
                        user, token, reset_url
                    )
                    if success:
                        logger.info(f"🔐 Password reset email queued for {user.email}")
                    else:
                        logger.warning(f"⚠️ Password reset email queue failed: {message}")
                except Exception as e:
                    logger.error(f"❌ Password reset email queue error: {e}")
                processing_time = (time.time() - start_time) * 1000
                return Response({
                    'message': 'Un email de réinitialisation vous sera envoyé si le compte existe.',
                    'performance': {
                        'response_time_ms': round(processing_time, 2),
                        'email_queued': True
                    }
                })
            except User.DoesNotExist:
                processing_time = (time.time() - start_time) * 1000
                return Response({
                    'message': 'Un email de réinitialisation vous sera envoyé si le compte existe.',
                    'performance': {
                        'response_time_ms': round(processing_time, 2),
                        'user_exists': False
                    }
                })
        else:
            return Response({
                'message': 'Email invalide',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Password reset error: {e}")
        return Response({
            'message': f'Erreur lors de la demande de réinitialisation: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([AllowAny])
def fast_password_reset_confirm(request):
    start_time = time.time()
    try:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if serializer.is_valid():
            uid = serializer.validated_data['uid']
            token = serializer.validated_data['token']
            new_password = serializer.validated_data['new_password']
            try:
                user_id = force_str(urlsafe_base64_decode(uid))
                user = User.objects.get(pk=user_id)
                if default_token_generator.check_token(user, token):
                    user.set_password(new_password)
                    user.save(update_fields=['password'])
                    processing_time = (time.time() - start_time) * 1000
                    return Response({
                        'message': 'Mot de passe mis à jour avec succès',
                        'performance': {
                            'response_time_ms': round(processing_time, 2)
                        }
                    })
                else:
                    return Response({
                        'message': 'Token de réinitialisation invalide ou expiré'
                    }, status=status.HTTP_400_BAD_REQUEST)
            except (TypeError, ValueError, OverflowError, User.DoesNotExist):
                return Response({
                    'message': 'Lien de réinitialisation invalide'
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'message': 'Données invalides',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Password reset confirm error: {e}")
        return Response({
            'message': f'Erreur lors de la réinitialisation: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fast_profile(request):
    start_time = time.time()
    try:
        user = request.user
        serializer = UserProfileSerializer(user)
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'user': serializer.data,
            'performance': {
                'response_time_ms': round(processing_time, 2)
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Profile retrieval error: {e}")
        return Response({
            'message': f'Erreur lors de la récupération du profil: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def fast_update_profile(request):
    start_time = time.time()
    try:
        user = request.user
        serializer = UserUpdateSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'message': 'Profil mis à jour avec succès',
                'user': UserProfileSerializer(user).data,
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            })
        else:
            return Response({
                'message': 'Données invalides',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Profile update error: {e}")
        return Response({
            'message': f'Erreur lors de la mise à jour du profil: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def fast_change_password(request):
    start_time = time.time()
    try:
        serializer = ChangePasswordSerializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            old_password = serializer.validated_data['old_password']
            new_password = serializer.validated_data['new_password']
            if not user.check_password(old_password):
                return Response({
                    'message': 'Ancien mot de passe incorrect'
                }, status=status.HTTP_400_BAD_REQUEST)
            user.set_password(new_password)
            user.save(update_fields=['password'])
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'message': 'Mot de passe modifié avec succès',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            })
        else:
            return Response({
                'message': 'Données invalides',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Password change error: {e}")
        return Response({
            'message': f'Erreur lors du changement de mot de passe: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fast_search_users(request):
    start_time = time.time()
    try:
        query = request.query_params.get('q', '').strip()
        if not query or len(query) < 2:
            return Response({
                'users': [],
                'message': 'Veuillez saisir au moins 2 caractères'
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
        ).only(
            'id', 'email', 'first_name', 'last_name', 'avatar'
        ).order_by('first_name', 'last_name')[:20]
        serializer = UserListSerializer(users, many=True)
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'users': serializer.data,
            'query': query,
            'total_found': len(serializer.data),
            'performance': {
                'response_time_ms': round(processing_time, 2)
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ User search error: {e}")
        return Response({
            'message': f'Erreur lors de la recherche: {str(e)}',
            'users': [],
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def email_queue_stats(request):
    try:
        stats = async_email_service.get_queue_stats()
        return Response(stats)
    except Exception as e:
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)