import logging
from datetime import datetime
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from typing import List, Dict, Any, Optional, Tuple
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
logger = logging.getLogger('email_service')
User = get_user_model()
class EmailDeliveryStatus:
    SUCCESS = 'success'
    FAILED = 'failed'
    INVALID_EMAIL = 'invalid_email'
    SMTP_ERROR = 'smtp_error'
    TEMPLATE_ERROR = 'template_error'
class EmailService:
    def __init__(self):
        self.from_email = settings.DEFAULT_FROM_EMAIL
        self.frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
        self.smtp_config = {
            'host': settings.EMAIL_HOST,
            'port': settings.EMAIL_PORT,
            'user': settings.EMAIL_HOST_USER,
            'password': settings.EMAIL_HOST_PASSWORD,
            'use_tls': settings.EMAIL_USE_TLS,
            'timeout': getattr(settings, 'EMAIL_TIMEOUT', 30)
        }
        self._validate_config()
    def _validate_config(self) -> None:
        required_settings = ['EMAIL_HOST', 'EMAIL_PORT', 'EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD']
        missing_settings = []
        for setting in required_settings:
            if not getattr(settings, setting, None):
                missing_settings.append(setting)
        if missing_settings:
            logger.error(f"Missing email configuration: {', '.join(missing_settings)}")
            raise ValueError(f"Email service not properly configured. Missing: {', '.join(missing_settings)}")
    def _validate_email_address(self, email: str) -> bool:
        try:
            validate_email(email)
            return True
        except ValidationError:
            logger.warning(f"Invalid email address format: {email}")
            return False
    def _send_email(self,
                   template_name: str,
                   subject: str,
                   recipient_email: str,
                   context: Dict[str, Any],
                   recipient_name: str = None,
                   attachments: List[str] = None) -> Tuple[bool, str]:
        start_time = datetime.now()
        try:
            if not self._validate_email_address(recipient_email):
                return False, f"Invalid email address: {recipient_email}"
            context.update({
                'frontend_url': self.frontend_url,
                'current_year': datetime.now().year,
                'site_name': 'StudyCollab',
                'recipient_name': recipient_name or recipient_email.split('@')[0],
                'support_email': 'support@studycollab.com',
                'company_address': 'StudyCollab Team, Education Innovation Hub'
            })
            try:
                html_content = render_to_string(
                    f'emails/{template_name}.html',
                    context
                )
            except Exception as template_error:
                logger.error(f"Template rendering error for {template_name}: {str(template_error)}")
                return False, f"Template error: {str(template_error)}"
            email = EmailMessage(
                subject=f"[StudyCollab] {subject}",
                body=html_content,
                from_email=self.from_email,
                to=[recipient_email],
                headers={
                    'Message-ID': f"<{datetime.now().timestamp()}@studycollab.com>",
                    'X-Mailer': 'StudyCollab Email Service v2.0',
                    'Reply-To': 'noreply@studycollab.com'
                }
            )
            email.content_subtype = 'html'
            if attachments:
                for attachment_path in attachments:
                    try:
                        email.attach_file(attachment_path)
                    except Exception as attach_error:
                        logger.warning(f"Failed to attach file {attachment_path}: {str(attach_error)}")
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    result = email.send()
                    if result:
                        duration = (datetime.now() - start_time).total_seconds()
                        logger.info(f"✅ Email sent successfully to {recipient_email} | Subject: {subject} | Duration: {duration:.2f}s | Attempt: {attempt + 1}")
                        return True, f"Email sent successfully in {duration:.2f}s"
                    else:
                        logger.warning(f"Email send returned 0 for {recipient_email} on attempt {attempt + 1}")
                except smtplib.SMTPException as smtp_error:
                    logger.error(f"SMTP error on attempt {attempt + 1} for {recipient_email}: {str(smtp_error)}")
                    if attempt == max_retries - 1:
                        return False, f"SMTP error after {max_retries} attempts: {str(smtp_error)}"
                except Exception as send_error:
                    logger.error(f"Send error on attempt {attempt + 1} for {recipient_email}: {str(send_error)}")
                    if attempt == max_retries - 1:
                        return False, f"Send error after {max_retries} attempts: {str(send_error)}"
            return False, "Failed to send after multiple attempts"
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"❌ Failed to send email to {recipient_email} after {duration:.2f}s: {str(e)}")
            return False, f"Unexpected error: {str(e)}"
    def send_welcome_email(self, user: User) -> Tuple[bool, str]:
        if not user.email:
            return False, "User has no email address"
        context = {
            'user': user,
            'login_url': f"{self.frontend_url}/login",
            'profile_url': f"{self.frontend_url}/profile"
        }
        success, message = self._send_email(
            template_name='welcome',
            subject='🎉 Bienvenue sur StudyCollab !',
            recipient_email=user.email,
            context=context,
            recipient_name=user.get_full_name()
        )
        if not success:
            logger.error(f"Failed to send welcome email to {user.email}: {message}")
        return success, message
    def send_project_invitation(self,
                              invitation,
                              frontend_invitation_url: str = None) -> Tuple[bool, str]:
        if not invitation.email:
            return False, "Invitation has no email address"
        base_url = frontend_invitation_url or f"{self.frontend_url}/invitations"
        accept_url = f"{base_url}?action=accept&token={invitation.id}"
        decline_url = f"{base_url}?action=decline&token={invitation.id}"
        context = {
            'invitation': invitation,
            'project': invitation.project,
            'invited_by': invitation.invited_by,
            'invited_user': invitation.invited_user,
            'invited_email': invitation.email,
            'role_display': invitation.get_role_display(),
            'invitation_message': invitation.message,
            'accept_url': accept_url,
            'decline_url': decline_url,
            'project_url': f"{self.frontend_url}/projects/{invitation.project.id}",
            'expires_in_days': 7
        }
        recipient_name = (invitation.invited_user.get_full_name()
                         if invitation.invited_user
                         else invitation.email.split('@')[0])
        success, message = self._send_email(
            template_name='project_invitation',
            subject=f'📨 Invitation au projet "{invitation.project.title}"',
            recipient_email=invitation.email,
            context=context,
            recipient_name=recipient_name
        )
        if not success:
            logger.error(f"Failed to send project invitation to {invitation.email}: {message}")
        return success, message
    def send_invitation_response(self,
                               invitation,
                               accepted: bool) -> Tuple[bool, str]:
        if not invitation.project.owner.email:
            return False, "Project owner has no email address"
        project_url = f"{self.frontend_url}/projects/{invitation.project.id}"
        context = {
            'invitation': invitation,
            'project': invitation.project,
            'project_owner': invitation.project.owner,
            'responding_user': invitation.invited_user,
            'role_display': invitation.get_role_display(),
            'invitation_accepted': accepted,
            'project_url': project_url
        }
        status = "acceptée" if accepted else "déclinée"
        emoji = "🎉" if accepted else "😔"
        success, message = self._send_email(
            template_name='invitation_response',
            subject=f'{emoji} Invitation {status} - {invitation.project.title}',
            recipient_email=invitation.project.owner.email,
            context=context,
            recipient_name=invitation.project.owner.get_full_name()
        )
        if not success:
            logger.error(f"Failed to send invitation response to {invitation.project.owner.email}: {message}")
        return success, message
    def send_task_created_notification(self,
                                     task,
                                     members_to_notify: List[User]) -> Dict[str, Any]:
        task_url = f"{self.frontend_url}/projects/{task.project.id}/tasks/{task.id}"
        project_url = f"{self.frontend_url}/projects/{task.project.id}"
        base_context = {
            'task': task,
            'project': task.project,
            'task_url': task_url,
            'project_url': project_url,
            'task_creator': task.created_by
        }
        results = {
            'total_members': len(members_to_notify),
            'emails_sent': 0,
            'emails_failed': 0,
            'skipped': 0,
            'errors': []
        }
        for member in members_to_notify:
            if member == task.created_by:
                results['skipped'] += 1
                continue
            if not member.email:
                results['skipped'] += 1
                logger.warning(f"Member {member.get_full_name()} has no email address")
                continue
            member_context = base_context.copy()
            member_context['user'] = member
            success, message = self._send_email(
                template_name='task_created',
                subject=f'📋 Nouvelle tâche : {task.title}',
                recipient_email=member.email,
                context=member_context,
                recipient_name=member.get_full_name()
            )
            if success:
                results['emails_sent'] += 1
            else:
                results['emails_failed'] += 1
                results['errors'].append(f"{member.email}: {message}")
        logger.info(f"Task creation notifications: {results['emails_sent']} sent, {results['emails_failed']} failed, {results['skipped']} skipped")
        return results
    def send_task_assigned_notification(self,
                                      task,
                                      assigned_by: User) -> Tuple[bool, str]:
        if not task.assigned_to:
            return False, "Task has no assigned user"
        if not task.assigned_to.email:
            return False, "Assigned user has no email address"
        task_url = f"{self.frontend_url}/projects/{task.project.id}/tasks/{task.id}"
        project_url = f"{self.frontend_url}/projects/{task.project.id}"
        context = {
            'task': task,
            'assigned_user': task.assigned_to,
            'assigned_by': assigned_by,
            'task_url': task_url,
            'project_url': project_url,
            'project': task.project
        }
        success, message = self._send_email(
            template_name='task_assigned',
            subject=f'🎯 Tâche assignée : {task.title}',
            recipient_email=task.assigned_to.email,
            context=context,
            recipient_name=task.assigned_to.get_full_name()
        )
        if not success:
            logger.error(f"Failed to send task assignment notification to {task.assigned_to.email}: {message}")
        return success, message
    def send_password_reset_email(self,
                                user: User,
                                reset_token: str) -> Tuple[bool, str]:
        if not user.email:
            return False, "User has no email address"
        reset_url = f"{self.frontend_url}/reset-password?token={reset_token}"
        context = {
            'user': user,
            'reset_url': reset_url,
            'reset_token': reset_token,
            'valid_hours': 1,
            'login_url': f"{self.frontend_url}/login"
        }
        success, message = self._send_email(
            template_name='password_reset',
            subject='🔐 Réinitialisation de votre mot de passe StudyCollab',
            recipient_email=user.email,
            context=context,
            recipient_name=user.get_full_name()
        )
        if not success:
            logger.error(f"Failed to send password reset email to {user.email}: {message}")
        return success, message
    def send_bulk_project_update(self,
                               project,
                               members: List[User],
                               update_type: str,
                               update_details: Dict[str, Any]) -> Dict[str, Any]:
        project_url = f"{self.frontend_url}/projects/{project.id}"
        update_configs = {
            'status_changed': {
                'subject': f'📊 Mise à jour du projet : {project.title}',
                'emoji': '📊',
                'title': 'Statut du projet mis à jour'
            },
            'deadline_extended': {
                'subject': f'📅 Date limite prolongée : {project.title}',
                'emoji': '📅',
                'title': 'Date limite du projet prolongée'
            },
            'member_added': {
                'subject': f'👥 Nouveau membre : {project.title}',
                'emoji': '👥',
                'title': 'Nouveau membre ajouté au projet'
            }
        }
        config = update_configs.get(update_type, {
            'subject': f'📢 Mise à jour : {project.title}',
            'emoji': '📢',
            'title': 'Mise à jour du projet'
        })
        results = {
            'total_members': len(members),
            'emails_sent': 0,
            'emails_failed': 0,
            'errors': []
        }
        for member in members:
            if not member.email:
                results['emails_failed'] += 1
                results['errors'].append(f"{member.get_full_name()}: No email address")
                continue
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <title>{config['title']}</title>
            </head>
            <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                    <h1 style="margin: 0; font-size: 24px;">{config['emoji']} {config['title']}</h1>
                </div>
                <div style="background: white; padding: 30px; border: 1px solid #e5e7eb; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px; color: #374151;">Bonjour <strong>{member.get_full_name()}</strong>,</p>
                    <p style="font-size: 16px; color: #374151;">Le projet <strong>{project.title}</strong> a été mis à jour.</p>
                    <div style="background: #f9fafb; padding: 20px; border-radius: 8px; margin: 20px 0;">
                        <h3 style="margin: 0 0 10px 0; color: #1f2937;">Détails de la mise à jour :</h3>
                        <p style="margin: 0; color: #4b5563;">{update_details.get('description', 'Vérifiez le projet pour plus de détails.')}</p>
                    </div>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{project_url}" style="background: #3b82f6; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold;">📚 Voir le projet</a>
                    </div>
                    <p style="font-size: 14px; color: #6b7280; text-align: center;">
                        Cordialement,<br>
                        <strong>L'équipe StudyCollab</strong>
                    </p>
                </div>
            </body>
            </html>
        try:
            from django.core.mail import send_mail
            result = send_mail(
                subject='Test Email Configuration',
                message='This is a test email to verify StudyCollab email configuration.',
                from_email=self.from_email,
                recipient_list=['test@example.com'],
                fail_silently=False
            )
            if result:
                logger.info("✅ Email configuration test successful")
                return True, "Email configuration is working properly"
            else:
                logger.warning("⚠️ Email configuration test returned 0")
                return False, "Email send returned 0 - check SMTP settings"
        except Exception as e:
            logger.error(f"❌ Email configuration test failed: {str(e)}")
            return False, f"Email configuration error: {str(e)}"
email_service = EmailService()