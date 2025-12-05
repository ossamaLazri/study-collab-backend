from django.contrib import admin
from .models import Task, TaskComment
@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'assigned_to', 'status', 'priority', 'due_date', 'created_at']
    list_filter = ['status', 'priority', 'project', 'created_at']
    search_fields = ['title', 'description', 'project__title']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at', 'completed_at']
    fieldsets = (
        ('Informations de base', {
            'fields': ('title', 'description', 'project')
        }),
        ('Attribution et statut', {
            'fields': ('assigned_to', 'created_by', 'status', 'priority')
        }),
        ('Dates', {
            'fields': ('due_date', 'order')
        }),
        ('Informations système', {
            'fields': ('created_at', 'updated_at', 'completed_at'),
            'classes': ('collapse',)
        }),
    )
@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ['task', 'author', 'created_at']
    list_filter = ['created_at', 'task__project']
    search_fields = ['content', 'task__title', 'author__first_name', 'author__last_name']
    ordering = ['-created_at']