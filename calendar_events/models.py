from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from projects.models import Project
from tasks.models import Task
User = get_user_model()
class CalendarEvent(models.Model):
    EVENT_TYPES = [
        ('project_deadline', 'موعد تسليم المشروع'),
        ('task_deadline', 'موعد تسليم المهمة'),
        ('meeting', 'اجتماع فريق'),
        ('milestone', 'معلم مهم'),
        ('reminder', 'تذكير'),
        ('presentation', 'عرض تقديمي'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'منخفضة'),
        ('medium', 'متوسطة'),
        ('high', 'عالية'),
        ('urgent', 'عاجلة'),
    ]
    title = models.CharField(max_length=200, verbose_name='عنوان الحدث')
    description = models.TextField(blank=True, verbose_name='وصف الحدث')
    event_type = models.CharField(
        max_length=20,
        choices=EVENT_TYPES,
        default='reminder',
        verbose_name='نوع الحدث'
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='calendar_events',
        verbose_name='المشروع'
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='calendar_events',
        verbose_name='المهمة المرتبطة'
    )
    start_datetime = models.DateTimeField(verbose_name='تاريخ ووقت البداية')
    end_datetime = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ ووقت النهاية')
    all_day = models.BooleanField(default=False, verbose_name='طوال اليوم')
    location = models.CharField(max_length=200, blank=True, verbose_name='المكان')
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='medium',
        verbose_name='الأولوية'
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_events',
        verbose_name='منشئ الحدث'
    )
    attendees = models.ManyToManyField(
        User,
        through='EventAttendee',
        related_name='calendar_events',
        verbose_name='الحضور'
    )
    is_completed = models.BooleanField(default=False, verbose_name='مكتمل')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'حدث تقويم'
        verbose_name_plural = 'أحداث التقويم'
        ordering = ['start_datetime']
    def __str__(self):
        return self.title
    @property
    def is_overdue(self):
        return timezone.now() > self.start_datetime and not self.is_completed
    @property
    def days_until(self):
        diff = self.start_datetime.date() - timezone.now().date()
        return diff.days
    @property
    def duration_hours(self):
        if self.end_datetime:
            return (self.end_datetime - self.start_datetime).total_seconds() / 3600
        return None
class EventAttendee(models.Model):
    STATUS_CHOICES = [
        ('invited', 'مدعو'),
        ('accepted', 'قبل'),
        ('declined', 'رفض'),
        ('tentative', 'ربما'),
    ]
    event = models.ForeignKey(
        CalendarEvent,
        on_delete=models.CASCADE,
        verbose_name='الحدث'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name='المستخدم'
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='invited',
        verbose_name='الحالة'
    )
    response_datetime = models.DateTimeField(null=True, blank=True, verbose_name='وقت الرد')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    class Meta:
        unique_together = ('event', 'user')
        verbose_name = 'حضور الحدث'
        verbose_name_plural = 'حضور الأحداث'
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.event.title}"
class EventReminder(models.Model):
    REMINDER_TYPES = [
        ('email', 'بريد إلكتروني'),
        ('notification', 'إشعار'),
        ('both', 'كلاهما'),
    ]
    event = models.ForeignKey(
        CalendarEvent,
        on_delete=models.CASCADE,
        related_name='reminders',
        verbose_name='الحدث'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name='المستخدم'
    )
    reminder_type = models.CharField(
        max_length=12,
        choices=REMINDER_TYPES,
        default='notification',
        verbose_name='نوع التذكير'
    )
    minutes_before = models.PositiveIntegerField(
        default=60,
        verbose_name='دقائق قبل الحدث'
    )
    is_sent = models.BooleanField(default=False, verbose_name='تم الإرسال')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='وقت الإرسال')
    class Meta:
        unique_together = ('event', 'user', 'minutes_before')
        verbose_name = 'تذكير الحدث'
        verbose_name_plural = 'تذكيرات الأحداث'
    def __str__(self):
        return f"تذكير {self.event.title} - {self.user.get_full_name()}"
    @property
    def reminder_datetime(self):
        from datetime import timedelta
        return self.event.start_datetime - timedelta(minutes=self.minutes_before)