from django.urls import path
from . import fast_views
urlpatterns = [
    path('register/', fast_views.fast_register, name='fast_register'),
    path('login/', fast_views.fast_login, name='fast_login'),
    path('profile/', fast_views.fast_profile, name='fast_profile'),
    path('profile/update/', fast_views.fast_update_profile, name='fast_update_profile'),
    path('change-password/', fast_views.fast_change_password, name='fast_change_password'),
    path('password-reset/', fast_views.fast_password_reset, name='fast_password_reset'),
    path('password-reset/confirm/', fast_views.fast_password_reset_confirm, name='fast_password_reset_confirm'),
    path('users/search/', fast_views.fast_search_users, name='fast_search_users'),
    path('email-stats/', fast_views.email_queue_stats, name='email_queue_stats'),
]