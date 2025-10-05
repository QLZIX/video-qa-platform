"""Collection API endpoints for batch video collection"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import logging

from app.models.schemas import (
    CollectionSearchRequest,
    CollectionSearchResponse,
    SearchedVideoInfo,
    CollectionBatchAddRequest,
    CollectionResponse,
    CollectionStatusResponse,
    CurrentVideoInfo,
    CollectionStatus
)
from app.models.orm import Collection, CollectionVideo, Video
from app.db.database import get_db
from app.services.youtube_service import youtube_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/collection/search", response_model=CollectionSearchResponse)
async def search_videos(
    request: CollectionSearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Search for quality videos based on keywords

    This endpoint searches YouTube for videos matching the given keywords
    and filters them by quality criteria.

    Request body:
    - keywords: List of search keywords (1-10)
    - videos_per_keyword: Number of videos per keyword (10-50)
    - min_duration: Minimum video duration in seconds (default 300)
    - max_duration: Maximum video duration in seconds (default 3600)
    - order: Sort order (relevance/viewCount/rating)
    - require_captions: Only include videos with captions

    Returns:
    - videos_found: Total number of videos found
    - videos: List of video information
    """
    try:
        if not youtube_service.is_available():
            raise HTTPException(
                status_code=503,
                detail="YouTube API is not available. Please check API configuration."
            )

        # Search videos using YouTube service
        videos = youtube_service.search_videos(
            keywords=request.keywords,
            max_results_per_keyword=request.videos_per_keyword,
            min_duration=request.min_duration,
            max_duration=request.max_duration,
            order=request.order,
            require_captions=request.require_captions
        )

        # Convert to response format
        video_infos = [
            SearchedVideoInfo(
                video_id=v['video_id'],
                title=v['title'],
                duration=v['duration'],
                view_count=v['view_count'],
                has_captions=v['has_captions'],
                thumbnail=v['thumbnail'],
                channel=v['channel']
            )
            for v in videos
        ]

        logger.info(f"Found {len(video_infos)} videos for keywords: {request.keywords}")

        return CollectionSearchResponse(
            videos_found=len(video_infos),
            videos=video_infos
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to search videos: {e}", exc_info=True)
        raise HTTPException(500, f"Failed to search videos: {str(e)}")


@router.post("/collection/batch-add", response_model=CollectionResponse)
async def batch_add_videos(
    request: CollectionBatchAddRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Start batch collection of videos

    This endpoint creates a collection and starts processing videos in the background.

    Request body:
    - video_ids: List of YouTube video IDs to add (1-200)
    - name: Optional collection name
    - keywords: Optional keywords used for search

    Returns:
    - Collection information with processing status
    """
    try:
        # Create collection record
        collection = Collection(
            name=request.name or f"Collection {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            keywords=request.keywords,
            status="processing",
            total_videos=len(request.video_ids),
            processed_count=0,
            success_count=0,
            failed_count=0,
            skipped_count=0
        )
        db.add(collection)
        await db.flush()

        # Check for existing videos
        existing_result = await db.execute(
            select(Video.video_id).where(Video.video_id.in_(request.video_ids))
        )
        existing_video_ids = {row[0] for row in existing_result.fetchall()}

        # Create collection video records
        for youtube_video_id in request.video_ids:
            if youtube_video_id in existing_video_ids:
                status = "skipped"
                collection.skipped_count += 1
            else:
                status = "pending"

            collection_video = CollectionVideo(
                collection_id=collection.id,
                youtube_video_id=youtube_video_id,
                status=status
            )
            db.add(collection_video)

        await db.commit()
        await db.refresh(collection)

        # Start background task to process videos
        from app.tasks.collection import batch_collection_task
        batch_collection_task.delay(str(collection.id))

        logger.info(f"Created collection {collection.id} with {len(request.video_ids)} videos")

        return CollectionResponse(
            id=str(collection.id),
            name=collection.name,
            keywords=collection.keywords,
            status=CollectionStatus(collection.status),
            total_videos=collection.total_videos,
            processed_count=collection.processed_count,
            success_count=collection.success_count,
            failed_count=collection.failed_count,
            skipped_count=collection.skipped_count,
            created_at=collection.created_at,
            completed_at=collection.completed_at
        )

    except Exception as e:
        await db.rollback()
        logger.error(f"Failed to create collection: {e}", exc_info=True)
        raise HTTPException(500, f"Failed to create collection: {str(e)}")


@router.get("/collection/{collection_id}/status", response_model=CollectionStatusResponse)
async def get_collection_status(
    collection_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get collection processing status

    Path parameters:
    - collection_id: Collection UUID

    Returns:
    - Detailed collection status with progress information
    """
    try:
        # Get collection
        result = await db.execute(
            select(Collection).where(Collection.id == collection_id)
        )
        collection = result.scalar_one_or_none()

        if not collection:
            raise HTTPException(404, "Collection not found")

        # Get current processing video
        current_video = None
        if collection.status == "processing":
            result = await db.execute(
                select(CollectionVideo, Video)
                .join(Video, CollectionVideo.video_id == Video.id, isouter=True)
                .where(
                    CollectionVideo.collection_id == collection.id,
                    CollectionVideo.status == "processing"
                )
                .limit(1)
            )
            row = result.first()

            if row:
                cv, video = row
                if video:
                    current_video = CurrentVideoInfo(
                        title=video.title or "Loading...",
                        youtube_video_id=cv.youtube_video_id,
                        progress=video.processing_progress or 0
                    )

        # Calculate progress percentage
        if collection.total_videos > 0:
            progress_percentage = int((collection.processed_count / collection.total_videos) * 100)
        else:
            progress_percentage = 0

        return CollectionStatusResponse(
            collection_id=str(collection.id),
            status=CollectionStatus(collection.status),
            total=collection.total_videos,
            processed=collection.processed_count,
            succeeded=collection.success_count,
            failed=collection.failed_count,
            skipped=collection.skipped_count,
            current_video=current_video,
            progress_percentage=progress_percentage
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get collection status: {e}", exc_info=True)
        raise HTTPException(500, f"Failed to get collection status: {str(e)}")


@router.delete("/collection/{collection_id}")
async def cancel_collection(
    collection_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Cancel a collection

    Path parameters:
    - collection_id: Collection UUID

    Returns:
    - Success message
    """
    try:
        # Get collection
        result = await db.execute(
            select(Collection).where(Collection.id == collection_id)
        )
        collection = result.scalar_one_or_none()

        if not collection:
            raise HTTPException(404, "Collection not found")

        # Update status to cancelled
        collection.status = "cancelled"
        collection.completed_at = datetime.utcnow()
        await db.commit()

        logger.info(f"Cancelled collection {collection_id}")

        return {"message": "Collection cancelled successfully", "collection_id": collection_id}

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Failed to cancel collection: {e}", exc_info=True)
        raise HTTPException(500, f"Failed to cancel collection: {str(e)}")
