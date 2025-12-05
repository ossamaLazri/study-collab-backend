from rest_framework import serializers
from django.contrib.auth import get_user_model
from accounts.serializers import UserListSerializer
from .models import Task, TaskComment
User = get_user_model()
class TaskCommentSerializer(serializers.ModelSerializer):
    author = UserListSerializer(read_only=True)
    class Meta:
        model = TaskComment
        fields = ['id', 'content', 'author', 'created_at']
        read_only_fields = ['id', 'author', 'created_at']
class TaskSerializer(serializers.ModelSerializer):
    assigned_to = UserListSerializer(read_only=True)
    created_by = UserListSerializer(read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    is_overdue = serializers.ReadOnlyField()
    days_remaining = serializers.ReadOnlyField()
    comments = TaskCommentSerializer(many=True, read_only=True)
    comments_count = serializers.SerializerMethodField()
    class Meta:
        model = Task
        fields = [
            'id', 'title', 'description', 'project', 'assigned_to', 'created_by',
            'status', 'status_display', 'priority', 'priority_display',
            'due_date', 'order', 'created_at', 'updated_at', 'completed_at',
            'is_overdue', 'days_remaining', 'comments', 'comments_count'
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at', 'completed_at']
    def get_comments_count(self, obj):
        return obj.comments.count()
class TaskCreateSerializer(serializers.ModelSerializer):
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    class Meta:
        model = Task
        fields = [
            'title', 'description', 'assigned_to_id', 'priority', 'due_date'
        ]
    def validate_assigned_to_id(self, value):
        if value:
            try:
                user = User.objects.get(id=value)
                project = self.context['project']
                if not project.members.filter(id=value).exists():
                    raise serializers.ValidationError("المستخدم ليس عضواً في المشروع")
                return user
            except User.DoesNotExist:
                raise serializers.ValidationError("المستخدم غير موجود")
        return None
    def create(self, validated_data):
        assigned_to = validated_data.pop('assigned_to_id', None)
        project = self.context.get('project')
        user = self.context.get('request').user
        if not project:
            raise serializers.ValidationError("Le contexte du projet est requis")
        if not user:
            raise serializers.ValidationError("L'utilisateur authentifié est requis")
        task = Task.objects.create(
            title=validated_data['title'],
            description=validated_data.get('description', ''),
            priority=validated_data.get('priority', 'medium'),
            due_date=validated_data.get('due_date'),
            assigned_to=assigned_to,
            created_by=user,
            project=project
        )
        return task
class TaskUpdateSerializer(serializers.ModelSerializer):
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    class Meta:
        model = Task
        fields = [
            'title', 'description', 'assigned_to_id', 'status',
            'priority', 'due_date', 'order'
        ]
    def validate_assigned_to_id(self, value):
        if value:
            try:
                user = User.objects.get(id=value)
                if hasattr(self.instance, 'project'):
                    project = self.instance.project
                    if not project.members.filter(id=value).exists():
                        raise serializers.ValidationError("المستخدم ليس عضواً في المشروع")
                return user
            except User.DoesNotExist:
                raise serializers.ValidationError("المستخدم غير موجود")
        return None
    def update(self, instance, validated_data):
        assigned_to = validated_data.pop('assigned_to_id', None)
        if 'assigned_to_id' in self.initial_data:
            instance.assigned_to = assigned_to
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance
class TaskListSerializer(serializers.ModelSerializer):
    assigned_to = UserListSerializer(read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    is_overdue = serializers.ReadOnlyField()
    days_remaining = serializers.ReadOnlyField()
    class Meta:
        model = Task
        fields = [
            'id', 'title', 'assigned_to', 'status', 'status_display',
            'priority', 'priority_display', 'due_date', 'order',
            'is_overdue', 'days_remaining', 'created_at'
        ]
class BulkTaskUpdateSerializer(serializers.Serializer):
    tasks = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField()
        )
    )
    def validate_tasks(self, value):
        project = self.context.get('project')
        if not project:
            raise serializers.ValidationError("Project context is required")
        task_ids = [task.get('id') for task in value if task.get('id')]
        existing_tasks = Task.objects.filter(id__in=task_ids, project=project)
        if existing_tasks.count() != len(task_ids):
            raise serializers.ValidationError("Some tasks don't belong to this project")
        return value