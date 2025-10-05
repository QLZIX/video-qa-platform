#!/usr/bin/env python3
"""
Video preprocessing script for batch processing

This script allows you to:
1. Pre-process a list of videos offline (using cookies if needed)
2. Export processed data for production deployment
3. Import pre-processed data into production database

Usage:
    # Process videos from a file
    python scripts/preprocess_videos.py --input videos.txt --priority high

    # Process single video
    python scripts/preprocess_videos.py --video-id dQw4w9WgXcQ --priority high

    # Export database
    python scripts/preprocess_videos.py --export db_export.sql

    # Import database
    python scripts/preprocess_videos.py --import db_export.sql
"""
import asyncio
import argparse
import logging
import sys
from pathlib import Path
from typing import List, Optional
import subprocess

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, text
from app.db.database import SyncSessionLocal
from app.models.orm import Video
from app.tasks.indexing import index_video_task

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def read_video_list(file_path: str) -> List[str]:
    """
    Read video IDs from file

    File format (one per line):
    - YouTube URLs: https://www.youtube.com/watch?v=VIDEO_ID
    - Video IDs: VIDEO_ID
    - Comments starting with #
    """
    video_ids = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue

            # Extract video ID from URL or use as-is
            if 'youtube.com' in line or 'youtu.be' in line:
                import re
                patterns = [
                    r'(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})',
                    r'youtube\.com\/embed\/([a-zA-Z0-9_-]{11})',
                ]
                for pattern in patterns:
                    match = re.search(pattern, line)
                    if match:
                        video_ids.append(match.group(1))
                        break
            elif len(line) == 11:  # YouTube video IDs are 11 characters
                video_ids.append(line)
            else:
                logger.warning(f"Invalid video ID or URL: {line}")

    return video_ids


def create_video_record(video_id: str, priority: str = 'medium') -> Optional[str]:
    """
    Create video record in database

    Args:
        video_id: YouTube video ID
        priority: Video priority (high, medium, low)

    Returns:
        Video database UUID or None if already exists
    """
    session = SyncSessionLocal()
    try:
        # Check if video already exists
        result = session.execute(
            select(Video).where(Video.video_id == video_id)
        )
        existing_video = result.scalar_one_or_none()

        if existing_video:
            if existing_video.status == 'ready':
                logger.info(f"Video {video_id} already processed (status: ready)")
                return None
            else:
                logger.info(f"Video {video_id} exists (status: {existing_video.status}), will retry")
                existing_video.status = 'processing'
                existing_video.error_message = None
                session.commit()
                return str(existing_video.id)

        # Create new video
        from datetime import datetime
        video = Video(
            video_id=video_id,
            title="Loading...",
            status="processing",
            created_at=datetime.utcnow()
        )
        session.add(video)
        session.commit()
        session.refresh(video)

        logger.info(f"Created video record for {video_id} (db_id: {video.id})")
        return str(video.id)

    finally:
        session.close()


def process_videos(video_ids: List[str], priority: str = 'medium', delay: int = 300):
    """
    Process videos with rate limiting

    Args:
        video_ids: List of YouTube video IDs
        priority: Priority level (high, medium, low)
        delay: Delay between videos in seconds (default: 300 = 5 minutes)
    """
    logger.info(f"Starting batch processing of {len(video_ids)} videos")
    logger.info(f"Priority: {priority}, Delay: {delay}s between videos")

    processed = 0
    failed = 0
    skipped = 0

    for i, video_id in enumerate(video_ids, 1):
        logger.info(f"\n[{i}/{len(video_ids)}] Processing video: {video_id}")

        try:
            # Create video record
            db_id = create_video_record(video_id, priority)

            if db_id is None:
                skipped += 1
                continue

            # Trigger indexing task (synchronous execution)
            logger.info(f"Starting indexing task for {video_id}")
            result = index_video_task.apply(args=[db_id])

            if result.successful():
                logger.info(f"✓ Successfully processed {video_id}")
                processed += 1
            else:
                logger.error(f"✗ Failed to process {video_id}: {result.info}")
                failed += 1

        except Exception as e:
            logger.error(f"✗ Error processing {video_id}: {e}", exc_info=True)
            failed += 1

        # Rate limiting: wait between videos (except for last one)
        if i < len(video_ids):
            logger.info(f"Waiting {delay}s before next video...")
            import time
            time.sleep(delay)

    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("PREPROCESSING COMPLETE")
    logger.info(f"Total videos: {len(video_ids)}")
    logger.info(f"✓ Processed: {processed}")
    logger.info(f"✗ Failed: {failed}")
    logger.info(f"⊘ Skipped: {skipped}")
    logger.info("=" * 60)


def export_database(output_file: str):
    """
    Export PostgreSQL database to SQL file

    Args:
        output_file: Output SQL file path
    """
    logger.info(f"Exporting database to {output_file}")

    # Get database URL from environment
    import os
    from dotenv import load_dotenv
    load_dotenv()

    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        logger.error("DATABASE_URL not found in environment")
        return

    # Parse database URL
    # Format: postgresql://user:password@host:port/dbname
    import re
    match = re.match(r'postgresql://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)', database_url)
    if not match:
        logger.error(f"Invalid DATABASE_URL format: {database_url}")
        return

    user, password, host, port, dbname = match.groups()

    # Use pg_dump to export
    cmd = [
        'pg_dump',
        '-h', host,
        '-p', port,
        '-U', user,
        '-d', dbname,
        '-f', output_file,
        '--clean',  # Add DROP statements
        '--if-exists',  # Use IF EXISTS in DROP
    ]

    env = os.environ.copy()
    env['PGPASSWORD'] = password

    try:
        subprocess.run(cmd, env=env, check=True)
        logger.info(f"✓ Database exported to {output_file}")
    except subprocess.CalledProcessError as e:
        logger.error(f"✗ Failed to export database: {e}")
    except FileNotFoundError:
        logger.error("pg_dump not found. Please install PostgreSQL client tools.")


def import_database(input_file: str):
    """
    Import SQL file into PostgreSQL database

    Args:
        input_file: Input SQL file path
    """
    logger.info(f"Importing database from {input_file}")

    # Get database URL from environment
    import os
    from dotenv import load_dotenv
    load_dotenv()

    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        logger.error("DATABASE_URL not found in environment")
        return

    # Parse database URL
    import re
    match = re.match(r'postgresql://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)', database_url)
    if not match:
        logger.error(f"Invalid DATABASE_URL format: {database_url}")
        return

    user, password, host, port, dbname = match.groups()

    # Use psql to import
    cmd = [
        'psql',
        '-h', host,
        '-p', port,
        '-U', user,
        '-d', dbname,
        '-f', input_file,
    ]

    env = os.environ.copy()
    env['PGPASSWORD'] = password

    try:
        subprocess.run(cmd, env=env, check=True)
        logger.info(f"✓ Database imported from {input_file}")
    except subprocess.CalledProcessError as e:
        logger.error(f"✗ Failed to import database: {e}")
    except FileNotFoundError:
        logger.error("psql not found. Please install PostgreSQL client tools.")


def main():
    parser = argparse.ArgumentParser(
        description='Pre-process videos for production deployment',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    # Video processing options
    parser.add_argument('--input', '-i', help='Input file with video IDs/URLs (one per line)')
    parser.add_argument('--video-id', '-v', help='Single video ID to process')
    parser.add_argument('--priority', '-p', choices=['high', 'medium', 'low'],
                        default='medium', help='Video priority (default: medium)')
    parser.add_argument('--delay', '-d', type=int, default=300,
                        help='Delay between videos in seconds (default: 300)')

    # Database operations
    parser.add_argument('--export', '-e', help='Export database to SQL file')
    parser.add_argument('--import', '-m', dest='import_file', help='Import SQL file to database')

    args = parser.parse_args()

    # Database export
    if args.export:
        export_database(args.export)
        return

    # Database import
    if args.import_file:
        import_database(args.import_file)
        return

    # Video processing
    video_ids = []

    if args.input:
        video_ids = read_video_list(args.input)
        logger.info(f"Loaded {len(video_ids)} videos from {args.input}")

    if args.video_id:
        video_ids.append(args.video_id)

    if not video_ids:
        parser.print_help()
        print("\nError: Please provide --input or --video-id")
        sys.exit(1)

    process_videos(video_ids, priority=args.priority, delay=args.delay)


if __name__ == '__main__':
    main()
