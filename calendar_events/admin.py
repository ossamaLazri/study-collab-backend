from django.contrib import admin
from .models import CalendarEvent, EventAttendee, EventReminder
class EventAttendeeInline(admin.TabularInline):
    model = EventAttendee
    extra = 0
    raw_id_fields = ['user']
class EventReminderInline(admin.TabularInline):
    model = EventReminder
    extra = 0
    raw_id_fields = ['user']
@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    list_display = ['title', 'event_type', 'project', 'start_datetime', 'priority', 'created_by', 'is_completed', 'days_until']
    list_filter = ['event_type', 'priority', 'is_completed', 'project', 'start_datetime']
    search_fields = ['title', 'description', 'project__title', 'created_by__username']
    raw_id_fields = ['project', 'task', 'created_by']
    readonly_fields = ['is_overdue', 'days_until', 'duration_hours', 'created_at', 'updated_at']
    inlines = [EventAttendeeInline, EventReminderInline]
    date_hierarchy = 'start_datetime'
@admin.register(EventAttendee)
class EventAttendeeAdmin(admin.ModelAdmin):
    list_display = ['event', 'user', 'status', 'response_datetime']
    list_filter = ['status', 'response_datetime']
    search_fields = ['event__title', 'user__username']
    raw_id_fields = ['event', 'user']
@admin.register(EventReminder)
class EventReminderAdmin(admin.ModelAdmin):
    list_display = ['event', 'user', 'reminder_type', 'minutes_before', 'reminder_datetime', 'is_sent']
    list_filter = ['reminder_type', 'is_sent', 'sent_at']
    search_fields = ['event__title', 'user__username']
    raw_id_fields = ['event', 'user']
    readonly_fields = ['reminder_datetime']