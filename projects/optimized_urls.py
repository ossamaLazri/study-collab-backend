from django.urls import path
from . import optimized_views
urlpatterns = [
    path('', optimized_views.OptimizedProjectListCreateView.as_view(), name='optimized_projects_list_create'),
    path('<int:pk>/', optimized_views.OptimizedProjectDetailView.as_view(), name='optimized_project_detail'),
    path('<int:project_id>/members/', optimized_views.optimized_project_members, name='optimized_project_members'),
    path('<int:project_id>/search-users/', optimized_views.optimized_search_users_for_project, name='optimized_search_users_for_project'),
    path('<int:project_id>/invite-by-email/', optimized_views.optimized_invite_user_by_email, name='optimized_invite_user_by_email'),
    path('<int:project_id>/batch-invite/', optimized_views.optimized_batch_invite_users, name='optimized_batch_invite_users'),
    path('performance/', optimized_views.performance_stats, name='projects_performance_stats'),
]