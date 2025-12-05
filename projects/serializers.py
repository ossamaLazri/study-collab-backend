from rest_framework import serializers
from django.contrib.auth import get_user_model
from accounts.serializers import UserListSerializer
from .models import Project, ProjectMember, ProjectInvitation
User = get_user_model()
class ProjectMemberSerializer(serializers.ModelSerializer):
    user = UserListSerializer(read_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    class Meta:
        model = ProjectMember
        fields = ['id', 'user', 'role', 'role_display', 'joined_at']
class ProjectSerializer(serializers.ModelSerializer):
    owner = UserListSerializer(read_only=True)
    members_detail = ProjectMemberSerializer(source='projectmember_set', many=True, read_only=True)
    member_count = serializers.ReadOnlyField()
    is_overdue = serializers.ReadOnlyField()
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    class Meta:
        model = Project
        fields = [
            'id', 'title', 'description', 'owner', 'priority', 'priority_display',
            'status', 'status_display', 'start_date', 'due_date', 'created_at',
            'updated_at', 'members_detail', 'member_count', 'is_overdue'
        ]
        read_only_fields = ['id', 'owner', 'created_at', 'updated_at']
    def create(self, validated_data):
        validated_data['owner'] = self.context['request'].user
        project = Project.objects.create(**validated_data)
        ProjectMember.objects.get_or_create(
            user=project.owner,
            project=project,
            defaults={'role': 'owner'}
        )
        return project
class ProjectCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ['title', 'description', 'priority', 'due_date', 'start_date']
class ProjectListSerializer(serializers.ModelSerializer):
    owner = UserListSerializer(read_only=True)
    member_count = serializers.ReadOnlyField()
    is_overdue = serializers.ReadOnlyField()
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    class Meta:
        model = Project
        fields = [
            'id', 'title', 'description', 'owner', 'priority', 'priority_display',
            'status', 'status_display', 'due_date', 'created_at',
            'member_count', 'is_overdue'
        ]
class ProjectInvitationSerializer(serializers.ModelSerializer):
    project = ProjectListSerializer(read_only=True)
    invited_by = UserListSerializer(read_only=True)
    invited_user = UserListSerializer(read_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    class Meta:
        model = ProjectInvitation
        fields = [
            'id', 'project', 'invited_by', 'invited_user', 'email',
            'role', 'role_display', 'message', 'status', 'status_display',
            'created_at', 'responded_at'
        ]
        read_only_fields = ['id', 'project', 'invited_by', 'created_at', 'responded_at']
class SendInvitationSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=ProjectMember.ROLE_CHOICES, default='member')
    message = serializers.CharField(required=False, allow_blank=True)
    def validate_user_id(self, value):
        try:
            user = User.objects.get(id=value)
            return user
        except User.DoesNotExist:
            raise serializers.ValidationError("المستخدم غير موجود")
    def validate(self, attrs):
        project = self.context['project']
        user = attrs['user_id']
        if ProjectMember.objects.filter(project=project, user=user).exists():
            raise serializers.ValidationError("هذا المستخدم عضو بالفعل في المشروع")
        if ProjectInvitation.objects.filter(
            project=project,
            invited_user=user,
            status='pending'
        ).exists():
            raise serializers.ValidationError("تم إرسال دعوة لهذا المستخدم مسبقاً")
        attrs['user'] = user
        return attrs