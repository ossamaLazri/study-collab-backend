from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db.models import Q, Prefetch
from django.db import transaction
from django.utils import timezone
from django.conf import settings
import time
import logging
from accounts.models import User
from accounts.serializers import UserListSerializer
from .models import Project, ProjectMember, ProjectInvitation
from .serializers import (
    ProjectSerializer,
    ProjectMemberSerializer,
    ProjectInvitationSerializer
)
from utils.async_email_service import async_email_service
logger = logging.getLogger(__name__)
class FastProjectListCreateView(generics.ListCreateAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Project.objects.filter(
            Q(owner=self.request.user) | Q(members=self.request.user)
        ).select_related('owner').prefetch_related(
            'members',
            Prefetch('projectmember_set',
                    queryset=ProjectMember.objects.select_related('user'))
        ).distinct().order_by('-created_at')
    def list(self, request, *args, **kwargs):
        start_time = time.time()
        try:
            queryset = self.get_queryset()
            serializer = self.get_serializer(queryset, many=True)
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'results': serializer.data,
                'count': len(serializer.data),
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            })
        except Exception as e:
            processing_time = (time.time() - start_time) * 1000
            logger.error(f"❌ Project list error: {e}")
            return Response({
                'message': f'Erreur lors de la récupération des projets: {str(e)}',
                'performance': {
                    'response_time_ms': round(processing_time, 2),
                    'error': True
                }
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    def create(self, request, *args, **kwargs):
        start_time = time.time()
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                project = serializer.save(owner=request.user)
                ProjectMember.objects.create(
                    user=request.user,
                    project=project,
                    role='owner'
                )
                processing_time = (time.time() - start_time) * 1000
                return Response({
                    'message': 'Projet créé avec succès',
                    'project': ProjectSerializer(project).data,
                    'performance': {
                        'response_time_ms': round(processing_time, 2)
                    }
                }, status=status.HTTP_201_CREATED)
            else:
                return Response({
                    'message': 'Données invalides',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            processing_time = (time.time() - start_time) * 1000
            logger.error(f"❌ Project creation error: {e}")
            return Response({
                'message': f'Erreur lors de la création du projet: {str(e)}',
                'performance': {
                    'response_time_ms': round(processing_time, 2),
                    'error': True
                }
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
class FastProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Project.objects.select_related('owner').prefetch_related(
            'members',
            'projectmember_set__user'
        )
    def get_object(self):
        project = get_object_or_404(self.get_queryset(), pk=self.kwargs['pk'])
        if (project.owner != self.request.user and
            not project.members.filter(id=self.request.user.id).exists()):
            raise PermissionError("Vous n'avez pas accès à ce projet")
        return project
    def retrieve(self, request, *args, **kwargs):
        start_time = time.time()
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'project': serializer.data,
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            })
        except PermissionError as e:
            return Response({
                'message': str(e)
            }, status=status.HTTP_403_FORBIDDEN)
        except Exception as e:
            processing_time = (time.time() - start_time) * 1000
            logger.error(f"❌ Project retrieve error: {e}")
            return Response({
                'message': f'Erreur lors de la récupération du projet: {str(e)}',
                'performance': {
                    'response_time_ms': round(processing_time, 2),
                    'error': True
                }
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fast_search_users_for_project(request, project_id):
    start_time = time.time()
    try:
        project = get_object_or_404(Project.objects.select_related('owner'), id=project_id)
        if (project.owner != request.user and
            not ProjectMember.objects.filter(
                project=project,
                user=request.user,
                role__in=['owner', 'admin']
            ).exists()):
            return Response({
                'message': 'Vous n\'avez pas la permission d\'inviter des utilisateurs'
            }, status=status.HTTP_403_FORBIDDEN)
        if project.owner == request.user:
            ProjectMember.objects.get_or_create(
                user=request.user,
                project=project,
                defaults={'role': 'owner'}
            )
        query = request.query_params.get('q', '').strip()
        if not query or len(query) < 2:
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'users': [],
                'message': 'Veuillez saisir au moins 2 caractères',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            })
        existing_member_ids = list(
            ProjectMember.objects.filter(project=project)
            .values_list('user_id', flat=True)
        )
        base_exclude = Q(id__in=existing_member_ids) | Q(id=request.user.id)
        if '@' in query:
            users = User.objects.filter(
                email__icontains=query
            ).exclude(base_exclude).only(
                'id', 'email', 'first_name', 'last_name', 'avatar'
            ).order_by('email')[:15]
        else:
            users = User.objects.filter(
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query) |
                Q(username__icontains=query)
            ).exclude(base_exclude).only(
                'id', 'email', 'first_name', 'last_name', 'avatar'
            ).order_by('first_name', 'last_name')[:15]
        serializer = UserListSerializer(users, many=True)
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'users': serializer.data,
            'query': query,
            'total_found': len(serializer.data),
            'performance': {
                'response_time_ms': round(processing_time, 2)
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ User search error: {e}")
        return Response({
            'message': f'Erreur lors de la recherche: {str(e)}',
            'users': [],
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def fast_invite_user_by_email(request, project_id):
    start_time = time.time()
    try:
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response({
                'message': 'Email requis'
            }, status=status.HTTP_400_BAD_REQUEST)
        project = get_object_or_404(Project.objects.select_related('owner'), id=project_id)
        if (project.owner != request.user and
            not ProjectMember.objects.filter(
                project=project,
                user=request.user,
                role__in=['owner', 'admin']
            ).exists()):
            return Response({
                'message': 'Vous n\'avez pas la permission d\'inviter des utilisateurs'
            }, status=status.HTTP_403_FORBIDDEN)
        if project.owner == request.user:
            ProjectMember.objects.get_or_create(
                user=request.user,
                project=project,
                defaults={'role': 'owner'}
            )
        user_to_invite = User.objects.filter(email__iexact=email).first()
        if not user_to_invite:
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'message': f'Utilisateur avec l\'email {email} non trouvé',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            }, status=status.HTTP_404_NOT_FOUND)
        if ProjectMember.objects.filter(project=project, user=user_to_invite).exists():
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'message': 'Cet utilisateur est déjà membre du projet',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            membership = ProjectMember.objects.create(
                user=user_to_invite,
                project=project,
                role='member'
            )
            invitation = ProjectInvitation.objects.create(
                project=project,
                invited_by=request.user,
                invited_user=user_to_invite,
                email=user_to_invite.email,
                status='accepted'
            )
        try:
            success, message = async_email_service.send_project_invitation(invitation)
            if success:
                logger.info(f"📧 Project invitation email queued for {user_to_invite.email}")
            else:
                logger.warning(f"⚠️ Invitation email queue failed: {message}")
        except Exception as e:
            logger.error(f"❌ Invitation email queue error: {e}")
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'message': f'{user_to_invite.get_full_name()} a été ajouté au projet. Un email de notification sera envoyé.',
            'user': UserListSerializer(user_to_invite).data,
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'email_queued': True
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Invitation error: {e}")
        return Response({
            'message': f'Erreur lors de l\'invitation: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fast_project_invitations(request):
    start_time = time.time()
    try:
        invitations = ProjectInvitation.objects.filter(
            Q(invited_user=request.user) | Q(email__iexact=request.user.email),
            status='pending'
        ).select_related(
            'project__owner',
            'invited_by'
        ).order_by('-created_at')
        serializer = ProjectInvitationSerializer(invitations, many=True)
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'invitations': serializer.data,
            'count': len(serializer.data),
            'performance': {
                'response_time_ms': round(processing_time, 2)
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Invitations list error: {e}")
        return Response({
            'message': f'Erreur lors de la récupération des invitations: {str(e)}',
            'invitations': [],
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def fast_respond_to_invitation(request, invitation_id):
    start_time = time.time()
    try:
        action = request.data.get('action', '').lower()
        if action not in ['accept', 'reject']:
            return Response({
                'message': 'Action invalide. Utilisez "accept" ou "reject".'
            }, status=status.HTTP_400_BAD_REQUEST)
        invitation = get_object_or_404(
            ProjectInvitation.objects.select_related('project__owner', 'invited_by'),
            id=invitation_id,
            Q(invited_user=request.user) | Q(email__iexact=request.user.email)
        )
        if invitation.status != 'pending':
            processing_time = (time.time() - start_time) * 1000
            return Response({
                'message': 'Cette invitation a déjà été traitée',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            if action == 'accept':
                ProjectMember.objects.get_or_create(
                    user=request.user,
                    project=invitation.project,
                    defaults={'role': 'member'}
                )
                invitation.status = 'accepted'
                message = f'Vous avez rejoint le projet "{invitation.project.name}"'
            else:
                invitation.status = 'rejected'
                message = f'Vous avez refusé l\'invitation pour "{invitation.project.name}"'
            invitation.responded_at = timezone.now()
            invitation.save(update_fields=['status', 'responded_at'])
        try:
            accepted = (action == 'accept')
            success, email_message = async_email_service.send_invitation_response(
                invitation, accepted=accepted
            )
            if success:
                logger.info(f"📧 Invitation response notification queued")
            else:
                logger.warning(f"⚠️ Response notification queue failed: {email_message}")
        except Exception as e:
            logger.error(f"❌ Response notification queue error: {e}")
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'message': message,
            'invitation': ProjectInvitationSerializer(invitation).data,
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'email_queued': True
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Invitation response error: {e}")
        return Response({
            'message': f'Erreur lors de la réponse à l\'invitation: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fast_project_members(request, project_id):
    start_time = time.time()
    try:
        project = get_object_or_404(Project, id=project_id)
        if (project.owner != request.user and
            not project.members.filter(id=request.user.id).exists()):
            return Response({
                'message': 'Vous n\'êtes pas membre de ce projet'
            }, status=status.HTTP_403_FORBIDDEN)
        members = ProjectMember.objects.filter(
            project=project
        ).select_related('user').order_by('joined_at')
        serializer = ProjectMemberSerializer(members, many=True)
        processing_time = (time.time() - start_time) * 1000
        return Response({
            'members': serializer.data,
            'count': len(serializer.data),
            'performance': {
                'response_time_ms': round(processing_time, 2)
            }
        })
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Project members error: {e}")
        return Response({
            'message': f'Erreur lors de la récupération des membres: {str(e)}',
            'members': [],
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def fast_remove_member(request, project_id, user_id):
    start_time = time.time()
    try:
        project = get_object_or_404(Project, id=project_id)
        if (project.owner != request.user and
            not ProjectMember.objects.filter(
                project=project,
                user=request.user,
                role__in=['owner', 'admin']
            ).exists()):
            return Response({
                'message': 'Vous n\'avez pas la permission de retirer des membres'
            }, status=status.HTTP_403_FORBIDDEN)
        if project.owner_id == int(user_id):
            return Response({
                'message': 'Impossible de retirer le propriétaire du projet'
            }, status=status.HTTP_400_BAD_REQUEST)
        removed_count = ProjectMember.objects.filter(
            project=project,
            user_id=user_id
        ).delete()[0]
        processing_time = (time.time() - start_time) * 1000
        if removed_count > 0:
            return Response({
                'message': 'Membre retiré avec succès',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            })
        else:
            return Response({
                'message': 'Membre non trouvé dans ce projet',
                'performance': {
                    'response_time_ms': round(processing_time, 2)
                }
            }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(f"❌ Remove member error: {e}")
        return Response({
            'message': f'Erreur lors de la suppression du membre: {str(e)}',
            'performance': {
                'response_time_ms': round(processing_time, 2),
                'error': True
            }
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def project_performance_stats(request):
    try:
        from django.db import connection
        email_stats = async_email_service.get_queue_stats()
        stats = {
            'db_queries': len(connection.queries),
            'email_queue': email_stats,
            'user_projects_count': Project.objects.filter(
                Q(owner=request.user) | Q(members=request.user)
            ).distinct().count(),
            'timestamp': timezone.now().isoformat()
        }
        return Response(stats)
    except Exception as e:
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)