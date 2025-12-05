from django.urls import path
from .views import (
    ProjectTaskListCreateView,
    TaskDetailView,
    bulk_update_tasks,
    TaskCommentListCreateView,
)
urlpatterns = [
    path('projects/<int:project_id>/tasks/', ProjectTaskListCreateView.as_view(), name='project_tasks'),
    path('tasks/<int:pk>/', TaskDetailView.as_view(), name='task_detail'),
    path('projects/<int:project_id>/tasks/bulk-update/', bulk_update_tasks, name='bulk_update_tasks'),
    path('tasks/<int:task_id>/comments/', TaskCommentListCreateView.as_view(), name='task_comments'),
]