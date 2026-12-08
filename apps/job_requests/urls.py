from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('departments', views.DepartmentViewSet)
router.register('categories', views.CategoryViewSet)
router.register('requests', views.JobRequestViewSet, basename='request')

urlpatterns = [
    path('attachments/<int:pk>/download/', views.AttachmentDownloadView.as_view()),
    path('settings/', views.SettingsView.as_view()),
] + router.urls
