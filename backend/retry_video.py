"""Script to manually retry video processing"""
import sys
from app.tasks.indexing import index_video_task

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python retry_video.py <video_uuid>")
        sys.exit(1)

    video_id = sys.argv[1]
    print(f"Triggering indexing task for video: {video_id}")

    result = index_video_task.delay(video_id)
    print(f"Task submitted with ID: {result.id}")
    print("Check Celery worker logs for progress")
