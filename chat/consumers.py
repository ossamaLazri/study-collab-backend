import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.conf import settings
import jwt
from projects.models import Project, ProjectMember
from .models import ChatRoom, ChatMessage, UserPresence
from .serializers import ChatMessageSerializer
User = get_user_model()
class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.project_id = self.scope['url_route']['kwargs']['project_id']
        self.room_group_name = f'chat_project_{self.project_id}'
        await self.authenticate_user()
        if self.user and not isinstance(self.user, AnonymousUser):
            is_member = await self.check_project_membership()
            if is_member:
                await self.channel_layer.group_add(
                    self.room_group_name,
                    self.channel_name
                )
                await self.update_user_presence('online')
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'user_presence_update',
                        'user_id': self.user.id,
                        'username': self.user.get_full_name(),
                        'status': 'online',
                        'action': 'joined'
                    }
                )
                await self.accept()
            else:
                await self.close(code=4003)
        else:
            await self.close(code=4001)
    async def disconnect(self, close_code):
        if hasattr(self, 'user') and self.user and not isinstance(self.user, AnonymousUser):
            await self.update_user_presence('offline')
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'user_presence_update',
                    'user_id': self.user.id,
                    'username': self.user.get_full_name(),
                    'status': 'offline',
                    'action': 'left'
                }
            )
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )
    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')
        if message_type == 'chat_message':
            content = data.get('content', '').strip()
            reply_to_id = data.get('reply_to')
            if content:
                message = await self.save_message(content, reply_to_id)
                if message:
                    message_data = await self.serialize_message(message)
                    await self.channel_layer.group_send(
                        self.room_group_name,
                        {
                            'type': 'chat_message',
                            'message': message_data
                        }
                    )
        elif message_type == 'typing':
            is_typing = data.get('is_typing', False)
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'typing_indicator',
                    'user_id': self.user.id,
                    'username': self.user.get_full_name(),
                    'is_typing': is_typing
                }
            )
        elif message_type == 'mark_messages_read':
            message_ids = data.get('message_ids', [])
            await self.mark_messages_read(message_ids)
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'chat_message',
            'message': event['message']
        }))
    async def typing_indicator(self, event):
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'typing_indicator',
                'user_id': event['user_id'],
                'username': event['username'],
                'is_typing': event['is_typing']
            }))
    async def user_presence_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'user_presence_update',
            'user_id': event['user_id'],
            'username': event['username'],
            'status': event['status'],
            'action': event['action']
        }))
    @database_sync_to_async
    def authenticate_user(self):
        try:
            query_params = self.scope.get('query_string', b'').decode()
            token = None
            for param in query_params.split('&'):
                if param.startswith('token='):
                    token = param.split('=', 1)[1]
                    break
            if token:
                import base64
                import json
                try:
                    header, payload, signature = token.split('.')
                    payload += '=' * (4 - len(payload) % 4)
                    decoded_payload = base64.urlsafe_b64decode(payload)
                    user_data = json.loads(decoded_payload)
                    user_id = user_data.get('user_id')
                    if user_id:
                        self.user = User.objects.get(id=user_id)
                        return
                except (ValueError, json.JSONDecodeError, User.DoesNotExist):
                    pass
            self.user = AnonymousUser()
        except Exception as e:
            print(f"Auth error: {e}")
            self.user = AnonymousUser()
    @database_sync_to_async
    def check_project_membership(self):
        try:
            project = Project.objects.get(id=self.project_id)
            return ProjectMember.objects.filter(
                project=project,
                user=self.user
            ).exists()
        except Project.DoesNotExist:
            return False
    @database_sync_to_async
    def save_message(self, content, reply_to_id=None):
        try:
            project = Project.objects.get(id=self.project_id)
            chat_room, _ = ChatRoom.objects.get_or_create(project=project)
            reply_to = None
            if reply_to_id:
                try:
                    reply_to = ChatMessage.objects.get(id=reply_to_id, room=chat_room)
                except ChatMessage.DoesNotExist:
                    pass
            message = ChatMessage.objects.create(
                room=chat_room,
                sender=self.user,
                content=content,
                message_type='text',
                reply_to=reply_to
            )
            return message
        except Exception as e:
            print(f"Error saving message: {e}")
            return None
    @database_sync_to_async
    def serialize_message(self, message):
        from django.http import HttpRequest
        request = HttpRequest()
        request.user = self.user
        serializer = ChatMessageSerializer(message, context={'request': request})
        return serializer.data
    @database_sync_to_async
    def update_user_presence(self, status):
        try:
            project = Project.objects.get(id=self.project_id)
            chat_room, _ = ChatRoom.objects.get_or_create(project=project)
            presence, _ = UserPresence.objects.get_or_create(
                user=self.user,
                room=chat_room,
                defaults={'status': status}
            )
            if presence.status != status:
                presence.status = status
                presence.save()
        except Exception as e:
            print(f"Error updating presence: {e}")
    @database_sync_to_async
    def mark_messages_read(self, message_ids):
        try:
            from .models import MessageRead
            for msg_id in message_ids:
                try:
                    message = ChatMessage.objects.get(id=msg_id)
                    MessageRead.objects.get_or_create(
                        message=message,
                        user=self.user
                    )
                except ChatMessage.DoesNotExist:
                    continue
        except Exception as e:
            print(f"Error marking messages as read: {e}")