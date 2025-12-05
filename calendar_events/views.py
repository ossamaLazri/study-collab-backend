from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from datetime import datetime, timedelta
from projects.models import Project, ProjectMember
from tasks.models import Task
from .models import CalendarEvent, EventAttendee, EventReminder
from .serializers import (
    CalendarEventSerializer, CalendarEventCreateSerializer,
    CalendarEventListSerializer, EventAttendeeSerializer
)
class ProjectCalendarEventListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا المشروع")
        queryset = CalendarEvent.objects.filter(project=project)
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date:
            try:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                queryset = queryset.filter(start_datetime__date__gte=start_date)
            except ValueError:
                pass
        if end_date:
            try:
                end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
                queryset = queryset.filter(start_datetime__date__lte=end_date)
            except ValueError:
                pass
        event_type = self.request.query_params.get('type')
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        completed = self.request.query_params.get('completed')
        if completed is not None:
            queryset = queryset.filter(is_completed=completed.lower() == 'true')
        return queryset.order_by('start_datetime')
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CalendarEventCreateSerializer
        return CalendarEventListSerializer
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية لإنشاء أحداث في هذا المشروع")
        serializer.save(project=project)
class CalendarEventDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CalendarEventSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CalendarEvent.objects.all()
    def get_object(self):
        event = super().get_object()
        if not ProjectMember.objects.filter(project=event.project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا الحدث")
        return event
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def respond_to_event(request, event_id):
    try:
        event = CalendarEvent.objects.get(id=event_id)
    except CalendarEvent.DoesNotExist:
        return Response({'error': 'الحدث غير موجود'}, status=status.HTTP_404_NOT_FOUND)
    if not ProjectMember.objects.filter(project=event.project, user=request.user).exists():
        raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا الحدث")
    try:
        attendee = EventAttendee.objects.get(event=event, user=request.user)
    except EventAttendee.DoesNotExist:
        return Response({'error': 'أنت لست مدعو إلى هذا الحدث'}, status=status.HTTP_400_BAD_REQUEST)
    response_status = request.data.get('status')
    notes = request.data.get('notes', '')
    if response_status not in ['accepted', 'declined', 'tentative']:
        return Response({'error': 'حالة الرد غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
    attendee.status = response_status
    attendee.notes = notes
    attendee.response_datetime = timezone.now()
    attendee.save()
    serializer = EventAttendeeSerializer(attendee)
    return Response(serializer.data)
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def upcoming_deadlines(request):
    user_projects = Project.objects.filter(
        projectmember__user=request.user
    )
    start_date = timezone.now()
    end_date = start_date + timedelta(days=30)
    events = CalendarEvent.objects.filter(
        project__in=user_projects,
        start_datetime__range=[start_date, end_date],
        is_completed=False
    ).order_by('start_datetime')
    overdue_tasks = Task.objects.filter(
        project__in=user_projects,
        due_date__lt=timezone.now().date(),
        status__in=['todo', 'in_progress']
    ).order_by('due_date')
    serializer = CalendarEventListSerializer(events, many=True, context={'request': request})
    return Response({
        'upcoming_events': serializer.data,
        'overdue_tasks': [
            {
                'id': task.id,
                'title': task.title,
                'project_title': task.project.title,
                'due_date': task.due_date,
                'days_overdue': (timezone.now().date() - task.due_date).days
            }
            for task in overdue_tasks[:10]
        ]
    })
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def calendar_month_view(request):
    try:
        year = int(request.query_params.get('year', timezone.now().year))
        month = int(request.query_params.get('month', timezone.now().month))
    except (ValueError, TypeError):
        return Response({'error': 'معاملات التاريخ غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
    user_projects = Project.objects.filter(
        projectmember__user=request.user
    )
    from calendar import monthrange
    _, last_day = monthrange(year, month)
    start_date = datetime(year, month, 1)
    end_date = datetime(year, month, last_day, 23, 59, 59)
    events = CalendarEvent.objects.filter(
        project__in=user_projects,
        start_datetime__range=[start_date, end_date]
    ).order_by('start_datetime')
    events_by_day = {}
    for event in events:
        day = event.start_datetime.day
        if day not in events_by_day:
            events_by_day[day] = []
        events_by_day[day].append({
            'id': event.id,
            'title': event.title,
            'start_time': event.start_datetime.strftime('%H:%M') if not event.all_day else None,
            'end_time': event.end_datetime.strftime('%H:%M') if event.end_datetime and not event.all_day else None,
            'all_day': event.all_day,
            'event_type': event.event_type,
            'priority': event.priority,
            'is_completed': event.is_completed,
            'project_title': event.project.title
        })
    return Response({
        'year': year,
        'month': month,
        'events_by_day': events_by_day
    })