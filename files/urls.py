from django.urls import path
from . import views
app_name = 'files'
urlpatterns = [
    path('projects/<int:project_id>/folders/',
         views.ProjectFileFolderListCreateView.as_view(),
         name='project-folders'),
    path('folders/<int:pk>/',
         views.FileFolderDetailView.as_view(),
         name='folder-detail'),
    path('projects/<int:project_id>/files/',
         views.ProjectFileListCreateView.as_view(),
         name='project-files'),
    path('files/<int:pk>/',
         views.ProjectFileDetailView.as_view(),
         name='file-detail'),
    path('files/<int:file_id>/download/',
         views.download_file,
         name='file-download'),
    path('projects/<int:project_id>/files/stats/',
         views.project_file_stats,
         name='project-file-stats'),
]