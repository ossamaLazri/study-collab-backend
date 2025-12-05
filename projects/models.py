from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
User = get_user_model()
class Project(models.Model):
    PRIORITY_CHOICES = [
        ('low', 'Faible'),
        ('medium', 'Moyenne'),
        ('high', 'Élevée'),
        ('urgent', 'Urgente'),
    ]
    STATUS_CHOICES = [
        ('planning', 'En planification'),
        ('in_progress', 'En cours'),
        ('review', 'En révision'),
        ('completed', 'Terminé'),
        ('cancelled', 'Annulé'),
    ]
    title = models.CharField(max_length=200, verbose_name='Titre du projet')
    description = models.TextField(verbose_name='Description du projet')
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='owned_projects',
        verbose_name='Propriétaire du projet'
    )
    members = models.ManyToManyField(
        User,
        through='ProjectMember',
        related_name='projects',
        verbose_name='Membres'
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='medium',
        verbose_name='Priorité'
    )
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='planning',
        verbose_name='Statut du projet'
    )
    start_date = models.DateField(default=timezone.now, verbose_name='Date de début')
    due_date = models.DateField(verbose_name='Date limite')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'Projet'
        verbose_name_plural = 'Projets'
        ordering = ['-created_at']
    def __str__(self):
        return self.title
    @property
    def member_count(self):
        return self.members.count()
    @property
    def is_overdue(self):
        return timezone.now().date() > self.due_date if self.due_date else False
class ProjectMember(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Propriétaire'),
        ('admin', 'Administrateur'),
        ('member', 'Membre'),
        ('viewer', 'Observateur'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='Utilisateur')
    project = models.ForeignKey(Project, on_delete=models.CASCADE, verbose_name='Projet')
    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='member',
        verbose_name='Rôle'
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ('user', 'project')
        verbose_name = 'Membre du projet'
        verbose_name_plural = 'Membres des projets'
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.project.title} ({self.get_role_display()})"
class ProjectInvitation(models.Model):
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('accepted', 'Acceptée'),
        ('rejected', 'Refusée'),
        ('cancelled', 'Annulée'),
    ]
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='invitations',
        verbose_name='Projet'
    )
    invited_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='sent_invitations',
        verbose_name='Expéditeur'
    )
    invited_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='received_invitations',
        verbose_name='Utilisateur invité'
    )
    email = models.EmailField(verbose_name='Adresse e-mail')
    role = models.CharField(
        max_length=10,
        choices=ProjectMember.ROLE_CHOICES,
        default='member',
        verbose_name='Rôle proposé'
    )
    message = models.TextField(blank=True, verbose_name='Message d\'invitation')
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Statut de l\'invitation'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        unique_together = ('project', 'invited_user')
        verbose_name = 'Invitation de projet'
        verbose_name_plural = 'Invitations de projets'
        ordering = ['-created_at']
    def __str__(self):
        return f"Invitation de {self.invited_user.get_full_name()} pour le projet {self.project.title}"