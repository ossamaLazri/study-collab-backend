from rest_framework import serializers
from django.contrib.auth import get_user_model
from accounts.serializers import UserListSerializer
from projects.serializers import ProjectListSerializer
from .models import CalendarEvent, EventAttendee, EventReminder
User = get_user_model()
class EventAttendeeSerializer(serializers.ModelSerializer):
    user = UserListSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    class Meta:
        model = EventAttendee
        fields = ['id', 'user', 'status', 'status_display', 'response_datetime', 'notes']
class EventReminderSerializer(serializers.ModelSerializer):
    user = UserListSerializer(read_only=True)
    reminder_type_display = serializers.CharField(source='get_reminder_type_display', read_only=True)
    reminder_datetime = serializers.ReadOnlyField()
    class Meta:
        model = EventReminder
        fields = [
            'id', 'user', 'reminder_type', 'reminder_type_display',
            'minutes_before', 'reminder_datetime', 'is_sent', 'sent_at'
        ]
class CalendarEventSerializer(serializers.ModelSerializer):
    created_by = UserListSerializer(read_only=True)
    project_title = serializers.CharField(source='project.title', read_only=True)
    task_title = serializers.CharField(source='task.title', read_only=True)
    event_type_display = serializers.CharField(source='get_event_type_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    attendees_detail = EventAttendeeSerializer(source='eventattendee_set', many=True, read_only=True)
    reminders = EventReminderSerializer(many=True, read_only=True)
    is_overdue = serializers.ReadOnlyField()
    days_until = serializers.ReadOnlyField()
    duration_hours = serializers.ReadOnlyField()
    class Meta:
        model = CalendarEvent
        fields = [
            'id', 'title', 'description', 'event_type', 'event_type_display',
            'project', 'project_title', 'task', 'task_title', 'start_datetime',
            'end_datetime', 'all_day', 'location', 'priority', 'priority_display',
            'created_by', 'attendees_detail', 'reminders', 'is_completed',
            'is_overdue', 'days_until', 'duration_hours', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)
class CalendarEventCreateSerializer(serializers.ModelSerializer):
    attendee_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )
    reminder_minutes = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )
    class Meta:
        model = CalendarEvent
        fields = [
            'title', 'description', 'event_type', 'project', 'task',
            'start_datetime', 'end_datetime', 'all_day', 'location',
            'priority', 'attendee_ids', 'reminder_minutes'
        ]
    def create(self, validated_data):
        attendee_ids = validated_data.pop('attendee_ids', [])
        reminder_minutes = validated_data.pop('reminder_minutes', [60])
        validated_data['created_by'] = self.context['request'].user
        event = super().create(validated_data)
        for user_id in attendee_ids:
            try:
                user = User.objects.get(id=user_id)
                EventAttendee.objects.create(event=event, user=user)
            except User.DoesNotExist:
                continue
        EventAttendee.objects.get_or_create(
            event=event,
            user=event.created_by,
            defaults={'status': 'accepted'}
        )
        attendees = event.attendees.all()
        for minutes in reminder_minutes:
            for attendee in attendees:
                EventReminder.objects.create(
                    event=event,
                    user=attendee,
                    minutes_before=minutes
                )
        return event
class CalendarEventListSerializer(serializers.ModelSerializer):
    created_by = UserListSerializer(read_only=True)
    project_title = serializers.CharField(source='project.title', read_only=True)
    task_title = serializers.CharField(source='task.title', read_only=True)
    event_type_display = serializers.CharField(source='get_event_type_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    days_until = serializers.ReadOnlyField()
    attendee_count = serializers.SerializerMethodField()
    class Meta:
        model = CalendarEvent
        fields = [
            'id', 'title', 'event_type', 'event_type_display', 'project',
            'project_title', 'task_title', 'start_datetime', 'end_datetime',
            'all_day', 'location', 'priority', 'priority_display',
            'created_by', 'attendee_count', 'is_completed', 'days_until'
        ]
    def get_attendee_count(self, obj):
        return obj.attendees.count()