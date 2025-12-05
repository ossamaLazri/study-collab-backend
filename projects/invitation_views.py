from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from django.shortcuts import get_object_or_404
from accounts.models import User
from accounts.serializers import UserListSerializer
from .models import Project, ProjectMember
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def search_users_for_project(request, project_id):
    try:
        project = get_object_or_404(Project, id=project_id)
        try:
            membership = ProjectMember.objects.get(project=project, user=request.user)
            if membership.role not in ['owner', 'admin']:
                return Response(
                    {'message': 'ليس لديك صلاحية لدعوة أعضاء جدد'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except ProjectMember.DoesNotExist:
            if project.owner == request.user:
                ProjectMember.objects.get_or_create(
                    user=request.user,
                    project=project,
                    defaults={'role': 'owner'}
                )
            else:
                return Response(
                    {'message': 'أنت لست عضواً في هذا المشروع'},
                    status=status.HTTP_403_FORBIDDEN
                )
        query = request.query_params.get('q', '').strip()
        existing_member_ids = ProjectMember.objects.filter(
            project=project
        ).values_list('user_id', flat=True)
        if query:
            if '@' in query:
                exact_email_users = User.objects.filter(
                    email__iexact=query
                ).exclude(
                    Q(id__in=existing_member_ids) | Q(id=request.user.id)
                )
                partial_email_users = User.objects.filter(
                    email__icontains=query
                ).exclude(
                    Q(id__in=existing_member_ids) | Q(id=request.user.id) | Q(id__in=exact_email_users.values_list('id', flat=True))
                )
                users = list(exact_email_users) + list(partial_email_users)
            else:
                users = User.objects.filter(
                    Q(first_name__icontains=query) |
                    Q(last_name__icontains=query) |
                    Q(username__icontains=query) |
                    Q(email__icontains=query)
                ).exclude(
                    Q(id__in=existing_member_ids) | Q(id=request.user.id)
                ).order_by('first_name', 'last_name')
        else:
            users = User.objects.exclude(
                Q(id__in=existing_member_ids) | Q(id=request.user.id)
            ).order_by('-date_joined')[:10]
        if hasattr(users, 'count'):
            users = users[:15]
        else:
            users = users[:15]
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
def invite_user_by_email(request, project_id):
    try:
        project = get_object_or_404(Project, id=project_id)
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response(
                {'message': 'البريد الإلكتروني مطلوب'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            membership = ProjectMember.objects.get(project=project, user=request.user)
            if membership.role not in ['owner', 'admin']:
                return Response(
                    {'message': 'ليس لديك صلاحية لدعوة أعضاء جدد'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except ProjectMember.DoesNotExist:
            if project.owner == request.user:
                ProjectMember.objects.get_or_create(
                    user=request.user,
                    project=project,
                    defaults={'role': 'owner'}
                )
            else:
                return Response(
                    {'message': 'أنت لست عضواً في هذا المشروع'},
                    status=status.HTTP_403_FORBIDDEN
                )
        try:
            user_to_invite = User.objects.get(email__iexact=email)
            if ProjectMember.objects.filter(project=project, user=user_to_invite).exists():
                return Response(
                    {'message': 'هذا المستخدم عضو في المشروع بالفعل'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            ProjectMember.objects.create(
                user=user_to_invite,
                project=project,
                role='member'
            )
            return Response({
                'message': f'تم إضافة {user_to_invite.get_full_name()} إلى المشروع بنجاح',
                'user': UserListSerializer(user_to_invite).data
            })
        except User.DoesNotExist:
            return Response(
                {'message': f'لم يتم العثور على مستخدم بالبريد الإلكتروني {email}'},
                status=status.HTTP_404_NOT_FOUND
            )
    except Exception as e:
        return Response(
            {'message': f'خطأ في الدعوة: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )