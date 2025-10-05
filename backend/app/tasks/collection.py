"""Celery tasks for batch video collection"""
import logging
from datetime import datetime
from sqlalchemy import select

from app.tasks.celery_app import celery_app
from app.db.database import SyncSessionLocal
from app.models.orm import Collection, CollectionVideo, Video
from app.tasks.indexing import index_video_task

logger = logging.getLogger(__name__)


@celery_app.task(bind=True)
def batch_collection_task(self, collection_id: str):
    """
    Main batch collection coordinator task

    This task:
    1. Gets all pending videos in the collection
    2. Triggers indexing for each video (async, non-blocking)
    3. Launches a monitoring task to track completion

    Args:
        collection_id: UUID of the collection
    """
    session = SyncSessionLocal()

    try:
        logger.info(f"[Collection {collection_id}] Starting batch collection")

        # Get collection
        collection = session.query(Collection).filter(Collection.id == collection_id).first()

        if not collection:
            logger.error(f"Collection {collection_id} not found")
            return {"status": "error", "message": "Collection not found"}

        # Check if already completed or cancelled
        if collection.status in ["completed", "cancelled"]:
            logger.info(f"[Collection {collection_id}] Already {collection.status}")
            return {"status": "skipped", "reason": f"Collection already {collection.status}"}

        # Get all pending videos
        pending_videos = session.query(CollectionVideo).filter(
            CollectionVideo.collection_id == collection_id,
            CollectionVideo.status == "pending"
        ).all()

        logger.info(f"[Collection {collection_id}] Found {len(pending_videos)} pending videos")

        # Process each pending video
        triggered_count = 0
        for cv in pending_videos:
            # Check if collection was cancelled
            session.refresh(collection)
            if collection.status == "cancelled":
                logger.info(f"[Collection {collection_id}] Cancelled, stopping processing")
                break

            try:
                # Check if video already exists
                existing_video = session.query(Video).filter(
                    Video.video_id == cv.youtube_video_id
                ).first()

                if existing_video:
                    logger.info(f"[Collection {collection_id}] Video {cv.youtube_video_id} already exists, skipping")
                    cv.status = "skipped"
                    cv.video_id = existing_video.id
                    collection.skipped_count += 1
                    collection.processed_count += 1
                    session.commit()
                else:
                    # Create video record
                    video = Video(
                        video_id=cv.youtube_video_id,
                        title="Loading...",
                        status="processing",
                        created_at=datetime.utcnow()
                    )
                    session.add(video)
                    session.commit()
                    session.refresh(video)

                    # Link to collection and mark as processing
                    cv.video_id = video.id
                    cv.status = "processing"
                    session.commit()

                    # Trigger indexing task (non-blocking)
                    logger.info(f"[Collection {collection_id}] Triggering indexing for {cv.youtube_video_id}")
                    index_video_task.delay(str(video.id))
                    triggered_count += 1

            except Exception as e:
                logger.error(f"[Collection {collection_id}] Error setting up video {cv.youtube_video_id}: {e}")
                cv.status = "failed"
                cv.error_message = str(e)
                collection.failed_count += 1
                collection.processed_count += 1
                session.commit()

        logger.info(
            f"[Collection {collection_id}] Triggered {triggered_count} indexing tasks, "
            f"skipped {collection.skipped_count}, failed {collection.failed_count}"
        )

        # Launch monitoring task to track completion
        if triggered_count > 0 and collection.status != "cancelled":
            monitor_collection_task.apply_async(args=[collection_id], countdown=10)

        return {
            "status": "triggered",
            "collection_id": collection_id,
            "triggered": triggered_count,
            "skipped": collection.skipped_count
        }

    except Exception as e:
        logger.error(f"[Collection {collection_id}] Batch collection task failed: {e}", exc_info=True)

        # Mark collection as failed
        try:
            collection = session.query(Collection).filter(Collection.id == collection_id).first()
            if collection:
                collection.status = "failed"
                collection.completed_at = datetime.utcnow()
                session.commit()
        except Exception as update_error:
            logger.error(f"Failed to update collection status: {update_error}")

        return {"status": "failed", "collection_id": collection_id, "error": str(e)}

    finally:
        session.close()


@celery_app.task(bind=True)
def monitor_collection_task(self, collection_id: str):
    """
    Monitor collection progress and update final status

    This task runs periodically to check if all videos in a collection
    have finished processing, then updates the collection status accordingly.

    Args:
        collection_id: UUID of the collection
    """
    session = SyncSessionLocal()

    try:
        collection = session.query(Collection).filter(Collection.id == collection_id).first()

        if not collection:
            logger.error(f"[Monitor] Collection {collection_id} not found")
            return

        # Skip if already completed or cancelled
        if collection.status in ["completed", "cancelled"]:
            logger.info(f"[Monitor] Collection {collection_id} already {collection.status}")
            return

        # Get all collection videos
        collection_videos = session.query(CollectionVideo).filter(
            CollectionVideo.collection_id == collection_id
        ).all()

        # Count statuses
        processing_count = 0
        pending_count = 0
        success_count = 0
        failed_count = 0
        skipped_count = 0

        for cv in collection_videos:
            if cv.status == "processing":
                # Check actual video status
                if cv.video_id:
                    video = session.query(Video).filter(Video.id == cv.video_id).first()
                    if video:
                        if video.status == "ready":
                            cv.status = "success"
                            success_count += 1
                            session.commit()
                        elif video.status == "failed":
                            cv.status = "failed"
                            cv.error_message = video.error_message
                            failed_count += 1
                            session.commit()
                        else:
                            processing_count += 1
                    else:
                        processing_count += 1
                else:
                    processing_count += 1
            elif cv.status == "pending":
                pending_count += 1
            elif cv.status == "success":
                success_count += 1
            elif cv.status == "failed":
                failed_count += 1
            elif cv.status == "skipped":
                skipped_count += 1

        # Update collection counts
        collection.success_count = success_count
        collection.failed_count = failed_count
        collection.skipped_count = skipped_count
        collection.processed_count = success_count + failed_count + skipped_count
        session.commit()

        logger.info(
            f"[Monitor] Collection {collection_id} - "
            f"Processing: {processing_count}, Pending: {pending_count}, "
            f"Success: {success_count}, Failed: {failed_count}, Skipped: {skipped_count}"
        )

        # If still processing, schedule another check
        if processing_count > 0 or pending_count > 0:
            monitor_collection_task.apply_async(args=[collection_id], countdown=30)
        else:
            # All done - mark as completed
            collection.status = "completed"
            collection.completed_at = datetime.utcnow()
            session.commit()

            logger.info(
                f"[Monitor] Collection {collection_id} completed - "
                f"Total: {collection.total_videos}, Success: {success_count}, "
                f"Failed: {failed_count}, Skipped: {skipped_count}"
            )

    except Exception as e:
        logger.error(f"[Monitor] Error monitoring collection {collection_id}: {e}", exc_info=True)

    finally:
        session.close()
