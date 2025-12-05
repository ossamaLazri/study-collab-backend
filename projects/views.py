from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.utils import timezone
from utils.email_service import email_service
from .models import Project, ProjectMember, ProjectInvitation
from .serializers import (
    ProjectSerializer,
    ProjectCreateSerializer,
    ProjectListSerializer,
    ProjectInvitationSerializer,
    SendInvitationSerializer,
    ProjectMemberSerializer
)
import logging
logger = logging.getLogger(__name__)
class ProjectListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return ProjectCreateSerializer
        return ProjectListSerializer
    def get_queryset(self):
        user = self.request.user
        return Project.objects.filter(
            Q(owner=user) | Q(members=user)
        ).distinct().order_by('-created_at')
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.save(owner=request.user)
        ProjectMember.objects.get_or_create(
            user=request.user,
            project=project,
            defaults={'role': 'owner'}
        )
        project.refresh_from_db()
        response_serializer = ProjectListSerializer(project, context={'request': request})
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED
        )
class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        user = self.request.user
        return Project.objects.filter(
            Q(owner=user) | Q(members=user)
        ).distinct()
    def perform_destroy(self, instance):
        if instance.owner != self.request.user:
            return Response(
                {'message': 'Vous n\'avez pas la permission de supprimer ce projet'},
                status=status.HTTP_403_FORBIDDEN
            )
        instance.delete()
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def send_invitation(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    try:
        membership = ProjectMember.objects.get(project=project, user=request.user)
        if membership.role not in ['owner', 'admin']:
            return Response(
                {'message': 'Vous n\'avez pas la permission d\'inviter de nouveaux membres'},
                status=status.HTTP_403_FORBIDDEN
            )
    except ProjectMember.DoesNotExist:
        if project.owner == request.user:
            ProjectMember.objects.create(
                user=request.user,
                project=project,
                role='owner'
            )
        else:
            return Response(
                {'message': 'Vous n\'êtes pas membre de ce projet'},
                status=status.HTTP_403_FORBIDDEN
            )
    serializer = SendInvitationSerializer(
        data=request.data,
        context={'project': project}
    )
    if serializer.is_valid():
        user = serializer.validated_data['user']
        role = serializer.validated_data['role']
        message = serializer.validated_data.get('message', '')
        invitation = ProjectInvitation.objects.create(
            project=project,
            invited_by=request.user,
            invited_user=user,
            email=user.email,
            role=role,
            message=message
        )
        try:
            success, message = email_service.send_project_invitation(invitation)
            if success:
                logger.info(f"Project invitation sent successfully to {invitation.email}")
            else:
                logger.error(f"Failed to send invitation to {invitation.email}: {message}")
        except Exception as e:
            logger.error(f"Unexpected error sending invitation email: {e}")
        return Response({
            'message': 'Invitation envoyée avec succès',
            'invitation': ProjectInvitationSerializer(invitation).data
        }, status=status.HTTP_201_CREATED)
    return Response({
        'message': 'Erreur dans les données saisies',
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def respond_to_invitation(request, invitation_id):
    invitation = get_object_or_404(
        ProjectInvitation,
        id=invitation_id,
        invited_user=request.user,
        status='pending'
    )
    action = request.data.get('action')
    if action == 'accept':
        ProjectMember.objects.create(
            user=invitation.invited_user,
            project=invitation.project,
            role=invitation.role
        )
        invitation.status = 'accepted'
        invitation.responded_at = timezone.now()
        invitation.save()
        try:
            success, message = email_service.send_invitation_response(invitation, accepted=True)
            if success:
                logger.info(f"Invitation acceptance notification sent to {invitation.project.owner.email}")
            else:
                logger.error(f"Failed to send acceptance notification: {message}")
        except Exception as e:
            logger.error(f"Unexpected error sending acceptance notification: {e}")
        return Response({
            'message': 'Invitation acceptée avec succès',
            'project': ProjectListSerializer(invitation.project).data
        })
    elif action == 'reject':
        invitation.status = 'rejected'
        invitation.responded_at = timezone.now()
        invitation.save()
        try:
            success, message = email_service.send_invitation_response(invitation, accepted=False)
            if success:
                logger.info(f"Invitation decline notification sent to {invitation.project.owner.email}")
            else:
                logger.error(f"Failed to send decline notification: {message}")
        except Exception as e:
            logger.error(f"Unexpected error sending decline notification: {e}")
        return Response({'message': 'Invitation refusée'})
    else:
        return Response(
            {'message': 'L\'action doit être spécifiée (accept/reject)'},
            status=status.HTTP_400_BAD_REQUEST
        )
class InvitationListView(generics.ListAPIView):
    serializer_class = ProjectInvitationSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return ProjectInvitation.objects.filter(
            invited_user=self.request.user
        ).order_by('-created_at')
class ProjectMembersView(generics.ListAPIView):
    serializer_class = ProjectMemberSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        project = get_object_or_404(Project, id=project_id)
        if not ProjectMember.objects.filter(project=project, user=self.request.user).exists():
            return ProjectMember.objects.none()
        return ProjectMember.objects.filter(project=project).order_by('joined_at')
@api_view(['DELETE'])
@permission_classes([permissions.IsAuthenticated])
def remove_member(request, project_id, user_id):
    project = get_object_or_404(Project, id=project_id)
    try:
        requester_membership = ProjectMember.objects.get(project=project, user=request.user)
        if requester_membership.role not in ['owner', 'admin']:
            return Response(
                {'message': 'Vous n\'avez pas la permission de retirer des membres'},
                status=status.HTTP_403_FORBIDDEN
            )
    except ProjectMember.DoesNotExist:
        return Response(
            {'message': 'أنت لست عضواً في هذا المشروع'},
            status=status.HTTP_403_FORBIDDEN
        )
    try:
        member = ProjectMember.objects.get(project=project, user_id=user_id)
        if member.role == 'owner':
            return Response(
                {'message': 'Impossible de retirer le propriétaire du projet'},
                status=status.HTTP_400_BAD_REQUEST
            )
        member.delete()
        return Response({'message': 'Membre retiré avec succès'})
    except ProjectMember.DoesNotExist:
        return Response(
            {'message': 'Le membre n\'existe pas dans ce projet'},
            status=status.HTTP_404_NOT_FOUND
        )