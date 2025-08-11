# cultural_api/admin.py
from django.contrib import admin
from .models import CulturalItem

@admin.register(CulturalItem)
class CulturalItemAdmin(admin.ModelAdmin):
    list_display = ['filename', 'culture', 'region', 'file_type', 'processing_status', 'created_at']
    list_filter = ['culture', 'file_type', 'processing_status', 'created_at']
    search_fields = ['filename', 'transcription', 'visual_description']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('filename', 'file', 'file_type')
        }),
        ('Cultural Context', {
            'fields': ('culture', 'region')
        }),
        ('Processing', {
            'fields': ('processing_status',)
        }),
        ('AI Analysis', {
            'fields': ('transcription', 'visual_description', 'analysis_data'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('id', 'created_at', 'updated_at', 'uploaded_by'),
            'classes': ('collapse',)
        })
    )