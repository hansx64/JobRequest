from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('users', views.UserViewSet)

urlpatterns = [
    path('auth/csrf/', views.CsrfView.as_view()),
    path('auth/login/', views.LoginView.as_view()),
    path('auth/login/transfer/', views.LoginTransferView.as_view()),
    path('auth/transfer/', views.TransferRequestView.as_view()),
    path('auth/logout/', views.LogoutView.as_view()),
    path('auth/me/', views.MeView.as_view()),
    path('auth/password/', views.ChangePasswordView.as_view()),
    path('personnel/', views.PersonnelView.as_view()),
] + router.urls
