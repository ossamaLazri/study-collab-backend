from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from utils.email_service import email_service
User = get_user_model()
class Command(BaseCommand):
    help = 'Test StudyCollab email system functionality'
    def add_arguments(self, parser):
        parser.add_argument(
            '--email',
            type=str,
            help='Email address to send test emails to (default: test@studycollab.com)',
            default='test@studycollab.com'
        )
        parser.add_argument(
            '--skip-real-send',
            action='store_true',
            help='Skip actual email sending, just test validation and templates'
        )
    def handle(self, *args, **options):
        test_email = options['email']
        skip_send = options['skip_real_send']
        self.stdout.write(
            self.style.SUCCESS('🧪 Testing StudyCollab Email System')
        )
        self.stdout.write('=' * 50)
        self.stdout.write('\n1. Testing email configuration...')
        if not skip_send:
            success, message = email_service.test_email_configuration()
            if success:
                self.stdout.write(self.style.SUCCESS(f'   ✅ PASS - {message}'))
            else:
                self.stdout.write(self.style.ERROR(f'   ❌ FAIL - {message}'))
        else:
            self.stdout.write(self.style.WARNING('   ⏭️  SKIPPED'))
        self.stdout.write('\n2. Testing email validation...')
        test_cases = [
            ('user@example.com', True),
            ('test.email+tag@domain.co.uk', True),
            ('invalid-email', False),
            ('user@', False),
            ('@domain.com', False),
            ('', False)
        ]
        for email, should_be_valid in test_cases:
            is_valid = email_service._validate_email_address(email)
            if is_valid == should_be_valid:
                status = '✅ PASS'
                style = self.style.SUCCESS
            else:
                status = '❌ FAIL'
                style = self.style.ERROR
            self.stdout.write(f'   {email}: {style(status)}')
        self.stdout.write('\n3. Testing welcome email...')
        try:
            test_user, created = User.objects.get_or_create(
                email=test_email,
                defaults={
                    'username': f'testuser_{test_email.split("@")[0]}',
                    'first_name': 'Test',
                    'last_name': 'User'
                }
            )
            if not skip_send:
                success, message = email_service.send_welcome_email(test_user)
                if success:
                    self.stdout.write(self.style.SUCCESS(f'   ✅ PASS - {message}'))
                else:
                    self.stdout.write(self.style.ERROR(f'   ❌ FAIL - {message}'))
            else:
                self.stdout.write(self.style.WARNING('   ⏭️  SKIPPED'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ❌ FAIL - {str(e)}'))
        self.stdout.write('\n4. Testing password reset email...')
        try:
            if not skip_send:
                success, message = email_service.send_password_reset_email(test_user, 'test-token-123')
                if success:
                    self.stdout.write(self.style.SUCCESS(f'   ✅ PASS - {message}'))
                else:
                    self.stdout.write(self.style.ERROR(f'   ❌ FAIL - {message}'))
            else:
                self.stdout.write(self.style.WARNING('   ⏭️  SKIPPED'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ❌ FAIL - {str(e)}'))
        self.stdout.write('\n' + '=' * 50)
        self.stdout.write(
            self.style.SUCCESS('🎉 Email system test completed!')
        )
        if not skip_send:
            self.stdout.write('📧 Check your email inbox for test messages.')
            self.stdout.write('📝 Check logs/email.log for detailed logs.')
        if 'test_user' in locals() and created and test_email == 'test@studycollab.com':
            test_user.delete()
            self.stdout.write('🗑️  Test user cleaned up.')