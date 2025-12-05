from rest_framework import serializers
from django.contrib.auth import get_user_model
from accounts.serializers import UserListSerializer
from .models import FileFolder, ProjectFile, FileDownload
User = get_user_model()
class FileFolderSerializer(serializers.ModelSerializer):
    created_by = UserListSerializer(read_only=True)
    file_count = serializers.ReadOnlyField()
    parent_name = serializers.CharField(source='parent.name', read_only=True)
    path = serializers.ReadOnlyField()
    class Meta:
        model = FileFolder
        fields = [
            'id', 'name', 'project', 'parent', 'parent_name',
            'created_by', 'created_at', 'file_count', 'path'
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'project']
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)
    def validate(self, data):
        project = self.context.get('project')
        if project:
            existing = FileFolder.objects.filter(
                project=project,
                parent=data.get('parent'),
                name=data.get('name')
            )
            if existing.exists():
                raise serializers.ValidationError({
                    'name': 'مجلد بهذا الاسم موجود بالفعل في هذا المكان'
                })
        return data
class ProjectFileSerializer(serializers.ModelSerializer):
    uploaded_by = UserListSerializer(read_only=True)
    folder_name = serializers.CharField(source='folder.name', read_only=True)
    folder_path = serializers.CharField(source='folder.path', read_only=True)
    formatted_size = serializers.ReadOnlyField()
    file_extension = serializers.ReadOnlyField()
    file_url = serializers.SerializerMethodField()
    class Meta:
        model = ProjectFile
        fields = [
            'id', 'name', 'description', 'file', 'file_url', 'project',
            'folder', 'folder_name', 'folder_path', 'uploaded_by',
            'file_size', 'formatted_size', 'file_type', 'file_extension',
            'version', 'is_latest', 'downloads', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'uploaded_by', 'file_size', 'file_type', 'version',
            'is_latest', 'downloads', 'created_at', 'updated_at'
        ]
    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None
    def create(self, validated_data):
        validated_data['uploaded_by'] = self.context['request'].user
        return super().create(validated_data)
class FileUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectFile
        fields = ['name', 'description', 'file', 'folder']
    def create(self, validated_data):
        validated_data['uploaded_by'] = self.context['request'].user
        validated_data['project'] = self.context['project']
        return super().create(validated_data)
class FileDownloadSerializer(serializers.ModelSerializer):
    downloaded_by = UserListSerializer(read_only=True)
    file_name = serializers.CharField(source='file.name', read_only=True)
    class Meta:
        model = FileDownload
        fields = ['id', 'file', 'file_name', 'downloaded_by', 'downloaded_at', 'ip_address']
        read_only_fields = ['id', 'downloaded_by', 'downloaded_at', 'ip_address']