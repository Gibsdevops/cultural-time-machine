# cultural_backend/cultural_app/models.py
import uuid
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User

class CulturalItem(models.Model):
    PROCESSING_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    FILE_TYPE_CHOICES = [
        ('document', 'Document'),
        ('image', 'Image'),
        ('audio', 'Audio'),
        ('video', 'Video'),
        ('other', 'Other'),
    ]
    
    # Your original Uganda-specific cultures + additional ones
    CULTURE_CHOICES = [
        # Ugandan cultures (from your original)
        ('bakiga', 'Bakiga'),
        ('baganda', 'Baganda'),
        ('basoga', 'Basoga'),
        ('acholi', 'Acholi'),
        ('lango', 'Lango'),
        
        # Additional African cultures
        ('banyankole', 'Banyankole'),
        ('batooro', 'Batooro'),
        ('banyoro', 'Banyoro'),
        ('iteso', 'Iteso'),
        ('karamojong', 'Karamojong'),
        
        # Broader regional categories
        ('east_african', 'East African'),
        ('west_african', 'West African'),
        ('southern_african', 'Southern African'),
        ('north_african', 'North African'),
        
        # Other global cultures
        ('asian', 'Asian'),
        ('european', 'European'),
        ('american', 'American'),
        ('oceanic', 'Oceanic'),
        ('middle_eastern', 'Middle Eastern'),
        ('indigenous', 'Indigenous'),
        ('mixed', 'Mixed/Multiple'),
        ('other', 'Other'),
    ]

    # Basic Information
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Keep your original filename field + add optional title
    filename = models.CharField(max_length=255)  # Your original field
    title = models.CharField(max_length=255, blank=True)  # Optional display title
    description = models.TextField(blank=True)
    
    # Cultural Context (enhanced from your original)
    culture = models.CharField(max_length=50, choices=CULTURE_CHOICES)
    region = models.CharField(max_length=100, blank=True)  # Keep your region field
    
    # File Information (enhanced from your original)
    file = models.FileField(upload_to='cultural_items/%Y/%m/%d/')  # Updated path
    file_type = models.CharField(max_length=50, choices=FILE_TYPE_CHOICES, default='other')
    file_size = models.BigIntegerField(null=True, blank=True)
    original_filename = models.CharField(max_length=255, blank=True)

    mime_type = models.CharField(max_length=100, blank=True)  # For better file handling
    language = models.CharField(max_length=50, blank=True)   # Document language detection
    
    # Processing Status (from your original)
    processing_status = models.CharField(max_length=20, choices=PROCESSING_STATUS_CHOICES, default='pending')
    processing_started_at = models.DateTimeField(null=True, blank=True)
    processing_completed_at = models.DateTimeField(null=True, blank=True)
    processing_error = models.TextField(blank=True)
    
    # AI Analysis Results (enhanced from your original)
    transcription = models.TextField(blank=True)  # Keep your field
    visual_description = models.TextField(blank=True)  # Keep your field
    analysis_data = models.JSONField(default=dict, blank=True)  # Keep your field
    
    # User Information (from your original)
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    
    # Timestamps (from your original)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Cultural Item'
        verbose_name_plural = 'Cultural Items'
        indexes = [
            models.Index(fields=['culture', 'processing_status']),
            models.Index(fields=['file_type', 'created_at']),
        ]
    
    def __str__(self):
        display_name = self.title or self.filename or 'Untitled'
        return f"{display_name} ({self.get_culture_display()})"
    
    def get_file_extension(self):
        """Get file extension from filename"""
        if self.original_filename:
            return self.original_filename.split('.')[-1].lower()
        elif self.filename:
            return self.filename.split('.')[-1].lower()
        return self.file.name.split('.')[-1].lower() if self.file else ''
    
    def determine_file_type(self):
        """Auto-determine file type based on extension"""
        extension = self.get_file_extension()
        
        document_extensions = ['pdf', 'doc', 'docx', 'txt', 'rtf', 'odt']
        image_extensions = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'svg', 'webp']
        audio_extensions = ['mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a', 'wma']
        video_extensions = ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv', '3gp']
        
        if extension in document_extensions:
            return 'document'
        elif extension in image_extensions:
            return 'image'
        elif extension in audio_extensions:
            return 'audio'
        elif extension in video_extensions:
            return 'video'
        else:
            return 'other'
    
    def save(self, *args, **kwargs):
        """Override save to auto-determine file type and set metadata"""
        if self.file:
            # Set original filename if not set
            if not self.original_filename:
                self.original_filename = self.filename or self.file.name
            
            # Set filename from file if not set
            if not self.filename:
                self.filename = self.file.name
            
            # Set file size
            if not self.file_size:
                self.file_size = self.file.size
            
            # Auto-determine file type if not set or is 'other'
            if self.file_type == 'other':
                self.file_type = self.determine_file_type()
        
        super().save(*args, **kwargs)


class AIAnalysis(models.Model):
    """Store detailed AI analysis results for cultural items"""
    
    ANALYSIS_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    # Relationships
    cultural_item = models.OneToOneField(
        CulturalItem, 
        on_delete=models.CASCADE, 
        related_name='ai_analysis'
    )
    
    # Analysis Status
    status = models.CharField(max_length=20, choices=ANALYSIS_STATUS_CHOICES, default='pending')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    
    # Analysis Results
    analysis_type = models.CharField(max_length=50, blank=True)  # document, image, audio, video
    content_preview = models.TextField(blank=True)  # Preview of extracted content
    word_count = models.IntegerField(null=True, blank=True)  # For documents

    # In AIAnalysis - consider adding:
    extraction_method = models.CharField(max_length=50, blank=True)  # docx, pdf, etc.
    analysis_version = models.CharField(max_length=20, default='1.0')  # For prompt versioning
    
    # Cultural Analysis Results (structured fields for better querying)
    cultural_summary = models.TextField(blank=True)
    cultural_significance = models.TextField(blank=True)
    historical_context = models.TextField(blank=True)
    key_themes = models.JSONField(default=list, blank=True)  # List of themes
    cultural_tags = models.JSONField(default=list, blank=True)  # List of tags
    confidence_score = models.FloatField(null=True, blank=True)  # 0.0 to 1.0
    
    # Raw AI Response (for debugging and full context)
    raw_ai_response = models.TextField(blank=True)
    
    # Processing Metadata
    processing_time_seconds = models.FloatField(null=True, blank=True)
    ai_model_used = models.CharField(max_length=100, default='gpt-3.5-turbo', blank=True)
    api_tokens_used = models.IntegerField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'AI Analysis'
        verbose_name_plural = 'AI Analyses'

        indexes = [
            models.Index(fields=['status', 'completed_at']),
        ]
    
    def __str__(self):
        return f"Analysis for {self.cultural_item.filename} - {self.status}"
    
    def get_analysis_summary(self):
        """Get a brief summary of the analysis"""
        if self.cultural_summary:
            return self.cultural_summary[:200] + '...' if len(self.cultural_summary) > 200 else self.cultural_summary
        return "No analysis available"
    
    def is_completed(self):
        """Check if analysis is completed successfully"""
        return self.status == 'completed' and self.cultural_summary
    
    def get_processing_duration(self):
        """Calculate processing duration if available"""
        if self.started_at and self.completed_at:
            duration = self.completed_at - self.started_at
            return duration.total_seconds()
        return self.processing_time_seconds


class CulturalTimeline(models.Model):
    """Model for storing timeline events related to cultural items"""
    
    # Relationships
    cultural_item = models.ForeignKey(
        CulturalItem, 
        on_delete=models.CASCADE, 
        related_name='timeline_events'
    )
    
    # Timeline Information
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    date_occurred = models.DateField(null=True, blank=True)
    date_period_start = models.DateField(null=True, blank=True)
    date_period_end = models.DateField(null=True, blank=True)
    is_approximate = models.BooleanField(default=True)
    
    # Geographic Information (enhanced with your region concept)
    location = models.CharField(max_length=255, blank=True)
    region = models.CharField(max_length=100, blank=True)  # Link to your region field
    latitude = models.DecimalField(max_digits=10, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    
    # Cultural Context
    cultural_significance = models.TextField(blank=True)
    historical_impact = models.TextField(blank=True)
    related_themes = models.JSONField(default=list, blank=True)
    
    # Metadata
    confidence_level = models.FloatField(default=0.5)  # AI confidence in this timeline event
    source = models.CharField(max_length=100, default='ai_analysis')  # ai_analysis, user_input, etc.
    
    # Timestamps
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['date_occurred', 'date_period_start', '-created_at']
        verbose_name = 'Cultural Timeline Event'
        verbose_name_plural = 'Cultural Timeline Events'
    
    def __str__(self):
        date_str = str(self.date_occurred) if self.date_occurred else 'Unknown date'
        return f"{self.title} ({date_str})"
    
    def get_date_display(self):
        """Get human-readable date display"""
        if self.date_occurred:
            return str(self.date_occurred)
        elif self.date_period_start and self.date_period_end:
            return f"{self.date_period_start} - {self.date_period_end}"
        elif self.date_period_start:
            return f"From {self.date_period_start}"
        else:
            return "Unknown period"


# Additional model for future features
class CulturalCollection(models.Model):
    """Group related cultural items into collections"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    culture = models.CharField(max_length=50, choices=CulturalItem.CULTURE_CHOICES)
    region = models.CharField(max_length=100, blank=True)
    
    # Relationships
    items = models.ManyToManyField(CulturalItem, related_name='collections', blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Cultural Collection'
        verbose_name_plural = 'Cultural Collections'
    
    def __str__(self):
        return f"{self.name} ({self.get_culture_display()})"
    
    def get_item_count(self):
        """Get number of items in this collection"""
        return self.items.count()