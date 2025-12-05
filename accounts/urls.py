from django.urls import path
from .views import (
    register,
    login,
    logout,
    UserProfileView,
    UserSearchView,
    request_password_reset,
    reset_password,
    change_password,
    validate_reset_token
)
urlpatterns = [
    path('register/', register, name='user_register'),
    path('login/', login, name='user_login'),
    path('logout/', logout, name='user_logout'),
    path('profile/', UserProfileView.as_view(), name='user_profile'),
    path('users/search/', UserSearchView.as_view(), name='user_search'),
    path('password-reset/', request_password_reset, name='request_password_reset'),
    path('password-reset/confirm/', reset_password, name='reset_password'),
    path('password-reset/validate/', validate_reset_token, name='validate_reset_token'),
    path('change-password/', change_password, name='change_password'),
]