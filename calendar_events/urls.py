from django.urls import path
from . import views
app_name = 'calendar_events'
urlpatterns = [
    path('projects/<int:project_id>/events/',
         views.ProjectCalendarEventListCreateView.as_view(),
         name='project-events'),
    path('events/<int:pk>/',
         views.CalendarEventDetailView.as_view(),
         name='event-detail'),
    path('events/<int:event_id>/respond/',
         views.respond_to_event,
         name='event-respond'),
    path('deadlines/',
         views.upcoming_deadlines,
         name='upcoming-deadlines'),
    path('calendar/month/',
         views.calendar_month_view,
         name='calendar-month'),
]