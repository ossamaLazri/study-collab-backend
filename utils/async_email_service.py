import threading
import time
import logging
from queue import Queue, Empty
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor
import json
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from django.utils.html import strip_tags
from django.core.cache import cache
logger = logging.getLogger(__name__)
class AsyncEmailQueue:
    def __init__(self, max_workers=3, retry_attempts=3):
        self.queue = Queue()
        self.max_workers = max_workers
        self.retry_attempts = retry_attempts
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.stats = {
            'emails_queued': 0,
            'emails_sent': 0,
            'emails_failed': 0,
            'queue_size': 0,
            'last_error': None
        }
        self._start_workers()
        logger.info(f"🚀 AsyncEmailQueue initialized with {max_workers} workers")
    def _start_workers(self):
        for i in range(self.max_workers):
            self.executor.submit(self._email_worker, f"worker-{i}")
    def _email_worker(self, worker_name):
        logger.info(f"📧 Email worker {worker_name} started")
        while True:
            try:
                email_task = self.queue.get(timeout=30)
                if email_task is None:
                    break
                self._process_email(email_task, worker_name)
                self.queue.task_done()
            except Empty:
                continue
            except Exception as e:
                logger.error(f"❌ Email worker {worker_name} error: {e}")
                continue
    def _process_email(self, email_task: Dict[str, Any], worker_name: str):
        email_id = email_task.get('id', 'unknown')
        attempt = email_task.get('attempt', 1)
        try:
            start_time = time.time()
            subject = email_task['subject']
            message = email_task['message']
            html_message = email_task.get('html_message')
            recipient_list = email_task['recipient_list']
            from_email = email_task.get('from_email', settings.DEFAULT_FROM_EMAIL)
            result = send_mail(
                subject=subject,
                message=message,
                from_email=from_email,
                recipient_list=recipient_list,
                html_message=html_message,
                fail_silently=False
            )
            duration = time.time() - start_time
            if result:
                self.stats['emails_sent'] += 1
                logger.info(
                    f"✅ Email sent successfully to {recipient_list[0]} | "
                    f"Subject: {subject} | Duration: {duration:.2f}s | "
                    f"Attempt: {attempt} | Worker: {worker_name}"
                )
                cache_key = f"email_sent:{email_id}"
                cache.set(cache_key, True, 3600)
            else:
                raise Exception("Email sending returned False")
        except Exception as e:
            self.stats['emails_failed'] += 1
            self.stats['last_error'] = str(e)
            logger.error(
                f"❌ Email failed to {recipient_list[0] if recipient_list else 'unknown'} | "
                f"Subject: {subject} | Attempt: {attempt}/{self.retry_attempts} | "
                f"Error: {e} | Worker: {worker_name}"
            )
            if attempt < self.retry_attempts:
                email_task['attempt'] = attempt + 1
                delay = min(60, 2 ** attempt)
                def retry_email():
                    time.sleep(delay)
                    self.queue.put(email_task)
                threading.Thread(target=retry_email, daemon=True).start()
                logger.info(f"🔄 Email retry scheduled in {delay}s for {recipient_list[0] if recipient_list else 'unknown'}")
    def queue_email(self,
                   subject: str,
                   message: str,
                   recipient_list: list,
                   html_message: Optional[str] = None,
                   from_email: Optional[str] = None,
                   email_id: Optional[str] = None) -> str:
        if not email_id:
            email_id = f"email_{int(time.time() * 1000)}_{hash(recipient_list[0] if recipient_list else 'unknown')}"
        cache_key = f"email_sent:{email_id}"
        if cache.get(cache_key):
            logger.info(f"📧 Email already sent recently: {email_id}")
            return email_id
        email_task = {
            'id': email_id,
            'subject': subject,
            'message': message,
            'html_message': html_message,
            'recipient_list': recipient_list,
            'from_email': from_email or settings.DEFAULT_FROM_EMAIL,
            'queued_at': datetime.now().isoformat(),
            'attempt': 1
        }
        self.queue.put(email_task)
        self.stats['emails_queued'] += 1
        self.stats['queue_size'] = self.queue.qsize()
        logger.info(f"📨 Email queued for {recipient_list[0] if recipient_list else 'unknown'} | Subject: {subject} | ID: {email_id}")
        return email_id
    def get_stats(self) -> Dict[str, Any]:
        return {
            **self.stats,
            'queue_size': self.queue.qsize(),
            'workers': self.max_workers,
            'timestamp': datetime.now().isoformat()
        }
    def shutdown(self):
        logger.info("📧 Shutting down email queue...")
        for _ in range(self.max_workers):
            self.queue.put(None)
        self.queue.join()
        self.executor.shutdown(wait=True)
        logger.info("✅ Email queue shutdown complete")
class AsyncEmailService:
    def __init__(self):
        self.queue = AsyncEmailQueue(max_workers=3)
        self.from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@studycollab.com')
        logger.info("🚀 AsyncEmailService initialized")
    def _render_email_template(self, template_name: str, context: Dict[str, Any]) -> Tuple[str, str]:
        try:
            html_message = render_to_string(f'emails/{template_name}.html', context)
            text_message = strip_tags(html_message)
            return html_message, text_message
        except Exception as e:
            logger.error(f"❌ Template rendering error for {template_name}: {e}")
            return None, f"Message from StudyCollab"
    def send_welcome_email(self, user) -> Tuple[bool, str]:
        try:
            context = {
                'user': user,
                'site_url': getattr(settings, 'SITE_URL', 'http://localhost:3000'),
                'support_email': getattr(settings, 'SUPPORT_EMAIL', 'support@studycollab.com')
            }
            html_message, text_message = self._render_email_template('welcome', context)
            subject = f"🎉 Bienvenue sur StudyCollab !"
            recipient_list = [user.email]
            email_id = self.queue.queue_email(
                subject=subject,
                message=text_message,
                recipient_list=recipient_list,
                html_message=html_message,
                email_id=f"welcome_{user.id}_{int(time.time())}"
            )
            return True, f"Email queued successfully: {email_id}"
        except Exception as e:
            logger.error(f"❌ Failed to queue welcome email for {user.email}: {e}")
            return False, str(e)
    def send_project_invitation(self, invitation) -> Tuple[bool, str]:
        try:
            context = {
                'invitation': invitation,
                'project': invitation.project,
                'invited_by': invitation.invited_by,
                'accept_url': f"{getattr(settings, 'SITE_URL', 'http://localhost:3000')}/invitations",
                'site_url': getattr(settings, 'SITE_URL', 'http://localhost:3000')
            }
            html_message, text_message = self._render_email_template('project_invitation', context)
            subject = f"📨 Invitation au projet \"{invitation.project.name}\""
            recipient_list = [invitation.email]
            email_id = self.queue.queue_email(
                subject=subject,
                message=text_message,
                recipient_list=recipient_list,
                html_message=html_message,
                email_id=f"invite_{invitation.id}_{int(time.time())}"
            )
            return True, f"Invitation email queued: {email_id}"
        except Exception as e:
            logger.error(f"❌ Failed to queue invitation email for {invitation.email}: {e}")
            return False, str(e)
    def send_invitation_response(self, invitation, accepted: bool = True) -> Tuple[bool, str]:
        try:
            context = {
                'invitation': invitation,
                'project': invitation.project,
                'accepted': accepted,
                'user': invitation.invited_user,
                'site_url': getattr(settings, 'SITE_URL', 'http://localhost:3000')
            }
            html_message, text_message = self._render_email_template('invitation_response', context)
            action = "acceptée" if accepted else "refusée"
            subject = f"🎉 Invitation {action} - {invitation.project.name}"
            recipient_list = [invitation.invited_by.email]
            email_id = self.queue.queue_email(
                subject=subject,
                message=text_message,
                recipient_list=recipient_list,
                html_message=html_message,
                email_id=f"response_{invitation.id}_{accepted}_{int(time.time())}"
            )
            return True, f"Response notification queued: {email_id}"
        except Exception as e:
            logger.error(f"❌ Failed to queue response notification: {e}")
            return False, str(e)
    def send_password_reset_email(self, user, reset_token: str, reset_url: str) -> Tuple[bool, str]:
        try:
            context = {
                'user': user,
                'reset_url': reset_url,
                'reset_token': reset_token,
                'site_url': getattr(settings, 'SITE_URL', 'http://localhost:3000'),
                'support_email': getattr(settings, 'SUPPORT_EMAIL', 'support@studycollab.com')
            }
            html_message, text_message = self._render_email_template('password_reset', context)
            subject = f"🔐 Réinitialisation de votre mot de passe StudyCollab"
            recipient_list = [user.email]
            email_id = self.queue.queue_email(
                subject=subject,
                message=text_message,
                recipient_list=recipient_list,
                html_message=html_message,
                email_id=f"reset_{user.id}_{int(time.time())}"
            )
            return True, f"Password reset email queued: {email_id}"
        except Exception as e:
            logger.error(f"❌ Failed to queue password reset email for {user.email}: {e}")
            return False, str(e)
    def send_task_notification(self, task, user, notification_type: str) -> Tuple[bool, str]:
        try:
            context = {
                'task': task,
                'user': user,
                'notification_type': notification_type,
                'project': task.project,
                'site_url': getattr(settings, 'SITE_URL', 'http://localhost:3000')
            }
            template_map = {
                'assigned': 'task_assigned',
                'created': 'task_created',
                'updated': 'task_updated'
            }
            template_name = template_map.get(notification_type, 'task_assigned')
            html_message, text_message = self._render_email_template(template_name, context)
            subject = f"📋 Nouvelle tâche assignée: {task.title}"
            recipient_list = [user.email]
            email_id = self.queue.queue_email(
                subject=subject,
                message=text_message,
                recipient_list=recipient_list,
                html_message=html_message,
                email_id=f"task_{task.id}_{user.id}_{notification_type}_{int(time.time())}"
            )
            return True, f"Task notification queued: {email_id}"
        except Exception as e:
            logger.error(f"❌ Failed to queue task notification for {user.email}: {e}")
            return False, str(e)
    def send_custom_email(self,
                         subject: str,
                         message: str,
                         recipient_list: list,
                         html_message: Optional[str] = None) -> Tuple[bool, str]:
        try:
            email_id = self.queue.queue_email(
                subject=subject,
                message=message,
                recipient_list=recipient_list,
                html_message=html_message
            )
            return True, f"Custom email queued: {email_id}"
        except Exception as e:
            logger.error(f"❌ Failed to queue custom email: {e}")
            return False, str(e)
    def get_queue_stats(self) -> Dict[str, Any]:
        return self.queue.get_stats()
    def shutdown(self):
        self.queue.shutdown()
async_email_service = AsyncEmailService()
def send_email_async(*args, **kwargs):
    return async_email_service.send_custom_email(*args, **kwargs)