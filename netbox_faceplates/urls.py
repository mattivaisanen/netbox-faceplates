from django.urls import include, path

from utilities.urls import get_model_urls

from . import (
    asset_view,
    views,  # Also registers the views get_model_urls() finds
)

urlpatterns = [
    path('assets/<str:name>', asset_view.asset, name='asset'),
    path('devices/<int:pk>/<str:face>.svg', views.FaceplateSVGView.as_view(), name='device_faceplate_svg'),
    path('devices/<int:pk>/override/<str:face>/', views.DeviceOverrideView.as_view(), name='device_override'),
    path('layouts/<int:pk>/save-as-template/', views.SaveAsTemplateView.as_view(), name='save_as_template'),
    path('device-types/<int:pk>/apply-template/<str:face>/', views.ApplyTemplateView.as_view(),
         name='apply_template'),
    path('layouts/', include(get_model_urls('netbox_faceplates', 'faceplatelayout', detail=False))),
    path('layouts/<int:pk>/', include(get_model_urls('netbox_faceplates', 'faceplatelayout'))),
]
