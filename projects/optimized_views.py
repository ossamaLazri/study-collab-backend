from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q, Prefetch, Count, F
from django.shortcuts import get_object_or_404
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from django.core.paginator import Paginator
import hashlib
import json
from accounts.models import User
from accounts.serializers import UserListSerializer
from .models import Project, ProjectMember, ProjectInvitation
from .serializers import ProjectSerializer, ProjectMemberSerializer
class CacheManager:
    @staticmethod
    def get_cache_key(prefix, *args):
        key_data = f"{prefix}:{':'.join(map(str, args))}"
        return hashlib.md5(key_data.encode()).hexdigest()[:16]
    @staticmethod
    def invalidate_pattern(pattern):
        cache.clear()
    @staticmethod
    def get_or_set_cache(key, callable_func, timeout=300):
        result = cache.get(key)
        if result is None:
            result = callable_func()
            cache.set(key, result, timeout)
        return result
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def optimized_search_users_for_project(request, project_id):
    try:
        cache_key = CacheManager.get_cache_key('project_access', project_id, request.user.id)
        def check_project_access():
            project = get_object_or_404(Project, id=project_id)
            membership = ProjectMember.objects.filter(
                project=project,
                user=request.user,
                role__in=['owner', 'admin']
            ).first()
            if not membership and project.owner != request.user:
                return None
            if project.owner == request.user and not membership:
                ProjectMember.objects.get_or_create(
                    user=request.user,
                    project=project,
                    defaults={'role': 'owner'}
                )
            return project
        project = CacheManager.get_or_set_cache(cache_key, check_project_access, 600)
        if not project:
            return Response(
                {'message': 'ليس لديك صلاحية لدعوة أعضاء جدد'},
                status=status.HTTP_403_FORBIDDEN
            )
        query = request.query_params.get('q', '').strip()
        members_cache_key = CacheManager.get_cache_key('project_members', project_id)
        def get_existing_member_ids():
            return list(ProjectMember.objects.filter(
                project_id=project_id
            ).values_list('user_id', flat=True))
        existing_member_ids = CacheManager.get_or_set_cache(
            members_cache_key, get_existing_member_ids, 300
        )
        if not query:
            recent_cache_key = CacheManager.get_cache_key('recent_users', project_id)
            def get_recent_users():
                return list(User.objects.exclude(
                    Q(id__in=existing_member_ids) | Q(id=request.user.id)
                ).select_related().order_by('-date_joined')[:10])
            users = CacheManager.get_or_set_cache(recent_cache_key, get_recent_users, 180)
        else:
            search_cache_key = CacheManager.get_cache_key('user_search', query, project_id)
            def perform_search():
                base_exclude = Q(id__in=existing_member_ids) | Q(id=request.user.id)
                if '@' in query:
                    exact_users = list(User.objects.filter(
                        email__iexact=query
                    ).exclude(base_exclude).select_related()[:5])
                    if len(exact_users) < 5:
                        partial_users = list(User.objects.filter(
                            email__icontains=query
                        ).exclude(
                            base_exclude | Q(id__in=[u.id for u in exact_users])
                        ).select_related()[:10])
                        return exact_users + partial_users
                    return exact_users
                else:
                    return list(User.objects.filter(
                        Q(first_name__icontains=query) |
                        Q(last_name__icontains=query) |
                        Q(username__icontains=query)
                    ).exclude(base_exclude).select_related()
                    .order_by('first_name', 'last_name')[:15])
            users = CacheManager.get_or_set_cache(search_cache_key, perform_search, 120)
        serializer = UserListSerializer(users, many=True)
        return Response({
            'users': serializer.data,
            'query': query,
            'total_found': len(users),
            'message': f'تم العثور على {len(users)} مستخدم' if len(users) > 0 else 'لم يتم العثور على مستخدمين'
        })
    except Exception as e:
        return Response(
            {'message': f'خطأ في البحث: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def optimized_invite_user_by_email(request, project_id):
    try:
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response(
                {'message': 'البريد الإلكتروني مطلوب'},
                status=status.HTTP_400_BAD_REQUEST
            )
        project = get_object_or_404(
            Project.objects.select_related('owner'),
            id=project_id
        )
        if project.owner != request.user:
            membership = ProjectMember.objects.filter(
                project=project,
                user=request.user,
                role__in=['owner', 'admin']
            ).first()
            if not membership:
                return Response(
                    {'message': 'ليس لديك صلاحية لدعوة أعضاء جدد'},
                    status=status.HTTP_403_FORBIDDEN
                )
        else:
            ProjectMember.objects.get_or_create(
                user=request.user,
                project=project,
                defaults={'role': 'owner'}
            )
        user_to_invite = User.objects.filter(email__iexact=email).first()
        if not user_to_invite:
            return Response(
                {'message': f'لم يتم العثور على مستخدم بالبريد الإلكتروني {email}'},
                status=status.HTTP_404_NOT_FOUND
            )
        existing_membership = ProjectMember.objects.filter(
            project=project,
            user=user_to_invite
        ).exists()
        if existing_membership:
            return Response(
                {'message': 'هذا المستخدم عضو في المشروع بالفعل'},
                status=status.HTTP_400_BAD_REQUEST
            )
        with transaction.atomic():
            membership = ProjectMember.objects.create(
                user=user_to_invite,
                project=project,
                role='member'
            )
            CacheManager.invalidate_pattern(f'project_members_{project_id}')
            CacheManager.invalidate_pattern(f'user_search_*_{project_id}')
        return Response({
            'message': f'تم إضافة {user_to_invite.get_full_name()} إلى المشروع بنجاح',
            'user': UserListSerializer(user_to_invite).data
        })
    except Exception as e:
        return Response(
            {'message': f'خطأ في الدعوة: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
class OptimizedProjectListCreateView(generics.ListCreateAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cache_key = CacheManager.get_cache_key('user_projects', self.request.user.id)
        def get_user_projects():
            return Project.objects.filter(
                Q(owner=self.request.user) | Q(members=self.request.user)
            ).select_related('owner').prefetch_related(
                'members',
                Prefetch(
                    'projectmember_set',
                    queryset=ProjectMember.objects.select_related('user'),
                    to_attr='cached_members'
                )
            ).annotate(
                member_count=Count('members')
            ).distinct().order_by('-created_at')
        return CacheManager.get_or_set_cache(cache_key, get_user_projects, 300)
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = request.query_params.get('page', 1)
        paginator = Paginator(queryset, 20)
        try:
            projects = paginator.page(page)
        except:
            projects = paginator.page(1)
        serializer = self.get_serializer(projects.object_list, many=True)
        return Response({
            'results': serializer.data,
            'count': paginator.count,
            'num_pages': paginator.num_pages,
            'current_page': int(page),
            'has_next': projects.has_next(),
            'has_previous': projects.has_previous()
        })
    def perform_create(self, serializer):
        project = serializer.save(owner=self.request.user)
        ProjectMember.objects.create(
            user=self.request.user,
            project=project,
            role='owner'
        )
        cache_key = CacheManager.get_cache_key('user_projects', self.request.user.id)
        cache.delete(cache_key)
class OptimizedProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Project.objects.select_related('owner').prefetch_related(
            'members',
            'projectmember_set__user',
            'tasks',
            'invitations__invited_user'
        )
    def get_object(self):
        project_id = self.kwargs.get('pk')
        cache_key = CacheManager.get_cache_key('project_detail', project_id, self.request.user.id)
        def get_project_detail():
            project = get_object_or_404(self.get_queryset(), pk=project_id)
            if (project.owner != self.request.user and
                not project.members.filter(id=self.request.user.id).exists()):
                return None
            return project
        project = CacheManager.get_or_set_cache(cache_key, get_project_detail, 600)
        if not project:
            raise PermissionError("You don't have access to this project")
        return project
    def perform_update(self, serializer):
        serializer.save()
        project_id = self.kwargs.get('pk')
        cache.delete(CacheManager.get_cache_key('project_detail', project_id, self.request.user.id))
        cache.delete(CacheManager.get_cache_key('user_projects', self.request.user.id))
    def perform_destroy(self, instance):
        project_id = instance.id
        CacheManager.invalidate_pattern(f'project_{project_id}')
        CacheManager.invalidate_pattern(f'user_projects_')
        instance.delete()
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def optimized_project_members(request, project_id):
    try:
        cache_key = CacheManager.get_cache_key('project_members_detail', project_id)
        def get_members_data():
            project = get_object_or_404(Project, id=project_id)
            if (project.owner != request.user and
                not project.members.filter(id=request.user.id).exists()):
                return None
            members = ProjectMember.objects.filter(
                project=project
            ).select_related('user').order_by('joined_at')
            return ProjectMemberSerializer(members, many=True).data
        members_data = CacheManager.get_or_set_cache(cache_key, get_members_data, 300)
        if members_data is None:
            return Response(
                {'message': 'أنت لست عضواً في هذا المشروع'},
                status=status.HTTP_403_FORBIDDEN
            )
        return Response(members_data)
    except Exception as e:
        return Response(
            {'message': f'خطأ في جلب الأعضاء: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def optimized_batch_invite_users(request, project_id):
    try:
        project = get_object_or_404(Project.objects.select_related('owner'), id=project_id)
        invitations = request.data.get('invitations', [])
        if not invitations:
            return Response(
                {'message': 'لا توجد دعوات للإرسال'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if project.owner != request.user:
            if not ProjectMember.objects.filter(
                project=project,
                user=request.user,
                role__in=['owner', 'admin']
            ).exists():
                return Response(
                    {'message': 'ليس لديك صلاحية لدعوة أعضاء جدد'},
                    status=status.HTTP_403_FORBIDDEN
                )
        emails = [inv.get('email', '').strip().lower() for inv in invitations]
        users_by_email = {
            user.email.lower(): user
            for user in User.objects.filter(email__in=emails)
        }
        existing_member_ids = set(
            ProjectMember.objects.filter(project=project)
            .values_list('user_id', flat=True)
        )
        new_memberships = []
        results = []
        for invitation in invitations:
            email = invitation.get('email', '').strip().lower()
            user = users_by_email.get(email)
            if not user:
                results.append({
                    'email': email,
                    'success': False,
                    'message': 'المستخدم غير موجود'
                })
                continue
            if user.id in existing_member_ids:
                results.append({
                    'email': email,
                    'success': False,
                    'message': 'المستخدم عضو بالفعل'
                })
                continue
            new_memberships.append(ProjectMember(
                user=user,
                project=project,
                role=invitation.get('role', 'member')
            ))
            results.append({
                'email': email,
                'success': True,
                'message': f'تم إضافة {user.get_full_name()}'
            })
        if new_memberships:
            with transaction.atomic():
                ProjectMember.objects.bulk_create(new_memberships)
                CacheManager.invalidate_pattern(f'project_members_{project_id}')
        return Response({
            'results': results,
            'total_invited': len(new_memberships),
            'total_failed': len([r for r in results if not r['success']])
        })
    except Exception as e:
        return Response(
            {'message': f'خطأ في الدعوة المتعددة: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def performance_stats(request):
    try:
        from django.db import connection
        stats = {
            'db_queries': len(connection.queries),
            'cache_info': {
                'backend': cache.__class__.__name__,
            },
            'user_projects_count': Project.objects.filter(
                Q(owner=request.user) | Q(members=request.user)
            ).distinct().count(),
            'timestamp': timezone.now().isoformat()
        }
        return Response(stats)
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )