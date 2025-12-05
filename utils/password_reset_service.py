import logging
import time
from datetime import datetime, timedelta
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.cache import cache
from django.conf import settings
from django.contrib.auth import get_user_model
from typing import Tuple, Optional, Dict, Any
User = get_user_model()
logger = logging.getLogger('email_service')
class PasswordResetService:
    RATE_LIMIT_ATTEMPTS = 5
    RATE_LIMIT_WINDOW = 3600
    TOKEN_VALIDITY_HOURS = 1
    MAX_DAILY_RESETS = 3
    def __init__(self):
        self.frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
    def _get_rate_limit_key(self, ip_address: str, email: str) -> str:
        return f"password_reset_rate_limit:{ip_address}:{email}"
    def _get_daily_reset_key(self, user_id: int) -> str:
        today = datetime.now().strftime('%Y-%m-%d')
        return f"password_reset_daily:{user_id}:{today}"
    def _check_rate_limit(self, ip_address: str, email: str) -> Tuple[bool, Optional[str]]:
        rate_key = self._get_rate_limit_key(ip_address, email)
        attempts = cache.get(rate_key, 0)
        if attempts >= self.RATE_LIMIT_ATTEMPTS:
            remaining_time = cache.ttl(rate_key)
            if remaining_time > 0:
                minutes = remaining_time // 60
                return False, f"Trop de tentatives. Réessayez dans {minutes} minutes."
        cache.set(rate_key, attempts + 1, self.RATE_LIMIT_WINDOW)
        return True, None
    def _check_daily_limit(self, user: User) -> Tuple[bool, Optional[str]]:
        daily_key = self._get_daily_reset_key(user.id)
        daily_resets = cache.get(daily_key, 0)
        if daily_resets >= self.MAX_DAILY_RESETS:
            return False, "Limite de réinitialisations quotidiennes atteinte. Contactez le support."
        cache.set(daily_key, daily_resets + 1, 86400)
        return True, None
    def _generate_secure_token(self, user: User) -> str:
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        timestamp = str(int(time.time()))
        return f"{uid}-{token}-{timestamp}"
    def _validate_token(self, reset_token: str) -> Tuple[bool, Optional[User], Optional[str]]:
        try:
            parts = reset_token.split('-')
            if len(parts) < 3:
                return False, None, "Format de token invalide"
            uid = parts[0]
            timestamp = parts[-1]
            token = '-'.join(parts[1:-1])
            token_time = int(timestamp)
            current_time = int(time.time())
            age_hours = (current_time - token_time) / 3600
            if age_hours > self.TOKEN_VALIDITY_HOURS:
                return False, None, f"Le token a expiré. Validité : {self.TOKEN_VALIDITY_HOURS}h"
            try:
                user_id = force_str(urlsafe_base64_decode(uid))
                user = User.objects.get(pk=user_id)
            except (ValueError, User.DoesNotExist):
                return False, None, "Token invalide ou utilisateur introuvable"
            if not default_token_generator.check_token(user, token):
                return False, None, "Token de réinitialisation invalide"
            if not user.is_active:
                return False, None, "Compte utilisateur désactivé"
            return True, user, None
        except Exception as e:
            logger.error(f"Token validation error: {str(e)}")
            return False, None, "Erreur lors de la validation du token"
    def request_password_reset(self,
                             email: str,
                             ip_address: str,
                             user_agent: str = None) -> Tuple[bool, str, Dict[str, Any]]:
        start_time = datetime.now()
        metadata = {
            'email': email,
            'ip_address': ip_address,
            'timestamp': start_time.isoformat(),
            'user_agent': user_agent
        }
        try:
            email = email.lower().strip()
            rate_allowed, rate_error = self._check_rate_limit(ip_address, email)
            if not rate_allowed:
                logger.warning(f"Rate limit exceeded for password reset: {email} from {ip_address}")
                metadata['reason'] = 'rate_limit_exceeded'
                return False, rate_error, metadata
            try:
                user = User.objects.get(email=email, is_active=True)
                user_exists = True
            except User.DoesNotExist:
                user = None
                user_exists = False
            success_message = "Si cette adresse existe dans notre système, un email de réinitialisation a été envoyé."
            if user_exists and user:
                daily_allowed, daily_error = self._check_daily_limit(user)
                if not daily_allowed:
                    logger.warning(f"Daily reset limit exceeded for user: {user.id}")
                    metadata['reason'] = 'daily_limit_exceeded'
                    return True, success_message, metadata
                reset_token = self._generate_secure_token(user)
                from utils.email_service import email_service
                email_success, email_message = email_service.send_password_reset_email(user, reset_token)
                if email_success:
                    logger.info(f"Password reset email sent successfully to {email}")
                    metadata.update({
                        'user_id': user.id,
                        'email_sent': True,
                        'token_generated': True
                    })
                else:
                    logger.error(f"Failed to send password reset email to {email}: {email_message}")
                    metadata.update({
                        'user_id': user.id,
                        'email_sent': False,
                        'email_error': email_message
                    })
            else:
                logger.info(f"Password reset requested for non-existent email: {email}")
                metadata.update({
                    'user_exists': False,
                    'security_event': True
                })
            duration = (datetime.now() - start_time).total_seconds()
            metadata['duration_seconds'] = duration
            return True, success_message, metadata
        except Exception as e:
            logger.error(f"Unexpected error in password reset request for {email}: {str(e)}")
            metadata.update({
                'error': str(e),
                'duration_seconds': (datetime.now() - start_time).total_seconds()
            })
            return False, "Erreur interne. Veuillez réessayer plus tard.", metadata
    def reset_password(self,
                      reset_token: str,
                      new_password: str,
                      ip_address: str,
                      user_agent: str = None) -> Tuple[bool, str, Dict[str, Any]]:
        start_time = datetime.now()
        metadata = {
            'ip_address': ip_address,
            'timestamp': start_time.isoformat(),
            'user_agent': user_agent
        }
        try:
            token_valid, user, token_error = self._validate_token(reset_token)
            if not token_valid:
                logger.warning(f"Invalid password reset token used from {ip_address}")
                metadata.update({
                    'token_valid': False,
                    'error': token_error
                })
                return False, token_error, metadata
            from django.contrib.auth.password_validation import validate_password
            from django.core.exceptions import ValidationError
            try:
                validate_password(new_password, user)
            except ValidationError as e:
                metadata.update({
                    'user_id': user.id,
                    'password_validation_failed': True,
                    'validation_errors': list(e.messages)
                })
                return False, "Le mot de passe ne respecte pas les critères de sécurité.", metadata
            if user.check_password(new_password):
                metadata.update({
                    'user_id': user.id,
                    'same_password_attempted': True
                })
                return False, "Le nouveau mot de passe doit être différent de l'actuel.", metadata
            user.set_password(new_password)
            user.save(update_fields=['password'])
            logger.info(f"Password successfully reset for user {user.id} ({user.email})")
            try:
                from utils.email_service import email_service
                pass
            except Exception as email_error:
                logger.warning(f"Failed to send password reset confirmation email: {email_error}")
            duration = (datetime.now() - start_time).total_seconds()
            metadata.update({
                'user_id': user.id,
                'password_reset_successful': True,
                'duration_seconds': duration
            })
            return True, "Mot de passe réinitialisé avec succès. Vous pouvez maintenant vous connecter.", metadata
        except Exception as e:
            logger.error(f"Unexpected error in password reset: {str(e)}")
            metadata.update({
                'error': str(e),
                'duration_seconds': (datetime.now() - start_time).total_seconds()
            })
            return False, "Erreur interne lors de la réinitialisation. Veuillez réessayer.", metadata
    def get_reset_statistics(self, days: int = 7) -> Dict[str, Any]:
        return {
            'feature': 'password_reset_statistics',
            'note': 'Statistics implementation depends on your analytics requirements'
        }
password_reset_service = PasswordResetService()