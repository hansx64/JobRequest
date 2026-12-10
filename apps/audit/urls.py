from django.urls import path

from . import views

urlpatterns = [
    path('activity/', views.ActivityLogView.as_view()),
    path('activity/actions/', views.ActionListView.as_view()),
    path('live/', views.live),
]
