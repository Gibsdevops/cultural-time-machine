from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'cultural-items', views.CulturalItemViewSet)

urlpatterns = [
    # REST framework router URLs
    path('api/', include(router.urls)),
    
    # AI Processing endpoints
    path('api/cultural-items/<uuid:item_id>/process/', views.process_cultural_item, name='process-cultural-item'),
    path('api/cultural-items/<uuid:item_id>/status/', views.get_analysis_status, name='get-analysis-status'),
    path('api/cultural-items/<uuid:item_id>/analysis/', views.get_full_analysis, name='get-full-analysis'),
    path('api/cultural-items/<uuid:item_id>/quick-status/', views.quick_status_check, name='quick-status-check'),
    
    # Dashboard and analytics
    path('api/dashboard/', views.get_dashboard_data, name='dashboard-data'),

    # 🗺️ NEW: Regional data endpoint
    path('api/regional-data/', views.get_regional_data, name='regional-data'),
]