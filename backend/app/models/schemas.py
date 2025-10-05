"""Pydantic schemas for API requests and responses"""
from pydantic import BaseModel, HttpUrl, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum


class VideoStatus(str, Enum):
    """Video processing status"""
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class CollectionStatus(str, Enum):
    """Collection processing status"""
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class CollectionVideoStatus(str, Enum):
    """Collection video status"""
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


# Video models
class AddVideoRequest(BaseModel):
    """Request to add a new video"""
    url: HttpUrl


class SubtitleSegment(BaseModel):
    """Subtitle segment from client"""
    text: str
    start: float
    duration: float


class ClientVideoUploadRequest(BaseModel):
    """Request to upload video data from client (with pre-extracted subtitles)"""
    video_id: str = Field(..., min_length=11, max_length=11)
    title: str
    thumbnail: str
    author: str
    duration: int
    subtitles: List[SubtitleSegment] = Field(default_factory=list)


class VideoResponse(BaseModel):
    """Video information response"""
    id: str
    video_id: str
    title: str
    thumbnail: str
    duration: int
    status: VideoStatus
    processing_step: Optional[str] = None  # Current processing step
    processing_progress: Optional[int] = 0  # 0-100
    error_message: Optional[str] = None
    created_at: datetime
    processed_at: Optional[datetime] = None


class VideoListResponse(BaseModel):
    """Paginated video list response"""
    videos: List[VideoResponse]
    total: int
    page: int
    per_page: int


class VideoDetailResponse(VideoResponse):
    """Detailed video information"""
    description: Optional[str] = None
    channel_name: Optional[str] = None
    transcripts_count: int = 0


# Chat models
class ChatRequest(BaseModel):
    """Chat request"""
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None


class VideoSource(BaseModel):
    """Video source reference in chat response"""
    video_id: str
    title: str
    thumbnail: str
    timestamp: float
    relevance_score: float
    text_snippet: str


class Message(BaseModel):
    """Chat message"""
    id: str
    role: str  # "user" or "assistant"
    content: str
    sources: Optional[List[VideoSource]] = None
    created_at: datetime


class ConversationResponse(BaseModel):
    """Conversation with messages"""
    id: str
    messages: List[Message]
    created_at: datetime
    updated_at: datetime


# Collection models
class CollectionSearchRequest(BaseModel):
    """Request to search for videos"""
    keywords: List[str] = Field(..., min_items=1, max_items=10)
    videos_per_keyword: int = Field(default=50, ge=10, le=50)
    min_duration: int = Field(default=300, ge=60)  # 5 minutes minimum
    max_duration: int = Field(default=3600, le=7200)  # 60 minutes default, 2 hours max
    order: str = Field(default="relevance")  # relevance, viewCount, rating
    require_captions: bool = Field(default=True)


class SearchedVideoInfo(BaseModel):
    """Searched video information"""
    video_id: str
    title: str
    duration: int
    view_count: int
    has_captions: bool
    thumbnail: str
    channel: str


class CollectionSearchResponse(BaseModel):
    """Response from video search"""
    videos_found: int
    videos: List[SearchedVideoInfo]


class CollectionBatchAddRequest(BaseModel):
    """Request to batch add videos"""
    video_ids: List[str] = Field(..., min_items=1, max_items=200)
    name: Optional[str] = Field(default=None)
    keywords: List[str] = Field(default_factory=list)


class CollectionResponse(BaseModel):
    """Collection response"""
    id: str
    name: Optional[str]
    keywords: List[str]
    status: CollectionStatus
    total_videos: int
    processed_count: int
    success_count: int
    failed_count: int
    skipped_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None


class CurrentVideoInfo(BaseModel):
    """Current processing video info"""
    title: str
    youtube_video_id: str
    progress: int  # 0-100


class CollectionStatusResponse(BaseModel):
    """Detailed collection status"""
    collection_id: str
    status: CollectionStatus
    total: int
    processed: int
    succeeded: int
    failed: int
    skipped: int
    current_video: Optional[CurrentVideoInfo] = None
    progress_percentage: int  # 0-100


# Error response
class ErrorDetail(BaseModel):
    """Error detail"""
    code: str
    message: str
    details: Optional[dict] = None


class ErrorResponse(BaseModel):
    """Error response"""
    error: ErrorDetail
