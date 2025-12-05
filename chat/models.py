import os
from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import FileExtensionValidator
from projects.models import Project
User = get_user_model()
def chat_file_upload_path(instance, filename):
    return f'chat/{instance.project.id}/{filename}'
class ChatRoom(models.Model):
    project = models.OneToOneField(
        Project,
        on_delete=models.CASCADE,
        related_name='chat_room',
        verbose_name='Projet'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, verbose_name='Actif')
    class Meta:
        verbose_name = 'Salon de Chat'
        verbose_name_plural = 'Salons de Chat'
    def __str__(self):
        return f"Chat - {self.project.title}"
    @property
    def room_name(self):
        return f"project_{self.project.id}"
class ChatMessage(models.Model):
    MESSAGE_TYPES = [
        ('text', 'Texte'),
        ('file', 'Fichier'),
        ('system', 'Système'),
        ('announcement', 'Annonce'),
    ]
    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='Salon'
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='chat_messages',
        verbose_name='Expéditeur'
    )
    content = models.TextField(verbose_name='Contenu')
    message_type = models.CharField(
        max_length=20,
        choices=MESSAGE_TYPES,
        default='text',
        verbose_name='Type de Message'
    )
    file_attachment = models.FileField(
        upload_to=chat_file_upload_path,
        null=True,
        blank=True,
        validators=[FileExtensionValidator(
            allowed_extensions=['jpg', 'jpeg', 'png', 'gif', 'pdf', 'doc', 'docx', 'txt', 'zip']
        )],
        verbose_name='Fichier Joint'
    )
    is_edited = models.BooleanField(default=False, verbose_name='Modifié')
    edited_at = models.DateTimeField(null=True, blank=True, verbose_name='Modifié le')
    reply_to = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='replies',
        verbose_name='Réponse à'
    )
    is_pinned = models.BooleanField(default=False, verbose_name='Épinglé')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'Message de Chat'
        verbose_name_plural = 'Messages de Chat'
        ordering = ['created_at']
    def __str__(self):
        return f"{self.sender.get_full_name()}: {self.content[:50]}"
    @property
    def file_name(self):
        if self.file_attachment:
            return os.path.basename(self.file_attachment.name)
        return None
    @property
    def file_size(self):
        if self.file_attachment:
            return self.file_attachment.size
        return 0
    @property
    def formatted_file_size(self):
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
class Announcement(models.Model):
    PRIORITY_CHOICES = [
        ('low', 'Faible'),
        ('normal', 'Normal'),
        ('high', 'Élevé'),
        ('urgent', 'Urgent'),
    ]
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='announcements',
        verbose_name='Projet'
    )
    title = models.CharField(max_length=200, verbose_name='Titre')
    content = models.TextField(verbose_name='Contenu')
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='announcements',
        verbose_name='Auteur'
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='normal',
        verbose_name='Priorité'
    )
    is_pinned = models.BooleanField(default=False, verbose_name='Épinglé')
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name='Expire le')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'Annonce'
        verbose_name_plural = 'Annonces'
        ordering = ['-is_pinned', '-created_at']
    def __str__(self):
        return self.title
    @property
    def is_expired(self):
        if self.expires_at:
            from django.utils import timezone
            return timezone.now() > self.expires_at
        return False
class MessageRead(models.Model):
    message = models.ForeignKey(
        ChatMessage,
        on_delete=models.CASCADE,
        related_name='read_by',
        verbose_name='Message'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='read_messages',
        verbose_name='Utilisateur'
    )
    read_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ('message', 'user')
        verbose_name = 'Message Lu'
        verbose_name_plural = 'Messages Lus'
    def __str__(self):
        return f"{self.user.get_full_name()} a lu {self.message.id}"
class UserPresence(models.Model):
    STATUS_CHOICES = [
        ('online', 'En ligne'),
        ('away', 'Absent'),
        ('offline', 'Hors ligne'),
    ]
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='presence_status',
        verbose_name='Utilisateur'
    )
    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name='online_users',
        verbose_name='Salon'
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='online',
        verbose_name='Statut'
    )
    last_seen = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = ('user', 'room')
        verbose_name = 'Présence Utilisateur'
        verbose_name_plural = 'Présences Utilisateurs'
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.get_status_display()}"