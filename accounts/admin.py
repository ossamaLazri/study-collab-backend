from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('email', 'username', 'first_name', 'last_name', 'major', 'university', 'is_active', 'date_joined')
    list_filter = ('is_active', 'is_staff', 'major', 'university', 'date_joined')
    search_fields = ('email', 'username', 'first_name', 'last_name')
    ordering = ('date_joined',)
    fieldsets = UserAdmin.fieldsets + (
        ('Informations supplémentaires', {
            'fields': ('avatar', 'major', 'university', 'phone', 'bio')
        }),
    )
    readonly_fields = ('date_joined',)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Informations supplémentaires', {
            'fields': ('email', 'first_name', 'last_name', 'major', 'university', 'phone')
        }),
    )