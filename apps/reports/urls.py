from django.urls import path

from . import views

urlpatterns = [
    path('dashboard/', views.DashboardView.as_view()),
    path('nav-counts/', views.NavCountsView.as_view()),
    path('reports/', views.ReportView.as_view()),
    path('reports/document/', views.ReportDocumentView.as_view()),
    path('reports/export/', views.ReportExportView.as_view()),
    path('reports/accomplishment/', views.AccomplishmentView.as_view()),
]
