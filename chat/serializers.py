from rest_framework import serializers
from django.contrib.auth import get_user_model
from accounts.serializers import UserListSerializer
from .models import ChatRoom, ChatMessage, Announcement, MessageRead, UserPresence
User = get_user_model()
class ChatRoomSerializer(serializers.ModelSerializer):
    project_title = serializers.CharField(source='project.title', read_only=True)
    online_count = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    room_name = serializers.ReadOnlyField()
    class Meta:
        model = ChatRoom
        fields = ['id', 'project', 'project_title', 'room_name', 'online_count', 'unread_count', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']
    def get_online_count(self, obj):
        return obj.online_users.filter(status='online').count()
    def get_unread_count(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            total_messages = obj.messages.count()
            read_messages = MessageRead.objects.filter(
                message__room=obj,
                user=request.user
            ).count()
            return total_messages - read_messages
        return 0
class ChatMessageSerializer(serializers.ModelSerializer):
    sender = UserListSerializer(read_only=True)
    file_name = serializers.ReadOnlyField()
    formatted_file_size = serializers.ReadOnlyField()
    file_url = serializers.SerializerMethodField()
    is_own_message = serializers.SerializerMethodField()
    reply_to_message = serializers.SerializerMethodField()
    read_by_users = serializers.SerializerMethodField()
    class Meta:
        model = ChatMessage
        fields = [
            'id', 'room', 'sender', 'content', 'message_type', 'file_attachment',
            'file_name', 'file_url', 'formatted_file_size', 'is_edited', 'edited_at',
            'reply_to', 'reply_to_message', 'is_pinned', 'created_at',
            'is_own_message', 'read_by_users'
        ]
        read_only_fields = ['id', 'sender', 'is_edited', 'edited_at', 'created_at']
    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file_attachment and request:
            return request.build_absolute_uri(obj.file_attachment.url)
        return None
    def get_is_own_message(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.sender == request.user
        return False
    def get_reply_to_message(self, obj):
        if obj.reply_to:
            return {
                'id': obj.reply_to.id,
                'content': obj.reply_to.content[:100],
                'sender_name': obj.reply_to.sender.get_full_name(),
                'message_type': obj.reply_to.message_type
            }
        return None
    def get_read_by_users(self, obj):
        read_users = obj.read_by.select_related('user').all()
        return [
            {
                'user_id': read.user.id,
                'username': read.user.get_full_name(),
                'read_at': read.read_at
            }
            for read in read_users
        ]
    def create(self, validated_data):
        validated_data['sender'] = self.context['request'].user
        return super().create(validated_data)
class MessageCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['content', 'message_type', 'file_attachment', 'reply_to']
    def create(self, validated_data):
        validated_data['sender'] = self.context['request'].user
        if 'room' not in validated_data:
            validated_data['room'] = self.context.get('room')
        return super().create(validated_data)
class AnnouncementSerializer(serializers.ModelSerializer):
    author = UserListSerializer(read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    is_expired = serializers.ReadOnlyField()
    class Meta:
        model = Announcement
        fields = [
            'id', 'project', 'title', 'content', 'author', 'priority',
            'priority_display', 'is_pinned', 'expires_at', 'is_expired',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'author', 'created_at', 'updated_at']
    def create(self, validated_data):
        validated_data['author'] = self.context['request'].user
        return super().create(validated_data)
class UserPresenceSerializer(serializers.ModelSerializer):
    user = UserListSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    class Meta:
        model = UserPresence
        fields = ['id', 'user', 'status', 'status_display', 'last_seen']
        read_only_fields = ['id', 'user', 'last_seen']
class MessageReadSerializer(serializers.ModelSerializer):
    user = UserListSerializer(read_only=True)
    class Meta:
        model = MessageRead
        fields = ['id', 'message', 'user', 'read_at']
        read_only_fields = ['id', 'user', 'read_at']