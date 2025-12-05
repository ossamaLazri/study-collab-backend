from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.http import HttpResponse, Http404
from django.core.exceptions import PermissionDenied
from projects.models import Project, ProjectMember
from .models import FileFolder, ProjectFile, FileDownload
from .serializers import (
    FileFolderSerializer, ProjectFileSerializer,
    FileUploadSerializer, FileDownloadSerializer
)
class ProjectFileFolderListCreateView(generics.ListCreateAPIView):
    serializer_class = FileFolderSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا المشروع")
        return FileFolder.objects.filter(project=project)
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية لإنشاء مجلدات في هذا المشروع")
        serializer.context['project'] = project
        serializer.save(project=project)
class FileFolderDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FileFolderSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return FileFolder.objects.all()
    def get_object(self):
        folder = super().get_object()
        if not ProjectMember.objects.filter(project=folder.project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا المجلد")
        return folder
class ProjectFileListCreateView(generics.ListCreateAPIView):
    serializer_class = ProjectFileSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا المشروع")
        queryset = ProjectFile.objects.filter(project=project)
        folder_id = self.request.query_params.get('folder')
        if folder_id:
            queryset = queryset.filter(folder_id=folder_id)
        file_type = self.request.query_params.get('type')
        if file_type:
            queryset = queryset.filter(file_type__icontains=file_type)
        latest_only = self.request.query_params.get('latest_only', 'true')
        if latest_only.lower() == 'true':
            queryset = queryset.filter(is_latest=True)
        return queryset.order_by('-created_at')
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return FileUploadSerializer
        return ProjectFileSerializer
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية لرفع الملفات في هذا المشروع")
        serializer.context['project'] = project
        serializer.save(project=project)
class ProjectFileDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectFileSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return ProjectFile.objects.all()
    def get_object(self):
        file_obj = super().get_object()
        if not ProjectMember.objects.filter(project=file_obj.project, user=self.request.user).exists():
            raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا الملف")
        return file_obj
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def download_file(request, file_id):
    try:
        file_obj = ProjectFile.objects.get(id=file_id)
    except ProjectFile.DoesNotExist:
        raise Http404("الملف غير موجود")
    if not ProjectMember.objects.filter(project=file_obj.project, user=request.user).exists():
        raise PermissionDenied("ليس لديك صلاحية لتحميل هذا الملف")
    FileDownload.objects.create(
        file=file_obj,
        downloaded_by=request.user,
        ip_address=request.META.get('REMOTE_ADDR')
    )
    file_obj.downloads += 1
    file_obj.save(update_fields=['downloads'])
    try:
        response = HttpResponse(file_obj.file.read(), content_type='application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{file_obj.name}"'
        return response
    except FileNotFoundError:
        raise Http404("الملف غير موجود على الخادم")
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def project_file_stats(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if not ProjectMember.objects.filter(project=project, user=request.user).exists():
        raise PermissionDenied("ليس لديك صلاحية للوصول إلى هذا المشروع")
    files = ProjectFile.objects.filter(project=project, is_latest=True)
    stats = {
        'total_files': files.count(),
        'total_size': sum(f.file_size for f in files),
        'total_downloads': sum(f.downloads for f in files),
        'file_types': {},
        'recent_files': []
    }
    for file_obj in files:
        file_type = file_obj.file_type or 'unknown'
        if file_type in stats['file_types']:
            stats['file_types'][file_type] += 1
        else:
            stats['file_types'][file_type] = 1
    recent_files = files.order_by('-created_at')[:5]
    stats['recent_files'] = ProjectFileSerializer(
        recent_files,
        many=True,
        context={'request': request}
    ).data
    size = stats['total_size']
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            stats['formatted_total_size'] = f"{size:.1f} {unit}"
            break
        size /= 1024.0
    else:
        stats['formatted_total_size'] = f"{size:.1f} TB"
    return Response(stats)