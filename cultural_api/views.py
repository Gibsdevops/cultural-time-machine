# cultural_api/views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.db.models import Q, Count
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.http import JsonResponse
import json
import logging
from datetime import datetime

from .models import CulturalItem, AIAnalysis, CulturalTimeline
from .serializers import CulturalItemSerializer, CulturalItemUploadSerializer
from .services.ai_processor import ai_processor

logger = logging.getLogger(__name__)

# Helper function
def _serialize_analysis(analysis):
    """Serialize AIAnalysis object for API responses"""
    if not analysis:
        return None
    
    return {
        'id': analysis.id,
        'status': analysis.status,
        'analysis_type': analysis.analysis_type,
        'cultural_summary': analysis.cultural_summary,
        'cultural_significance': analysis.cultural_significance,
        'historical_context': analysis.historical_context,
        'key_themes': analysis.key_themes,
        'cultural_tags': analysis.cultural_tags,
        'confidence_score': analysis.confidence_score,
        'content_preview': analysis.content_preview,
        'word_count': analysis.word_count,
        'processing_time': analysis.processing_time_seconds,
        'ai_model_used': analysis.ai_model_used,
        'started_at': analysis.started_at,
        'completed_at': analysis.completed_at,
        'error_message': analysis.error_message if analysis.status == 'failed' else None
    }


def _serialize_timeline_events(timeline_events):
    """Serialize timeline events for API responses"""
    return [
        {
            'id': event.id,
            'title': event.title,
            'description': event.description,
            'date_occurred': event.date_occurred,
            'date_period_start': event.date_period_start,
            'date_period_end': event.date_period_end,
            'date_display': event.get_date_display(),
            'location': event.location,
            'region': event.region,
            'cultural_significance': event.cultural_significance,
            'historical_impact': event.historical_impact,
            'related_themes': event.related_themes,
            'confidence_level': event.confidence_level,
            'source': event.source
        }
        for event in timeline_events
    ]


def _get_cultural_coordinates(culture_name):
    coordinates_map = {
        'Bakiga': {'lat': -1.2, 'lng': 30.0},
        'Baganda': {'lat': 0.3, 'lng': 32.5},
        'Acholi': {'lat': 3.0, 'lng': 32.5},
        'Basoga': {'lat': 0.5, 'lng': 33.5},
        'Banyankole': {'lat': -0.6, 'lng': 30.7},
        'Iteso': {'lat': 1.8, 'lng': 33.8},
        'Alur': {'lat': 2.5, 'lng': 31.0},
    }
    # Center of Uganda as a fallback
    return coordinates_map.get(culture_name, {'lat': 1.3733, 'lng': 32.2903})


# ============================================================================================================
# CULTURALITEM VIEWSET
# ============================================================================================================

class CulturalItemViewSet(viewsets.ModelViewSet):
    queryset = CulturalItem.objects.all()
    serializer_class = CulturalItemSerializer
    parser_classes = (MultiPartParser, FormParser)
    
    @method_decorator(csrf_exempt)
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)
    
    def create(self, request, *args, **kwargs):
        """Upload cultural item and optionally trigger AI processing"""
        serializer = CulturalItemUploadSerializer(data=request.data)
        
        if serializer.is_valid():
            cultural_item = serializer.save(
                uploaded_by=request.user if request.user.is_authenticated else None
            )
            
            auto_process = request.data.get('auto_process', 'false').lower() == 'true'
            
            if auto_process:
                try:
                    result = ai_processor.process_cultural_item(cultural_item)
                    if result.get('success'):
                        logger.info(f"Auto-processing completed for item {cultural_item.id}")
                    else:
                        logger.error(f"Auto-processing failed for item {cultural_item.id}: {result.get('error')}")
                except Exception as e:
                    logger.error(f"Failed to start AI processing: {str(e)}")
                    cultural_item.processing_status = 'failed'
                    cultural_item.processing_error = str(e)
                    cultural_item.save()
            else:
                cultural_item.processing_status = 'pending'
                cultural_item.save()
            
            return Response({
                'success': True,
                'item_id': str(cultural_item.id),
                'message': 'File uploaded successfully!',
                'auto_processing': auto_process,
                'item': CulturalItemSerializer(cultural_item).data
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def process(self, request, pk=None):
        """Manually trigger AI processing for a specific item"""
        cultural_item = self.get_object()
        
        if hasattr(cultural_item, 'ai_analysis'):
            analysis = cultural_item.ai_analysis
            if analysis.status == 'completed':
                return Response({
                    'message': 'Item already processed',
                    'status': 'completed',
                    'analysis': _serialize_analysis(analysis)
                }, status=status.HTTP_200_OK)
            elif analysis.status == 'processing':
                return Response({
                    'message': 'Item is currently being processed',
                    'status': 'processing',
                    'started_at': analysis.started_at
                }, status=status.HTTP_202_ACCEPTED)
        
        try:
            logger.info(f"Starting manual processing for item {cultural_item.id}")
            result = ai_processor.process_cultural_item(cultural_item)
            
            if result.get('success'):
                cultural_item.refresh_from_db()
                return Response({
                    'message': 'Processing completed successfully',
                    'status': 'completed',
                    'analysis_id': result.get('analysis_id'),
                    'analysis': _serialize_analysis(cultural_item.ai_analysis)
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'message': 'Processing failed',
                    'status': 'failed',
                    'error': result.get('error', 'Unknown error')
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            logger.error(f"Processing trigger error: {str(e)}")
            return Response({
                'message': 'Failed to start processing',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def analysis(self, request, pk=None):
        """Get AI analysis results for a specific item"""
        cultural_item = self.get_object()
        
        if not hasattr(cultural_item, 'ai_analysis'):
            return Response({
                'message': 'No analysis available for this item',
                'status': 'not_processed'
            }, status=status.HTTP_404_NOT_FOUND)
        
        analysis = cultural_item.ai_analysis
        return Response({
            'status': analysis.status,
            'analysis': _serialize_analysis(analysis),
            'processing_time': analysis.processing_time_seconds,
            'completed_at': analysis.completed_at
        }, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['get'])
    def timeline(self, request, pk=None):
        """Get timeline events for a specific item"""
        cultural_item = self.get_object()
        timeline_events = cultural_item.timeline_events.all()
        
        events_data = []
        for event in timeline_events:
            events_data.append({
                'id': event.id,
                'title': event.title,
                'description': event.description,
                'date_occurred': event.date_occurred,
                'date_period_start': event.date_period_start,
                'date_period_end': event.date_period_end,
                'location': event.location,
                'cultural_significance': event.cultural_significance,
                'confidence_level': event.confidence_level
            })
        
        return Response({
            'timeline_events': events_data,
            'total_events': len(events_data)
        }, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """Search cultural items"""
        query = request.GET.get('q', '')
        culture = request.GET.get('culture', '')
        region = request.GET.get('region', '')
        file_type = request.GET.get('file_type', '')
        
        queryset = self.get_queryset()
        
        if query:
            queryset = queryset.filter(
                Q(filename__icontains=query) |
                Q(title__icontains=query) |
                Q(description__icontains=query) |
                Q(ai_analysis__cultural_summary__icontains=query) |
                Q(ai_analysis__cultural_tags__icontains=query)
            )
        
        if culture:
            queryset = queryset.filter(culture=culture)
        
        if region:
            queryset = queryset.filter(region__icontains=region)
            
        if file_type:
            queryset = queryset.filter(file_type=file_type)
        
        serializer = self.get_serializer(queryset[:20], many=True)
        return Response({'results': serializer.data})
    
    @action(detail=False, methods=['get'])
    def analytics(self, request):
        """Get cultural analytics"""
        total_items = CulturalItem.objects.count()
        processed_items = CulturalItem.objects.filter(processing_status='completed').count()
        
        # Culture distribution
        culture_stats = list(CulturalItem.objects.values('culture').annotate(
            count=Count('culture')
        ).order_by('-count'))
        
        # Processing status
        status_stats = list(CulturalItem.objects.values('processing_status').annotate(
            count=Count('processing_status')
        ))
        
        # File type distribution
        type_stats = list(CulturalItem.objects.values('file_type').annotate(
            count=Count('file_type')
        ))
        
        # Recent analysis performance
        recent_analyses = AIAnalysis.objects.filter(
            status='completed',
            completed_at__isnull=False
        ).order_by('-completed_at')[:10]
        
        avg_processing_time = 0
        if recent_analyses:
            total_time = sum(a.processing_time_seconds or 0 for a in recent_analyses)
            avg_processing_time = total_time / len(recent_analyses)
        
        return Response({
            'total_items': total_items,
            'processed_items': processed_items,
            'processing_rate': round((processed_items / total_items * 100), 1) if total_items > 0 else 0,
            'culture_distribution': culture_stats,
            'processing_status': status_stats,
            'file_type_distribution': type_stats,
            'average_processing_time': round(avg_processing_time, 2),
            'recent_analyses_count': len(recent_analyses)
        })

# ============================================================================================================
# STANDALONE API ENDPOINTS
# ============================================================================================================

@api_view(['POST'])
def process_cultural_item(request, item_id):
    """
    Trigger AI processing for a cultural item - FIXED VERSION
    POST /api/cultural-items/{item_id}/process/
    """
    try:
        cultural_item = get_object_or_404(CulturalItem, id=item_id)
        
        if hasattr(cultural_item, 'ai_analysis'):
            analysis = cultural_item.ai_analysis
            if analysis.status == 'completed':
                return Response({
                    'message': 'Item already processed',
                    'status': 'completed',
                    'analysis': _serialize_analysis(analysis)
                }, status=status.HTTP_200_OK)
            elif analysis.status == 'processing':
                return Response({
                    'message': 'Item is currently being processed',
                    'status': 'processing',
                    'started_at': analysis.started_at
                }, status=status.HTTP_202_ACCEPTED)
        
        logger.info(f"Starting AI processing for item {item_id}")
        
        result = ai_processor.process_cultural_item(cultural_item)
        
        if result.get('success'):
            cultural_item.refresh_from_db()
            
            return Response({
                'message': result.get('message', 'Processing completed successfully'),
                'status': 'completed',
                'analysis_id': result.get('analysis_id'),
                'analysis': _serialize_analysis(cultural_item.ai_analysis) if hasattr(cultural_item, 'ai_analysis') else None
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'message': result.get('message', 'Processing failed'),
                'status': 'failed',
                'error': result.get('error', 'Unknown error')
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
    except CulturalItem.DoesNotExist:
        return Response({
            'message': 'Cultural item not found',
            'error': 'Invalid item ID'
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"Unexpected error in process_cultural_item: {str(e)}")
        return Response({
            'message': 'An unexpected error occurred',
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_analysis_status(request, item_id):
    """
    Get processing status for a cultural item
    GET /api/cultural-items/{item_id}/status/
    """
    try:
        cultural_item = get_object_or_404(CulturalItem, id=item_id)
        
        response_data = {
            'item_id': str(cultural_item.id),
            'processing_status': cultural_item.processing_status,
            'file_type': cultural_item.file_type,
            'culture': cultural_item.culture,
            'created_at': cultural_item.created_at,
            'processing_started_at': cultural_item.processing_started_at,
            'processing_completed_at': cultural_item.processing_completed_at
        }
        
        if hasattr(cultural_item, 'ai_analysis'):
            analysis = cultural_item.ai_analysis
            response_data['analysis'] = {
                'status': analysis.status,
                'analysis_type': analysis.analysis_type,
                'started_at': analysis.started_at,
                'completed_at': analysis.completed_at,
                'processing_time': analysis.processing_time_seconds,
                'confidence_score': analysis.confidence_score,
                'has_results': analysis.is_completed()
            }
            
            if analysis.status == 'completed':
                response_data['analysis']['summary'] = analysis.get_analysis_summary()
        
        return Response(response_data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error getting analysis status: {str(e)}")
        return Response({
            'error': 'Failed to get analysis status',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_full_analysis(request, item_id):
    """
    Get complete AI analysis results for a cultural item
    GET /api/cultural-items/{item_id}/analysis/
    """
    try:
        cultural_item = get_object_or_404(CulturalItem, id=item_id)
        
        if not hasattr(cultural_item, 'ai_analysis'):
            return Response({
                'message': 'No analysis available for this item',
                'status': 'not_processed'
            }, status=status.HTTP_404_NOT_FOUND)
        
        analysis = cultural_item.ai_analysis
        
        if analysis.status != 'completed':
            return Response({
                'message': f'Analysis not completed (status: {analysis.status})',
                'status': analysis.status,
                'error': analysis.error_message if analysis.status == 'failed' else None
            }, status=status.HTTP_200_OK)
        
        return Response({
            'status': 'completed',
            'item': {
                'id': str(cultural_item.id),
                'filename': cultural_item.filename,
                'title': cultural_item.title,
                'culture': cultural_item.get_culture_display(),
                'file_type': cultural_item.file_type,
                'created_at': cultural_item.created_at
            },
            'analysis': _serialize_analysis(analysis),
            'timeline_events': _serialize_timeline_events(cultural_item.timeline_events.all())
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error getting full analysis: {str(e)}")
        return Response({
            'error': 'Failed to get analysis',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_dashboard_data(request):
    """
    Get dashboard analytics and recent items
    GET /api/dashboard/
    """
    try:
        total_items = CulturalItem.objects.count()
        processed_items = AIAnalysis.objects.filter(status='completed').count()
        processing_items = AIAnalysis.objects.filter(status='processing').count()
        failed_items = AIAnalysis.objects.filter(status='failed').count()
        
        recent_items = CulturalItem.objects.select_related('ai_analysis').order_by('-created_at')[:10]
        recent_items_data = []
        
        for item in recent_items:
            item_data = {
                'id': str(item.id),
                'filename': item.filename,
                'title': item.title,
                'culture': item.get_culture_display(),
                'file_type': item.file_type,
                'processing_status': item.processing_status,
                'created_at': item.created_at,
                'has_analysis': hasattr(item, 'ai_analysis') and item.ai_analysis.status == 'completed'
            }
            
            if hasattr(item, 'ai_analysis') and item.ai_analysis.status == 'completed':
                item_data['analysis_summary'] = item.ai_analysis.get_analysis_summary()
                item_data['confidence_score'] = item.ai_analysis.confidence_score
                item_data['cultural_tags'] = item.ai_analysis.cultural_tags[:5]
            
            recent_items_data.append(item_data)
        
        culture_stats = list(CulturalItem.objects.values('culture').annotate(
            count=Count('culture')
        ).order_by('-count')[:10])
        
        return Response({
            'stats': {
                'total_items': total_items,
                'processed_items': processed_items,
                'processing_items': processing_items,
                'failed_items': failed_items,
                'processing_rate': round((processed_items / total_items * 100), 1) if total_items > 0 else 0
            },
            'recent_items': recent_items_data,
            'culture_distribution': culture_stats
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error getting dashboard data: {str(e)}")
        return Response({
            'error': 'Failed to get dashboard data',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def quick_status_check(request, item_id):
    """
    Quick status check for polling (minimal data)
    GET /api/cultural-items/{item_id}/quick-status/
    """
    try:
        cultural_item = get_object_or_404(CulturalItem, id=item_id)
        
        response_data = {
            'item_id': str(cultural_item.id),
            'processing_status': cultural_item.processing_status,
            'updated_at': cultural_item.updated_at
        }
        
        if hasattr(cultural_item, 'ai_analysis'):
            analysis = cultural_item.ai_analysis
            response_data['analysis_status'] = analysis.status
            response_data['analysis_completed'] = analysis.status == 'completed'
            
            if analysis.status == 'failed':
                response_data['error'] = analysis.error_message
        
        return Response(response_data, status=status.HTTP_200_OK)
        
    except Exception as e:
        return Response({
            'error': 'Status check failed',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def test_ai_processing(request):
    """
    Test endpoint to debug AI processing pipeline
    POST /api/test-ai-processing/
    Body: {"item_id": "uuid-here"}
    """
    try:
        item_id = request.data.get('item_id')
        if not item_id:
            return Response({
                'error': 'item_id required in request body'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        cultural_item = get_object_or_404(CulturalItem, id=item_id)
        
        logger.info(f"=== TESTING AI PROCESSING FOR ITEM {item_id} ===")
        logger.info(f"File: {cultural_item.filename}")
        logger.info(f"Type: {cultural_item.file_type}")
        logger.info(f"Culture: {cultural_item.culture}")
        logger.info(f"File path: {cultural_item.file.path}")
        
        result = ai_processor.process_cultural_item(cultural_item)
        
        cultural_item.refresh_from_db()
        
        response_data = {
            'test_completed': True,
            'item_id': str(cultural_item.id),
            'ai_processor_result': result,
            'cultural_item_status': cultural_item.processing_status,
            'has_ai_analysis': hasattr(cultural_item, 'ai_analysis'),
        }
        
        if hasattr(cultural_item, 'ai_analysis'):
            analysis = cultural_item.ai_analysis
            response_data['ai_analysis'] = {
                'id': analysis.id,
                'status': analysis.status,
                'analysis_type': analysis.analysis_type,
                'has_summary': bool(analysis.cultural_summary),
                'has_significance': bool(analysis.cultural_significance),
                'confidence_score': analysis.confidence_score,
                'tags_count': len(analysis.cultural_tags) if analysis.cultural_tags else 0,
                'completed_at': analysis.completed_at,
                'error_message': analysis.error_message
            }
        
        logger.info(f"=== TEST RESULTS: {response_data} ===")
        
        return Response(response_data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Test endpoint error: {str(e)}", exc_info=True)
        return Response({
            'error': 'Test failed',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ============================================================================================================
# UPDATED REGIONAL DATA ENDPOINT
# ============================================================================================================
@api_view(['GET'])
def get_regional_data(request):
    """
    Aggregates cultural items by culture and returns data for the regional map.
    GET /api/regional-data/
    """
    try:
        # Group items by culture and count them
        cultural_item_counts = CulturalItem.objects.values('culture').annotate(
            item_count=Count('culture')
        ).order_by('culture')

        # Get all unique cultures
        all_cultures = CulturalItem.objects.values_list('culture', flat=True).distinct()
        
        # Build a dictionary to hold the aggregated data
        regional_data = {}
        for culture in all_cultures:
            if not culture:
                continue # Skip items with no culture defined
            
            # Get the count for this culture
            item_count = next((item['item_count'] for item in cultural_item_counts if item['culture'] == culture), 0)
            
            # Get a recent item from this culture to pull data from it
            recent_item = CulturalItem.objects.filter(culture=culture).order_by('-created_at').first()

            cultural_tags = []
            if recent_item and hasattr(recent_item, 'ai_analysis') and recent_item.ai_analysis.cultural_tags:
                cultural_tags = recent_item.ai_analysis.cultural_tags[:3] # Get top 3 tags

            # Construct the data structure required by the frontend
            regional_data[culture] = {
                'name': f"{culture}",
                'itemCount': item_count,
                'coordinates': _get_cultural_coordinates(culture),
                'culturalSites': item_count, # Using item count as a proxy for cultural sites
                'primaryActivities': cultural_tags, # Using cultural tags as a proxy for activities
                'evolutionLevel': 65, # Placeholder value for now
                'culturalHotspots': [], # You can add logic here to identify hotspots
                'lastUpdated': recent_item.created_at.isoformat() if recent_item else None
            }

        return Response(regional_data, status=status.HTTP_200_OK)

    except Exception as e:
        logger.error(f"Error getting regional data: {str(e)}")
        return Response({
            'error': 'Failed to get regional data',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)