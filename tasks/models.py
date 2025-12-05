from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from projects.models import Project
User = get_user_model()
class Task(models.Model):
    PRIORITY_CHOICES = [
        ('low', 'Faible'),
        ('medium', 'Moyenne'),
        ('high', 'Élevée'),
        ('urgent', 'Urgente'),
    ]
    STATUS_CHOICES = [
        ('todo', 'À faire'),
        ('in_progress', 'En cours'),
        ('done', 'Terminé'),
    ]
    title = models.CharField(max_length=200, verbose_name='Titre de la tâche')
    description = models.TextField(blank=True, verbose_name='Description de la tâche')
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='tasks',
        verbose_name='Projet'
    )
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
        verbose_name='Assigné à'
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_tasks',
        verbose_name='Créateur de la tâche'
    )
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='todo',
        verbose_name='Statut de la tâche'
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='medium',
        verbose_name='Priorité'
    )
    due_date = models.DateField(null=True, blank=True, verbose_name='Date limite')
    order = models.PositiveIntegerField(default=0, verbose_name='Ordre')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        verbose_name = 'Tâche'
        verbose_name_plural = 'Tâches'
        ordering = ['status', 'order', '-created_at']
    def __str__(self):
        return self.title
    @property
    def is_overdue(self):
        if self.due_date and self.status != 'done':
            return timezone.now().date() > self.due_date
        return False
    @property
    def days_remaining(self):
        if self.due_date:
            diff = self.due_date - timezone.now().date()
            return diff.days
        return None
    def save(self, *args, **kwargs):
        if self.status == 'done' and not self.completed_at:
            self.completed_at = timezone.now()
        elif self.status != 'done':
            self.completed_at = None
        super().save(*args, **kwargs)
class TaskComment(models.Model):
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Tâche'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name='Auteur'
    )
    content = models.TextField(verbose_name='Contenu')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'Commentaire de tâche'
        verbose_name_plural = 'Commentaires de tâches'
        ordering = ['-created_at']
    def __str__(self):
        return f"Commentaire sur {self.task.title} par {self.author.get_full_name()}"