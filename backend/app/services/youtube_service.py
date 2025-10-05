"""YouTube Data API v3 integration service"""
import logging
from typing import Dict, Optional, List
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from app.config import settings

logger = logging.getLogger(__name__)


class YouTubeService:
    """YouTube Data API v3 client wrapper"""

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize YouTube API client

        Args:
            api_key: YouTube Data API v3 key (optional, uses settings if not provided)
        """
        self.api_key = api_key or settings.youtube_api_key
        self.youtube = None

        if self.api_key:
            try:
                self.youtube = build('youtube', 'v3', developerKey=self.api_key)
                logger.info("YouTube Data API v3 initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize YouTube API: {e}")
                self.youtube = None
        else:
            logger.warning("No YouTube API key provided, API features disabled")

    def is_available(self) -> bool:
        """Check if YouTube API is available"""
        return self.youtube is not None

    def get_video_metadata(self, video_id: str) -> Optional[Dict]:
        """
        Get video metadata from YouTube Data API

        Args:
            video_id: YouTube video ID (11 characters)

        Returns:
            Dict with video metadata or None if failed

        Quota cost: 1 unit per call
        """
        if not self.is_available():
            logger.warning("YouTube API not available, skipping metadata fetch")
            return None

        try:
            request = self.youtube.videos().list(
                part='snippet,contentDetails,statistics',
                id=video_id
            )
            response = request.execute()

            if not response.get('items'):
                logger.warning(f"No video found for ID: {video_id}")
                return None

            video_data = response['items'][0]
            snippet = video_data.get('snippet', {})
            content_details = video_data.get('contentDetails', {})
            statistics = video_data.get('statistics', {})

            # Parse ISO 8601 duration (e.g., PT1H2M10S -> seconds)
            duration_iso = content_details.get('duration', 'PT0S')
            duration_seconds = self._parse_iso_duration(duration_iso)

            metadata = {
                'title': snippet.get('title', ''),
                'description': snippet.get('description', ''),
                'thumbnail': self._get_best_thumbnail(snippet.get('thumbnails', {})),
                'duration': duration_seconds,
                'channel': snippet.get('channelTitle', ''),
                'channel_id': snippet.get('channelId', ''),
                'published_at': snippet.get('publishedAt', ''),
                'view_count': int(statistics.get('viewCount', 0)),
                'like_count': int(statistics.get('likeCount', 0)),
                'comment_count': int(statistics.get('commentCount', 0)),
                'tags': snippet.get('tags', []),
                'category_id': snippet.get('categoryId', ''),
            }

            logger.info(f"Successfully fetched metadata for video {video_id} via YouTube API")
            return metadata

        except HttpError as e:
            logger.error(f"YouTube API error for {video_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to get metadata for {video_id}: {e}")
            return None

    def _parse_iso_duration(self, duration_str: str) -> int:
        """
        Parse ISO 8601 duration to seconds

        Examples:
            PT1H2M10S -> 3730 seconds
            PT15M33S -> 933 seconds
            PT5M -> 300 seconds
        """
        import re

        pattern = r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?'
        match = re.match(pattern, duration_str)

        if not match:
            return 0

        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        seconds = int(match.group(3) or 0)

        return hours * 3600 + minutes * 60 + seconds

    def _get_best_thumbnail(self, thumbnails: Dict) -> str:
        """Get best quality thumbnail URL"""
        # Priority: maxres > high > medium > default
        for quality in ['maxres', 'high', 'medium', 'default']:
            if quality in thumbnails:
                return thumbnails[quality]['url']
        return ''

    def get_captions_list(self, video_id: str) -> List[Dict]:
        """
        Get list of available captions for a video

        Args:
            video_id: YouTube video ID

        Returns:
            List of caption tracks

        Note: Downloading caption content requires OAuth, not supported with API key only
        Quota cost: 50 units per call
        """
        if not self.is_available():
            return []

        try:
            request = self.youtube.captions().list(
                part='snippet',
                videoId=video_id
            )
            response = request.execute()

            captions = []
            for item in response.get('items', []):
                snippet = item.get('snippet', {})
                captions.append({
                    'id': item.get('id'),
                    'language': snippet.get('language'),
                    'name': snippet.get('name'),
                    'track_kind': snippet.get('trackKind'),
                    'is_auto_synced': snippet.get('isAutoSynced', False),
                })

            logger.info(f"Found {len(captions)} caption tracks for {video_id}")
            return captions

        except HttpError as e:
            logger.warning(f"Cannot list captions for {video_id}: {e}")
            return []
        except Exception as e:
            logger.error(f"Failed to list captions for {video_id}: {e}")
            return []

    def check_video_availability(self, video_id: str) -> bool:
        """
        Check if a video is available and public

        Args:
            video_id: YouTube video ID

        Returns:
            True if video is available

        Quota cost: 1 unit
        """
        metadata = self.get_video_metadata(video_id)
        return metadata is not None

    def search_videos(
        self,
        keywords: List[str],
        max_results_per_keyword: int = 50,
        min_duration: int = 300,  # 5 minutes
        max_duration: int = 3600,  # 60 minutes
        order: str = 'relevance',  # relevance, viewCount, rating, date
        published_after: Optional[str] = None,
        require_captions: bool = True
    ) -> List[Dict]:
        """
        Search for quality videos based on keywords

        Args:
            keywords: List of search keywords
            max_results_per_keyword: Maximum videos per keyword
            min_duration: Minimum video duration in seconds
            max_duration: Maximum video duration in seconds
            order: Sort order (relevance, viewCount, rating, date)
            published_after: RFC 3339 formatted date (e.g., '2023-01-01T00:00:00Z')
            require_captions: Only include videos with captions

        Returns:
            List of video metadata dictionaries

        Quota cost: 100 units per search + 1 unit per video detail
        """
        if not self.is_available():
            logger.error("YouTube API not available")
            return []

        all_videos = []
        seen_video_ids = set()

        for keyword in keywords:
            logger.info(f"Searching videos for keyword: {keyword}")

            try:
                # Search for videos
                search_params = {
                    'part': 'id',
                    'q': keyword,
                    'type': 'video',
                    'maxResults': min(max_results_per_keyword, 50),  # API limit
                    'order': order,
                    'videoCaption': 'closedCaption' if require_captions else 'any',
                    'videoDuration': 'medium',  # 4-20 minutes, we'll filter more precisely later
                    'relevanceLanguage': 'en',
                }

                if published_after:
                    search_params['publishedAfter'] = published_after

                request = self.youtube.search().list(**search_params)
                response = request.execute()

                video_ids = []
                for item in response.get('items', []):
                    video_id = item['id'].get('videoId')
                    if video_id and video_id not in seen_video_ids:
                        video_ids.append(video_id)
                        seen_video_ids.add(video_id)

                if not video_ids:
                    logger.warning(f"No videos found for keyword: {keyword}")
                    continue

                # Get detailed info for videos (batch request)
                videos_info = self._get_videos_details(video_ids)

                # Filter by duration and quality
                for video in videos_info:
                    duration = video.get('duration', 0)
                    if min_duration <= duration <= max_duration:
                        all_videos.append(video)

                logger.info(f"Found {len(videos_info)} videos for '{keyword}', {len([v for v in videos_info if min_duration <= v.get('duration', 0) <= max_duration])} after filtering")

            except HttpError as e:
                logger.error(f"YouTube API error for keyword '{keyword}': {e}")
                continue
            except Exception as e:
                logger.error(f"Failed to search for '{keyword}': {e}")
                continue

        # Sort by view count or relevance
        if order == 'viewCount':
            all_videos.sort(key=lambda x: x.get('view_count', 0), reverse=True)

        logger.info(f"Total videos found: {len(all_videos)}")
        return all_videos

    def _get_videos_details(self, video_ids: List[str]) -> List[Dict]:
        """
        Get detailed information for multiple videos

        Args:
            video_ids: List of YouTube video IDs (max 50 per request)

        Returns:
            List of video metadata dictionaries
        """
        if not video_ids:
            return []

        videos = []

        # YouTube API allows max 50 IDs per request
        for i in range(0, len(video_ids), 50):
            batch_ids = video_ids[i:i+50]

            try:
                request = self.youtube.videos().list(
                    part='snippet,contentDetails,statistics',
                    id=','.join(batch_ids)
                )
                response = request.execute()

                for item in response.get('items', []):
                    snippet = item.get('snippet', {})
                    content_details = item.get('contentDetails', {})
                    statistics = item.get('statistics', {})

                    duration_seconds = self._parse_iso_duration(
                        content_details.get('duration', 'PT0S')
                    )

                    video_info = {
                        'video_id': item['id'],
                        'title': snippet.get('title', ''),
                        'description': snippet.get('description', ''),
                        'thumbnail': self._get_best_thumbnail(snippet.get('thumbnails', {})),
                        'duration': duration_seconds,
                        'channel': snippet.get('channelTitle', ''),
                        'channel_id': snippet.get('channelId', ''),
                        'published_at': snippet.get('publishedAt', ''),
                        'view_count': int(statistics.get('viewCount', 0)),
                        'like_count': int(statistics.get('likeCount', 0)),
                        'comment_count': int(statistics.get('commentCount', 0)),
                        'has_captions': content_details.get('caption', 'false') == 'true',
                        'tags': snippet.get('tags', []),
                        'category_id': snippet.get('categoryId', ''),
                    }

                    videos.append(video_info)

            except Exception as e:
                logger.error(f"Failed to get video details: {e}")
                continue

        return videos


# Global instance
youtube_service = YouTubeService()
