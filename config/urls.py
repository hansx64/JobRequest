from django.urls import include, path

urlpatterns = [
    path('api/', include('apps.accounts.urls')),
    path('api/', include('apps.job_requests.urls')),
    path('api/', include('apps.reports.urls')),
    path('api/', include('apps.audit.urls')),
    path('api/', include('apps.sync.urls')),
]
