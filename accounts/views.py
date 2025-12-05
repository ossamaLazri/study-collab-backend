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
from .models import User
from utils.email_service import email_service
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
import logging
logger = logging.getLogger(__name__)
@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        try:
            success, message = email_service.send_welcome_email(user)
            if success:
                logger.info(f"Welcome email sent successfully to {user.email}")
            else:
                logger.error(f"Failed to send welcome email to {user.email}: {message}")
        except Exception as e:
            logger.error(f"Unexpected error sending welcome email to {user.email}: {e}")
        return Response({
            'message': 'Compte créé avec succès',
            'user': UserProfileSerializer(user).data,
            'tokens': {
                'access': str(refresh.access_token),
                'refresh': str(refresh)
            }
        }, status=status.HTTP_201_CREATED)
    return Response({
        'message': 'Erreur dans les données saisies',
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    serializer = UserLoginSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)
        return Response({
            'message': 'Connexion réussie',
            'user': UserProfileSerializer(user).data,
            'tokens': {
                'access': str(refresh.access_token),
                'refresh': str(refresh)
            }
        }, status=status.HTTP_200_OK)
    return Response({
        'message': 'Erreur dans les données de connexion',
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    try:
        refresh_token = request.data.get('refresh_token')
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({
            'message': 'Déconnexion réussie'
        }, status=status.HTTP_200_OK)
    except Exception:
        return Response({
            'message': 'Erreur lors de la déconnexion'
        }, status=status.HTTP_400_BAD_REQUEST)
class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    def get_object(self):
        return self.request.user
    def get_serializer_class(self):
        if self.request.method == 'PATCH' or self.request.method == 'PUT':
            return UserUpdateSerializer
        return UserProfileSerializer
    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        return Response({
            'message': 'Profil mis à jour avec succès',
            'user': response.data
        })
class UserSearchView(generics.ListAPIView):
    serializer_class = UserListSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        query = self.request.query_params.get('q', '')
        if query:
            return User.objects.filter(
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query) |
                Q(email__icontains=query) |
                Q(username__icontains=query)
            ).exclude(id=self.request.user.id).order_by('first_name', 'last_name')
        return User.objects.exclude(id=self.request.user.id).order_by('first_name', 'last_name')[:10]
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        return Response({
            'message': 'Données invalides',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    user = request.user
    new_password = serializer.validated_data['new_password']
    ip_address = request.META.get('HTTP_X_FORWARDED_FOR',
                                 request.META.get('REMOTE_ADDR', 'unknown'))
    user_agent = request.META.get('HTTP_USER_AGENT', 'unknown')
    try:
        user.set_password(new_password)
        user.save(update_fields=['password'])
        logger.info(f"Password changed successfully for user {user.id} ({user.email}) from {ip_address}")
        try:
            from utils.email_service import email_service
            pass
        except Exception as email_error:
            logger.warning(f"Failed to send password change notification email: {email_error}")
        return Response({
            'message': 'Mot de passe modifié avec succès',
            'success': True
        }, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Unexpected error changing password for user {user.id}: {str(e)}")
        return Response({
            'message': 'Erreur lors du changement de mot de passe',
            'success': False
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([AllowAny])
def validate_reset_token(request):
    token = request.GET.get('token')
    if not token:
        return Response({
            'valid': False,
            'message': 'Token requis'
        }, status=status.HTTP_400_BAD_REQUEST)
    from utils.password_reset_service import password_reset_service
    token_valid, user, error_message = password_reset_service._validate_token(token)
    if token_valid and user:
        return Response({
            'valid': True,
            'message': 'Token valide',
            'user_info': {
                'email': user.email,
                'first_name': user.first_name
            }
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            'valid': False,
            'message': error_message or 'Token invalide'
        }, status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@permission_classes([AllowAny])
def request_password_reset(request):
    serializer = PasswordResetRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            'message': 'Données invalides',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    email = serializer.validated_data['email']
    ip_address = request.META.get('HTTP_X_FORWARDED_FOR',
                                 request.META.get('REMOTE_ADDR', 'unknown'))
    user_agent = request.META.get('HTTP_USER_AGENT', 'unknown')
    from utils.password_reset_service import password_reset_service
    success, message, metadata = password_reset_service.request_password_reset(
        email=email,
        ip_address=ip_address,
        user_agent=user_agent
    )
    if not success:
        logger.warning(f"Password reset request failed: {message}, metadata: {metadata}")
    else:
        logger.info(f"Password reset requested for {email}")
    if success:
        return Response({
            'message': message,
            'success': True
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            'message': message,
            'success': False
        }, status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    serializer = PasswordResetConfirmSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            'message': 'Données invalides',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    reset_token = serializer.validated_data['token']
    new_password = serializer.validated_data['password']
    ip_address = request.META.get('HTTP_X_FORWARDED_FOR',
                                 request.META.get('REMOTE_ADDR', 'unknown'))
    user_agent = request.META.get('HTTP_USER_AGENT', 'unknown')
    from utils.password_reset_service import password_reset_service
    success, message, metadata = password_reset_service.reset_password(
        reset_token=reset_token,
        new_password=new_password,
        ip_address=ip_address,
        user_agent=user_agent
    )
    if not success:
        logger.warning(f"Password reset failed: {message}, metadata: {metadata}")
    else:
        logger.info(f"Password successfully reset for user {metadata.get('user_id', 'unknown')}")
    if success:
        return Response({
            'message': message,
            'success': True
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            'message': message,
            'success': False
        }, status=status.HTTP_400_BAD_REQUEST)