from django.urls import include, path

from utilities.urls import get_model_urls

from . import (
    assets,
    views,  # Also registers the views get_model_urls() finds
)

urlpatterns = [
    path('assets/<str:name>', assets.asset, name='asset'),
    path('devices/<int:pk>/<str:face>.svg', views.FaceplateSVGView.as_view(), name='device_faceplate_svg'),
    path('devices/<int:pk>/override/<str:face>/', views.DeviceOverrideView.as_view(), name='device_override'),
    path('layouts/', include(get_model_urls('netbox_faceplates', 'faceplatelayout', detail=False))),
    path('layouts/<int:pk>/', include(get_model_urls('netbox_faceplates', 'faceplatelayout'))),
]
