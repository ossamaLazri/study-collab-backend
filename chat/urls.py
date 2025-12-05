from django.urls import path
from . import views
app_name = 'chat'
urlpatterns = [
    path('projects/<int:project_id>/room/',
         views.ProjectChatRoomView.as_view(),
         name='project-chat-room'),
    path('projects/<int:project_id>/messages/',
         views.ChatMessagesListCreateView.as_view(),
         name='chat-messages'),
    path('messages/<int:pk>/',
         views.ChatMessageDetailView.as_view(),
         name='message-detail'),
    path('projects/<int:project_id>/messages/mark-read/',
         views.mark_messages_read,
         name='mark-messages-read'),
    path('messages/<int:message_id>/pin/',
         views.pin_message,
         name='pin-message'),
    path('projects/<int:project_id>/announcements/',
         views.ProjectAnnouncementsListCreateView.as_view(),
         name='project-announcements'),
    path('announcements/<int:pk>/',
         views.AnnouncementDetailView.as_view(),
         name='announcement-detail'),
    path('projects/<int:project_id>/stats/',
         views.chat_room_stats,
         name='chat-room-stats'),
]