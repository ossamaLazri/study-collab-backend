from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from projects.models import Project, ProjectMember
from .models import ChatRoom, ChatMessage, Announcement, MessageRead, UserPresence
from .serializers import (
    ChatRoomSerializer, ChatMessageSerializer, MessageCreateSerializer,
    AnnouncementSerializer, UserPresenceSerializer, MessageReadSerializer
)
from django.db import models
class ProjectChatRoomView(generics.RetrieveAPIView):
    serializer_class = ChatRoomSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_object(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("Vous n'avez pas accès à ce projet")
        chat_room, created = ChatRoom.objects.get_or_create(
            project=project,
            defaults={'is_active': True}
        )
        return chat_room
class ChatMessagesListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("Vous n'avez pas accès à ce projet")
        try:
            chat_room = ChatRoom.objects.get(project=project)
            messages = chat_room.messages.select_related(
                'sender', 'reply_to', 'reply_to__sender'
            ).prefetch_related('read_by__user')
            message_type = self.request.query_params.get('type')
            if message_type:
                messages = messages.filter(message_type=message_type)
            pinned_only = self.request.query_params.get('pinned')
            if pinned_only and pinned_only.lower() == 'true':
                messages = messages.filter(is_pinned=True)
            return messages.order_by('created_at')
        except ChatRoom.DoesNotExist:
            return ChatMessage.objects.none()
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MessageCreateSerializer
        return ChatMessageSerializer
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        project_id = self.kwargs.get('project_id')
        if project_id:
            project = get_object_or_404(Project, id=project_id)
            chat_room, _ = ChatRoom.objects.get_or_create(project=project)
            context['room'] = chat_room
            context['project'] = project
        return context
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("Vous n'avez pas accès à ce projet")
        chat_room, _ = ChatRoom.objects.get_or_create(project=project)
        serializer.save(
            sender=self.request.user,
            room=chat_room
        )
class ChatMessageDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ChatMessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return ChatMessage.objects.select_related('sender', 'room__project')
    def get_object(self):
        message = super().get_object()
        if not ProjectMember.objects.filter(
            project=message.room.project,
            user=self.request.user
        ).exists():
            raise PermissionDenied("Vous n'avez pas accès à ce message")
        return message
    def perform_update(self, serializer):
        if self.get_object().sender != self.request.user:
            raise PermissionDenied("Vous ne pouvez modifier que vos propres messages")
        serializer.save(is_edited=True, edited_at=timezone.now())
    def perform_destroy(self, instance):
        user = self.request.user
        if instance.sender != user:
            project_member = ProjectMember.objects.filter(
                project=instance.room.project,
                user=user,
                role__in=['owner', 'admin']
            ).first()
            if not project_member:
                raise PermissionDenied("Vous ne pouvez supprimer que vos propres messages")
        instance.delete()
class ProjectAnnouncementsListCreateView(generics.ListCreateAPIView):
    serializer_class = AnnouncementSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            raise PermissionDenied("Vous n'avez pas accès à ce projet")
        queryset = project.announcements.select_related('author')
        show_expired = self.request.query_params.get('show_expired', 'false')
        if show_expired.lower() != 'true':
            queryset = queryset.filter(
                models.Q(expires_at__isnull=True) |
                models.Q(expires_at__gt=timezone.now())
            )
        return queryset.order_by('-is_pinned', '-created_at')
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        member = ProjectMember.objects.filter(
            project=project,
            user=self.request.user,
            role__in=['owner', 'admin']
        ).first()
        if not member:
            raise PermissionDenied("Seuls les administrateurs peuvent créer des annonces")
        serializer.save(project=project)
class AnnouncementDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AnnouncementSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Announcement.objects.select_related('author', 'project')
    def get_object(self):
        announcement = super().get_object()
        if not ProjectMember.objects.filter(
            project=announcement.project,
            user=self.request.user
        ).exists():
            raise PermissionDenied("Vous n'avez pas accès à cette annonce")
        return announcement
    def perform_update(self, serializer):
        announcement = self.get_object()
        user = self.request.user
        if announcement.author != user:
            member = ProjectMember.objects.filter(
                project=announcement.project,
                user=user,
                role__in=['owner', 'admin']
            ).first()
            if not member:
                raise PermissionDenied("Vous ne pouvez modifier que vos propres annonces")
        serializer.save()
    def perform_destroy(self, instance):
        user = self.request.user
        if instance.author != user:
            member = ProjectMember.objects.filter(
                project=instance.project,
                user=user,
                role__in=['owner', 'admin']
            ).first()
            if not member:
                raise PermissionDenied("Vous ne pouvez supprimer que vos propres annonces")
        instance.delete()
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def mark_messages_read(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if not ProjectMember.objects.filter(project=project, user=request.user).exists():
        raise PermissionDenied("Vous n'avez pas accès à ce projet")
    message_ids = request.data.get('message_ids', [])
    if not message_ids:
        return Response({'error': 'Aucun ID de message fourni'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        chat_room = ChatRoom.objects.get(project=project)
        messages = ChatMessage.objects.filter(
            id__in=message_ids,
            room=chat_room
        )
        for message in messages:
            MessageRead.objects.get_or_create(
                message=message,
                user=request.user
            )
        return Response({'success': f'{len(messages)} messages marqués comme lus'})
    except ChatRoom.DoesNotExist:
        return Response({'error': 'Salon de chat non trouvé'}, status=status.HTTP_404_NOT_FOUND)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def pin_message(request, message_id):
    message = get_object_or_404(ChatMessage, id=message_id)
    member = ProjectMember.objects.filter(
        project=message.room.project,
        user=request.user,
        role__in=['owner', 'admin']
    ).first()
    if not member:
        raise PermissionDenied("Seuls les administrateurs peuvent épingler des messages")
    message.is_pinned = not message.is_pinned
    message.save()
    action = "épinglé" if message.is_pinned else "détaché"
    return Response({'success': f'Message {action} avec succès'})
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def chat_room_stats(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if not ProjectMember.objects.filter(project=project, user=request.user).exists():
        raise PermissionDenied("Vous n'avez pas accès à ce projet")
    try:
        chat_room = ChatRoom.objects.get(project=project)
        total_messages = chat_room.messages.count()
        unread_messages = total_messages - MessageRead.objects.filter(
            message__room=chat_room,
            user=request.user
        ).count()
        online_users = UserPresence.objects.filter(
            room=chat_room,
            status='online'
        ).select_related('user')
        pinned_messages = chat_room.messages.filter(is_pinned=True).count()
        from datetime import timedelta
        yesterday = timezone.now() - timedelta(days=1)
        recent_activity = chat_room.messages.filter(created_at__gte=yesterday).count()
        stats = {
            'total_messages': total_messages,
            'unread_messages': unread_messages,
            'online_users_count': online_users.count(),
            'online_users': [
                {
                    'id': presence.user.id,
                    'username': presence.user.get_full_name(),
                    'status': presence.status,
                    'last_seen': presence.last_seen
                }
                for presence in online_users
            ],
            'pinned_messages': pinned_messages,
            'recent_activity': recent_activity,
            'room_created': chat_room.created_at
        }
        return Response(stats)
    except ChatRoom.DoesNotExist:
        return Response({
            'total_messages': 0,
            'unread_messages': 0,
            'online_users_count': 0,
            'online_users': [],
            'pinned_messages': 0,
            'recent_activity': 0,
            'room_created': None
        })