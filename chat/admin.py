from django.contrib import admin
from .models import ChatRoom, ChatMessage, Announcement, MessageRead, UserPresence
@admin.register(ChatRoom)
class ChatRoomAdmin(admin.ModelAdmin):
    list_display = ['project', 'room_name', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['project__title']
    readonly_fields = ['room_name', 'created_at']
@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ['sender', 'room', 'message_type', 'content_preview', 'is_pinned', 'created_at']
    list_filter = ['message_type', 'is_pinned', 'is_edited', 'created_at']
    search_fields = ['content', 'sender__username', 'room__project__title']
    raw_id_fields = ['sender', 'room', 'reply_to']
    readonly_fields = ['created_at', 'file_name', 'formatted_file_size']
    def content_preview(self, obj):
        return obj.content[:100] + ('...' if len(obj.content) > 100 else '')
    content_preview.short_description = 'Aperçu du contenu'
@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'author', 'priority', 'is_pinned', 'is_expired', 'created_at']
    list_filter = ['priority', 'is_pinned', 'created_at', 'expires_at']
    search_fields = ['title', 'content', 'project__title', 'author__username']
    raw_id_fields = ['project', 'author']
    readonly_fields = ['is_expired', 'created_at', 'updated_at']
@admin.register(MessageRead)
class MessageReadAdmin(admin.ModelAdmin):
    list_display = ['message_id', 'user', 'message_content_preview', 'read_at']
    list_filter = ['read_at']
    search_fields = ['user__username', 'message__content']
    raw_id_fields = ['message', 'user']
    readonly_fields = ['read_at']
    def message_content_preview(self, obj):
        return obj.message.content[:50] + ('...' if len(obj.message.content) > 50 else '')
    message_content_preview.short_description = 'Aperçu du message'
@admin.register(UserPresence)
class UserPresenceAdmin(admin.ModelAdmin):
    list_display = ['user', 'room', 'status', 'last_seen']
    list_filter = ['status', 'last_seen']
    search_fields = ['user__username', 'room__project__title']
    raw_id_fields = ['user', 'room']
    readonly_fields = ['last_seen']