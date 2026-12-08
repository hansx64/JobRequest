from django.urls import path

from . import views

urlpatterns = [path('sync-logs/', views.SyncLogView.as_view())]
