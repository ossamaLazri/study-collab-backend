from django.contrib import admin
from .models import FileFolder, ProjectFile, FileDownload
@admin.register(FileFolder)
class FileFolderAdmin(admin.ModelAdmin):
    list_display = ['name', 'project', 'parent', 'created_by', 'file_count', 'created_at']
    list_filter = ['project', 'created_at']
    search_fields = ['name', 'project__title']
    raw_id_fields = ['project', 'parent', 'created_by']
    readonly_fields = ['file_count', 'path', 'created_at']
@admin.register(ProjectFile)
class ProjectFileAdmin(admin.ModelAdmin):
    list_display = ['name', 'project', 'folder', 'uploaded_by', 'formatted_size', 'file_type', 'version', 'is_latest', 'downloads', 'created_at']
    list_filter = ['project', 'file_type', 'is_latest', 'created_at']
    search_fields = ['name', 'project__title', 'uploaded_by__username']
    raw_id_fields = ['project', 'folder', 'uploaded_by']
    readonly_fields = ['file_size', 'file_type', 'formatted_size', 'file_extension', 'version', 'downloads', 'created_at', 'updated_at']
@admin.register(FileDownload)
class FileDownloadAdmin(admin.ModelAdmin):
    list_display = ['file', 'downloaded_by', 'downloaded_at', 'ip_address']
    list_filter = ['downloaded_at']
    search_fields = ['file__name', 'downloaded_by__username']
    raw_id_fields = ['file', 'downloaded_by']
    readonly_fields = ['downloaded_at']