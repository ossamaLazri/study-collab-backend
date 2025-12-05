from django.contrib import admin
from .models import Project, ProjectMember, ProjectInvitation
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'status', 'priority', 'due_date', 'member_count', 'created_at')
    list_filter = ('status', 'priority', 'created_at', 'due_date')
    search_fields = ('title', 'description', 'owner__email', 'owner__first_name', 'owner__last_name')
    readonly_fields = ('created_at', 'updated_at', 'member_count')
    date_hierarchy = 'created_at'
    fieldsets = (
        ('Informations de base', {
            'fields': ('title', 'description', 'owner')
        }),
        ('Détails', {
            'fields': ('status', 'priority', 'start_date', 'due_date')
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
@admin.register(ProjectMember)
class ProjectMemberAdmin(admin.ModelAdmin):
    list_display = ('user', 'project', 'role', 'joined_at')
    list_filter = ('role', 'joined_at')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'project__title')
    readonly_fields = ('joined_at',)
@admin.register(ProjectInvitation)
class ProjectInvitationAdmin(admin.ModelAdmin):
    list_display = ('invited_user', 'project', 'invited_by', 'role', 'status', 'created_at')
    list_filter = ('status', 'role', 'created_at')
    search_fields = ('invited_user__email', 'project__title', 'invited_by__email')
    readonly_fields = ('created_at', 'responded_at')
    fieldsets = (
        ('Informations d\'invitation', {
            'fields': ('project', 'invited_by', 'invited_user', 'email', 'role')
        }),
        ('Contenu', {
            'fields': ('message', 'status')
        }),
        ('Dates', {
            'fields': ('created_at', 'responded_at'),
            'classes': ('collapse',)
        }),
    )