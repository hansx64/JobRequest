from django.urls import include, path

urlpatterns = [
    path('api/', include('apps.accounts.urls')),
    path('api/', include('apps.job_requests.urls')),
]
