import os
from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import FileExtensionValidator
from projects.models import Project
User = get_user_model()
def file_upload_path(instance, filename):
    return f'projects/{instance.project.id}/{instance.folder.path}/{filename}'
class FileFolder(models.Model):
    name = models.CharField(max_length=100, verbose_name='اسم المجلد')
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='folders',
        verbose_name='المشروع'
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subfolders',
        verbose_name='المجلد الأب'
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_folders',
        verbose_name='منشئ المجلد'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'مجلد'
        verbose_name_plural = 'مجلدات'
        unique_together = ('project', 'parent', 'name')
        ordering = ['name']
    def __str__(self):
        return self.name
    @property
    def path(self):
        if self.parent:
            return f"{self.parent.path}/{self.name}"
        return self.name
    @property
    def file_count(self):
        return self.files.count() + sum(subfolder.file_count for subfolder in self.subfolders.all())
class ProjectFile(models.Model):
    ALLOWED_EXTENSIONS = [
        'pdf', 'doc', 'docx', 'ppt', 'pptx', 'xls', 'xlsx',
        'txt', 'md', 'zip', 'rar', '7z',
        'jpg', 'jpeg', 'png', 'gif', 'bmp', 'svg',
        'mp4', 'avi', 'mov', 'wmv',
        'py', 'js', 'html', 'css', 'json', 'xml',
        'c', 'cpp', 'java', 'php', 'sql'
    ]
    name = models.CharField(max_length=255, verbose_name='اسم الملف')
    description = models.TextField(blank=True, verbose_name='وصف الملف')
    file = models.FileField(
        upload_to=file_upload_path,
        validators=[FileExtensionValidator(allowed_extensions=ALLOWED_EXTENSIONS)],
        verbose_name='الملف'
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='files',
        verbose_name='المشروع'
    )
    folder = models.ForeignKey(
        FileFolder,
        on_delete=models.CASCADE,
        related_name='files',
        verbose_name='المجلد'
    )
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='uploaded_files',
        verbose_name='رافع الملف'
    )
    file_size = models.BigIntegerField(verbose_name='حجم الملف')
    file_type = models.CharField(max_length=50, verbose_name='نوع الملف')
    version = models.PositiveIntegerField(default=1, verbose_name='الإصدار')
    is_latest = models.BooleanField(default=True, verbose_name='أحدث إصدار')
    downloads = models.PositiveIntegerField(default=0, verbose_name='عدد التحميلات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'ملف'
        verbose_name_plural = 'ملفات'
        ordering = ['-created_at']
    def __str__(self):
        return self.name
    def save(self, *args, **kwargs):
        if self.file:
            self.file_size = self.file.size
            self.file_type = os.path.splitext(self.file.name)[1][1:].lower()
            if self.pk is None:
                existing_files = ProjectFile.objects.filter(
                    project=self.project,
                    folder=self.folder,
                    name=self.name
                )
                if existing_files.exists():
                    existing_files.update(is_latest=False)
                    self.version = existing_files.aggregate(
                        max_version=models.Max('version')
                    )['max_version'] + 1
        super().save(*args, **kwargs)
    @property
    def file_extension(self):
        return self.file_type
    @property
    def formatted_size(self):
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
class FileDownload(models.Model):
    file = models.ForeignKey(
        ProjectFile,
        on_delete=models.CASCADE,
        related_name='download_history',
        verbose_name='الملف'
    )
    downloaded_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='file_downloads',
        verbose_name='المحمّل'
    )
    downloaded_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    class Meta:
        verbose_name = 'تحميل ملف'
        verbose_name_plural = 'تحميلات الملفات'
        ordering = ['-downloaded_at']
    def __str__(self):
        return f"{self.file.name} - {self.downloaded_by.get_full_name()}"