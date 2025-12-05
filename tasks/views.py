from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db import transaction
from utils.email_service import email_service
from projects.models import Project, ProjectMember
from .models import Task, TaskComment
from .serializers import (
    TaskSerializer, TaskCreateSerializer, TaskUpdateSerializer,
    TaskListSerializer, TaskCommentSerializer, BulkTaskUpdateSerializer
)
class TaskPermissionMixin:
    def check_project_membership(self, project, user):
        return ProjectMember.objects.filter(project=project, user=user).exists()
    def check_task_permissions(self, task, user, action='view'):
        project = task.project
        membership = ProjectMember.objects.filter(project=project, user=user).first()
        if not membership:
            if project.owner == user:
                ProjectMember.objects.get_or_create(
                    user=user,
                    project=project,
                    defaults={'role': 'owner'}
                )
                return True
            return False
        if action in ['view', 'comment']:
            return True
        elif action == 'edit':
            if membership.role in ['owner', 'admin', 'member']:
                return True
            return task.assigned_to == user or task.created_by == user
        elif action == 'delete':
            return membership.role == 'owner' or task.created_by == user
        elif action == 'create':
            return membership.role in ['owner', 'admin', 'member']
        return False
class ProjectTaskListCreateView(generics.ListCreateAPIView, TaskPermissionMixin):
    permission_classes = [permissions.IsAuthenticated]
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return TaskCreateSerializer
        return TaskListSerializer
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not self.check_project_membership(project, self.request.user):
            return Task.objects.none()
        return Task.objects.filter(project=project).order_by('status', 'order', '-created_at')
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not self.check_task_permissions(
            type('obj', (), {'project': project, 'created_by': self.request.user})(),
            self.request.user,
            'create'
        ):
            raise permissions.PermissionDenied("Vous n'avez pas la permission de créer des tâches dans ce projet")
        task = serializer.save()
        try:
            from projects.models import ProjectMember
            import logging
            logger = logging.getLogger('email_service')
            project_members = [member.user for member in ProjectMember.objects.filter(project=project).select_related('user')]
            results = email_service.send_task_created_notification(task, project_members)
            logger.info(f"Task creation notifications: {results['emails_sent']} sent, {results['emails_failed']} failed")
            if task.assigned_to and task.assigned_to != self.request.user:
                success, message = email_service.send_task_assigned_notification(task, self.request.user)
                if success:
                    logger.info(f"Task assignment notification sent to {task.assigned_to.email}")
                else:
                    logger.error(f"Failed to send assignment notification: {message}")
        except Exception as e:
            import logging
            logger = logging.getLogger('email_service')
            logger.error(f"Unexpected error sending task notification emails: {e}")
        return task
    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            task = serializer.instance
            response_serializer = TaskSerializer(task, context=self.get_serializer_context())
            headers = self.get_success_headers(response_serializer.data)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except Exception as e:
            import logging
            logger = logging.getLogger('email_service')
            logger.error(f"Task creation error: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la création de la tâche', 'details': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    def get_serializer_context(self):
        context = super().get_serializer_context()
        if 'project_id' in self.kwargs:
            project = get_object_or_404(Project, id=self.kwargs['project_id'])
            context['project'] = project
        return context
class TaskDetailView(generics.RetrieveUpdateDestroyAPIView, TaskPermissionMixin):
    permission_classes = [permissions.IsAuthenticated]
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return TaskUpdateSerializer
        return TaskSerializer
    def get_queryset(self):
        return Task.objects.all()
    def get_object(self):
        task = super().get_object()
        if not self.check_task_permissions(task, self.request.user, 'view'):
            raise permissions.PermissionDenied("Vous n'avez pas la permission de voir cette tâche")
        return task
    def perform_update(self, serializer):
        task = self.get_object()
        old_assigned_to = task.assigned_to
        if not self.check_task_permissions(task, self.request.user, 'edit'):
            raise permissions.PermissionDenied("Vous n'avez pas la permission de modifier cette tâche")
        updated_task = serializer.save()
        try:
            import logging
            logger = logging.getLogger('email_service')
            new_assigned_to = updated_task.assigned_to
            if new_assigned_to and new_assigned_to != old_assigned_to and new_assigned_to != self.request.user:
                success, message = email_service.send_task_assigned_notification(updated_task, self.request.user)
                if success:
                    logger.info(f"Task assignment notification sent to {new_assigned_to.email}")
                else:
                    logger.error(f"Failed to send assignment notification: {message}")
        except Exception as e:
            import logging
            logger = logging.getLogger('email_service')
            logger.error(f"Unexpected error sending task assignment notification: {e}")
        return updated_task
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        if getattr(instance, '_prefetched_objects_cache', None):
            instance._prefetched_objects_cache = {}
        response_serializer = TaskSerializer(instance, context=self.get_serializer_context())
        return Response(response_serializer.data)
    def perform_destroy(self, instance):
        if not self.check_task_permissions(instance, self.request.user, 'delete'):
            raise permissions.PermissionDenied("Vous n'avez pas la permission de supprimer cette tâche")
        instance.delete()
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def bulk_update_tasks(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    membership = ProjectMember.objects.filter(project=project, user=request.user).first()
    if not membership and project.owner != request.user:
        return Response(
            {'message': 'Vous n\'avez pas la permission de modifier les tâches de ce projet'},
            status=status.HTTP_403_FORBIDDEN
        )
    serializer = BulkTaskUpdateSerializer(
        data=request.data,
        context={'project': project}
    )
    if serializer.is_valid():
        tasks_data = serializer.validated_data['tasks']
        with transaction.atomic():
            for task_data in tasks_data:
                task_id = task_data.get('id')
                new_status = task_data.get('status')
                new_order = task_data.get('order')
                if task_id:
                    try:
                        task = Task.objects.get(id=task_id, project=project)
                        if new_status and new_status in ['todo', 'in_progress', 'done']:
                            task.status = new_status
                        if new_order is not None:
                            task.order = int(new_order)
                        task.save()
                    except (Task.DoesNotExist, ValueError):
                        continue
        updated_tasks = Task.objects.filter(project=project).order_by('status', 'order')
        tasks_serializer = TaskListSerializer(updated_tasks, many=True)
        return Response({
            'message': 'Tâches mises à jour avec succès',
            'tasks': tasks_serializer.data
        })
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
class TaskCommentListCreateView(generics.ListCreateAPIView, TaskPermissionMixin):
    serializer_class = TaskCommentSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        task_id = self.kwargs['task_id']
        task = get_object_or_404(Task, id=task_id)
        if not self.check_task_permissions(task, self.request.user, 'view'):
            return TaskComment.objects.none()
        return task.comments.all()
    def perform_create(self, serializer):
        task_id = self.kwargs['task_id']
        task = get_object_or_404(Task, id=task_id)
        if not self.check_task_permissions(task, self.request.user, 'comment'):
            raise permissions.PermissionDenied("Vous n'avez pas la permission de commenter cette tâche")
        serializer.save(task=task, author=self.request.user)