from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('departments', views.DepartmentViewSet)
router.register('categories', views.CategoryViewSet)
router.register('requests', views.JobRequestViewSet, basename='request')

urlpatterns = router.urls
