"""Video management API endpoints"""
from fastapi import APIRouter, HTTPException, Query, Depends
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
import re
from datetime import datetime

from app.models.schemas import (
    AddVideoRequest,
    VideoResponse,
    VideoListResponse,
    VideoDetailResponse,
    VideoStatus
)
from app.models.orm import Video, Transcript
from app.db.database import get_db
from app.tasks.indexing import index_video_task

router = APIRouter()


def extract_video_id(url: str) -> str:
    """Extract video ID from YouTube URL"""
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})',
        r'youtube\.com\/embed\/([a-zA-Z0-9_-]{11})',
    ]

    for pattern in patterns:
        match = re.search(pattern, str(url))
        if match:
            return match.group(1)

    raise ValueError("Invalid YouTube URL")


@router.post("/videos", response_model=VideoResponse)
async def add_video(
    request: AddVideoRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Add a new video to the library

    This endpoint:
    1. Validates the YouTube URL
    2. Creates a database record
    3. Triggers the indexing pipeline (Celery task)

    Indexing uses:
    - YouTube Data API for metadata
    - yt-dlp with cookies for subtitles/audio
    - Whisper API as fallback for transcription
    """
    try:
        # Extract video ID from URL
        video_id = extract_video_id(str(request.url))

        # Check if video already exists
        result = await db.execute(
            select(Video).where(Video.video_id == video_id)
        )
        existing_video = result.scalar_one_or_none()

        if existing_video:
            # Return existing video
            return VideoResponse(
                id=str(existing_video.id),
                video_id=existing_video.video_id,
                title=existing_video.title or "Loading...",
                thumbnail=existing_video.thumbnail_url or "",
                duration=existing_video.duration or 0,
                status=existing_video.status,
                processing_step=existing_video.processing_step,
                processing_progress=existing_video.processing_progress or 0,
                error_message=existing_video.error_message,
                created_at=existing_video.created_at,
                processed_at=existing_video.processed_at
            )

        # Create new video record
        video = Video(
            video_id=video_id,
            title="Loading...",
            status="processing",
            created_at=datetime.utcnow()
        )
        db.add(video)
        await db.commit()
        await db.refresh(video)

        # Trigger indexing task
        index_video_task.delay(str(video.id))

        return VideoResponse(
            id=str(video.id),
            video_id=video.video_id,
            title=video.title,
            thumbnail=video.thumbnail_url or "",
            duration=video.duration or 0,
            status=video.status,
            processing_step=video.processing_step,
            processing_progress=video.processing_progress or 0,
            error_message=video.error_message,
            created_at=video.created_at,
            processed_at=video.processed_at
        )

    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to add video: {str(e)}")


@router.get("/videos", response_model=VideoListResponse)
async def list_videos(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[VideoStatus] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get paginated list of videos

    Query parameters:
    - page: Page number (default: 1)
    - per_page: Items per page (default: 20, max: 100)
    - status: Filter by status (optional)
    """
    try:
        # Build query
        query = select(Video).order_by(Video.created_at.desc())

        if status:
            query = query.where(Video.status == status.value)

        # Get total count
        count_query = select(func.count()).select_from(Video)
        if status:
            count_query = count_query.where(Video.status == status.value)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # Apply pagination
        offset = (page - 1) * per_page
        query = query.offset(offset).limit(per_page)

        # Execute query
        result = await db.execute(query)
        videos = result.scalars().all()

        # Convert to response
        video_responses = [
            VideoResponse(
                id=str(v.id),
                video_id=v.video_id,
                title=v.title or "Loading...",
                thumbnail=v.thumbnail_url or "",
                duration=v.duration or 0,
                status=v.status,
                processing_step=v.processing_step,
                processing_progress=v.processing_progress or 0,
                error_message=v.error_message,
                created_at=v.created_at,
                processed_at=v.processed_at
            )
            for v in videos
        ]

        return VideoListResponse(
            videos=video_responses,
            total=total,
            page=page,
            per_page=per_page
        )

    except Exception as e:
        raise HTTPException(500, f"Failed to list videos: {str(e)}")


@router.get("/videos/{video_id}", response_model=VideoDetailResponse)
async def get_video(video_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get detailed video information

    Path parameters:
    - video_id: Video UUID
    """
    try:
        # Query video by ID
        result = await db.execute(
            select(Video).where(Video.id == video_id)
        )
        video = result.scalar_one_or_none()

        if not video:
            raise HTTPException(404, "Video not found")

        # Get transcript count
        count_result = await db.execute(
            select(func.count()).select_from(Transcript).where(Transcript.video_id == video.id)
        )
        transcripts_count = count_result.scalar()

        return VideoDetailResponse(
            id=str(video.id),
            video_id=video.video_id,
            title=video.title or "Loading...",
            thumbnail=video.thumbnail_url or "",
            duration=video.duration or 0,
            status=video.status,
            error_message=video.error_message,
            created_at=video.created_at,
            processed_at=video.processed_at,
            description=video.description,
            channel_name=video.channel_name,
            transcripts_count=transcripts_count
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to get video: {str(e)}")


@router.delete("/videos/{video_id}")
async def delete_video(video_id: str, db: AsyncSession = Depends(get_db)):
    """
    Delete a video and all its associated data

    Path parameters:
    - video_id: Video UUID
    """
    try:
        # Query video by ID
        result = await db.execute(
            select(Video).where(Video.id == video_id)
        )
        video = result.scalar_one_or_none()

        if not video:
            raise HTTPException(404, "Video not found")

        # Delete video (cascades to transcripts and embeddings)
        await db.delete(video)
        await db.commit()

        return {"message": "Video deleted successfully", "video_id": video_id}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to delete video: {str(e)}")


@router.post("/videos/{video_id}/retry")
async def retry_video(video_id: str, db: AsyncSession = Depends(get_db)):
    """
    Retry processing a failed video

    Path parameters:
    - video_id: Video UUID
    """
    try:
        # Query video by ID
        result = await db.execute(
            select(Video).where(Video.id == video_id)
        )
        video = result.scalar_one_or_none()

        if not video:
            raise HTTPException(404, "Video not found")

        if video.status != "failed":
            raise HTTPException(400, "Only failed videos can be retried")

        # Reset video status
        video.status = "processing"
        video.error_message = None
        video.processing_step = None
        video.processing_progress = 0
        await db.commit()

        # Trigger indexing task
        index_video_task.delay(str(video.id))

        return VideoResponse(
            id=str(video.id),
            video_id=video.video_id,
            title=video.title or "Loading...",
            thumbnail=video.thumbnail_url or "",
            duration=video.duration or 0,
            status=video.status,
            processing_step=video.processing_step,
            processing_progress=video.processing_progress or 0,
            error_message=video.error_message,
            created_at=video.created_at,
            processed_at=video.processed_at
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to retry video: {str(e)}")


@router.post("/videos/batch-delete")
async def batch_delete_videos(
    video_ids: List[str],
    db: AsyncSession = Depends(get_db)
):
    """
    Batch delete multiple videos and their associated data

    Request body:
    - video_ids: List of video UUIDs to delete

    Returns:
    - deleted: Number of videos successfully deleted
    - requested: Number of video IDs requested for deletion
    """
    try:
        deleted_count = 0

        for video_id in video_ids:
            # Query video by ID
            result = await db.execute(
                select(Video).where(Video.id == video_id)
            )
            video = result.scalar_one_or_none()

            if video:
                # Delete video (cascades to transcripts and embeddings)
                await db.delete(video)
                deleted_count += 1

        # Commit all deletes at once
        await db.commit()

        return {
            "deleted": deleted_count,
            "requested": len(video_ids),
            "message": f"Successfully deleted {deleted_count} video(s)"
        }

    except Exception as e:
        await db.rollback()
        raise HTTPException(500, f"Failed to batch delete videos: {str(e)}")
