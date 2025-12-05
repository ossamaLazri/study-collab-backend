from django.urls import path
from . import fast_views
urlpatterns = [
    path('', fast_views.FastProjectListCreateView.as_view(), name='fast_projects_list_create'),
    path('<int:pk>/', fast_views.FastProjectDetailView.as_view(), name='fast_project_detail'),
    path('<int:project_id>/members/', fast_views.fast_project_members, name='fast_project_members'),
    path('<int:project_id>/members/<int:user_id>/remove/', fast_views.fast_remove_member, name='fast_remove_member'),
    path('<int:project_id>/search-users/', fast_views.fast_search_users_for_project, name='fast_search_users_for_project'),
    path('<int:project_id>/invite-by-email/', fast_views.fast_invite_user_by_email, name='fast_invite_user_by_email'),
    path('invitations/', fast_views.fast_project_invitations, name='fast_project_invitations'),
    path('invitations/<int:invitation_id>/respond/', fast_views.fast_respond_to_invitation, name='fast_respond_to_invitation'),
    path('performance/', fast_views.project_performance_stats, name='fast_project_performance_stats'),
]