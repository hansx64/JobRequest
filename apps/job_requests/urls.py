from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('departments', views.DepartmentViewSet)
router.register('categories', views.CategoryViewSet)
router.register('requests', views.JobRequestViewSet, basename='request')

urlpatterns = [
    path('settings/', views.SettingsView.as_view()),
    path('board/', views.BoardView.as_view()),
    path('board/link/', views.BoardLinkView.as_view()),
] + router.urls
