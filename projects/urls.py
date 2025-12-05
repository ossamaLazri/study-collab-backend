from django.urls import path
from .views import (
    ProjectListCreateView,
    ProjectDetailView,
    send_invitation,
    respond_to_invitation,
    InvitationListView,
    ProjectMembersView,
    remove_member
)
from .invitation_views import search_users_for_project, invite_user_by_email
urlpatterns = [
    path('', ProjectListCreateView.as_view(), name='project_list_create'),
    path('<int:pk>/', ProjectDetailView.as_view(), name='project_detail'),
    path('<int:project_id>/invite/', send_invitation, name='send_invitation'),
    path('<int:project_id>/search-users/', search_users_for_project, name='search_users_for_project'),
    path('<int:project_id>/invite-by-email/', invite_user_by_email, name='invite_user_by_email'),
    path('<int:project_id>/members/', ProjectMembersView.as_view(), name='project_members'),
    path('<int:project_id>/members/<int:user_id>/remove/', remove_member, name='remove_member'),
    path('invitations/', InvitationListView.as_view(), name='invitation_list'),
    path('invitations/<int:invitation_id>/respond/', respond_to_invitation, name='respond_invitation'),
]