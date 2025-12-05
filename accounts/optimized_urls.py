from django.urls import path
from . import optimized_views
urlpatterns = [
    path('login/', optimized_views.optimized_login, name='optimized_login'),
    path('register/', optimized_views.optimized_register, name='optimized_register'),
    path('profile/', optimized_views.optimized_profile, name='optimized_profile'),
    path('profile/update/', optimized_views.optimized_update_profile, name='optimized_update_profile'),
    path('logout/', optimized_views.optimized_logout, name='optimized_logout'),
    path('token/refresh/', optimized_views.optimized_token_refresh, name='optimized_token_refresh'),
    path('users/search/', optimized_views.optimized_search_users, name='optimized_search_users'),
    path('users/batch/', optimized_views.batch_get_users, name='batch_get_users'),
    path('performance/', optimized_views.auth_performance_stats, name='auth_performance_stats'),
]