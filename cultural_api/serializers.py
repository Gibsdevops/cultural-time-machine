# cultural_api/serializers.py
from rest_framework import serializers
from .models import CulturalItem

class CulturalItemSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    
    class Meta:
        model = CulturalItem
        fields = [
            'id', 'filename', 'file', 'file_url', 'file_type',
            'culture', 'region', 'processing_status',
            'transcription', 'visual_description', 'analysis_data',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'processing_status', 'transcription', 'visual_description',
            'analysis_data', 'created_at', 'updated_at'
        ]
    
    def get_file_url(self, obj):
        if obj.file:
            return obj.file.url
        return None

class CulturalItemUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = CulturalItem
        fields = ['file', 'culture', 'region']