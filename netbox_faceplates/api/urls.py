from netbox.api.routers import NetBoxRouter

from . import views

router = NetBoxRouter()
router.register('layouts', views.FaceplateLayoutViewSet)

urlpatterns = router.urls
