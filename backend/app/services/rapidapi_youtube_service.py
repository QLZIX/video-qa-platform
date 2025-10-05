"""RapidAPI YouTube Media Downloader integration service"""
import logging
import requests
import xml.etree.ElementTree as ET
from typing import Dict, Optional, List
from app.config import settings

logger = logging.getLogger(__name__)


class RapidAPIYouTubeService:
    """RapidAPI YouTube Media Downloader client wrapper

    API Endpoints:
    - /v2/video/details: Get video metadata, download links, and subtitle URLs
    - /v2/video/subtitles: Convert subtitle URL to different formats (xml, json3, srt, vtt)
    """

    def __init__(self, api_key: Optional[str] = None, api_host: Optional[str] = None):
        """
        Initialize RapidAPI YouTube service

        Args:
            api_key: RapidAPI key (optional, uses settings if not provided)
            api_host: RapidAPI host (optional, uses settings if not provided)
        """
        self.api_key = api_key or getattr(settings, 'rapidapi_key', None)
        self.api_host = api_host or getattr(settings, 'rapidapi_host', 'youtube-media-downloader.p.rapidapi.com')
        self.base_url = f"https://{self.api_host}"

        if self.api_key:
            logger.info("RapidAPI YouTube service initialized successfully")
        else:
            logger.warning("No RapidAPI key provided, service disabled")

    def is_available(self) -> bool:
        """Check if RapidAPI service is available"""
        return self.api_key is not None

    def _make_request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """
        Make authenticated request to RapidAPI

        Args:
            endpoint: API endpoint path
            params: Query parameters

        Returns:
            Response JSON data or None if failed
        """
        if not self.is_available():
            logger.warning("RapidAPI service not available")
            return None

        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.api_host
        }

        try:
            url = f"{self.base_url}{endpoint}"
            logger.info(f"Making RapidAPI request to {url}")

            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()

            return response.json()

        except requests.exceptions.RequestException as e:
            logger.error(f"RapidAPI request failed: {e}")
            return None

    def get_video_details(self, video_id: str) -> Optional[Dict]:
        """
        Get complete video details including metadata and subtitle URLs

        Args:
            video_id: YouTube video ID (11 characters)

        Returns:
            Dict with complete video details including subtitles, or None if failed
        """
        if not self.is_available():
            return None

        try:
            endpoint = "/v2/video/details"
            params = {
                "videoId": video_id,
                "urlAccess": "normal",
                "videos": "auto",
                "audios": "auto"
            }

            response = self._make_request(endpoint, params)

            if not response or response.get('errorId') != 'Success':
                logger.warning(f"RapidAPI video details failed for {video_id}")
                return None

            logger.info(f"Successfully fetched video details via RapidAPI for {video_id}")
            return response

        except Exception as e:
            logger.error(f"Failed to get video details from RapidAPI for {video_id}: {e}")
            return None

    def get_video_info(self, video_id: str) -> Optional[Dict]:
        """
        Get video metadata (simplified format for compatibility)

        Args:
            video_id: YouTube video ID (11 characters)

        Returns:
            Dict with video metadata, or None if failed
        """
        details = self.get_video_details(video_id)

        if not details:
            return None

        try:
            # Extract channel info
            channel = details.get('channel', {})
            thumbnails = details.get('thumbnails', [])

            metadata = {
                'title': details.get('title', ''),
                'description': details.get('description', ''),
                'thumbnail': thumbnails[-1]['url'] if thumbnails else '',
                'duration': int(details.get('lengthSeconds', 0)),
                'channel': channel.get('name', ''),
                'channel_id': channel.get('id', ''),
                'view_count': int(details.get('viewCount', 0)),
                'like_count': int(details.get('likeCount', 0)),
            }

            return metadata

        except Exception as e:
            logger.error(f"Failed to parse video info for {video_id}: {e}")
            return None

    def get_subtitles(self, video_id: str, lang: str = 'en') -> Optional[List[Dict]]:
        """
        Get video subtitles/captions

        Args:
            video_id: YouTube video ID
            lang: Language code (en, zh-Hans, etc.)

        Returns:
            List of subtitle segments with text, start time, duration
            Or None if failed
        """
        if not self.is_available():
            return None

        try:
            # Step 1: Get video details to obtain subtitle URL
            details = self.get_video_details(video_id)

            if not details:
                return None

            subtitles_data = details.get('subtitles', {})
            if not subtitles_data or subtitles_data.get('errorId') != 'Success':
                logger.warning(f"No subtitles available for {video_id}")
                return None

            subtitle_items = subtitles_data.get('items', [])

            # Step 2: Find subtitle URL for desired language
            subtitle_url = None
            for item in subtitle_items:
                if item.get('code') == lang or item.get('code', '').startswith(lang):
                    subtitle_url = item.get('url')
                    logger.info(f"Found {item.get('text')} subtitles for {video_id}")
                    break

            # Fallback: use first available if preferred lang not found
            if not subtitle_url and subtitle_items:
                subtitle_url = subtitle_items[0].get('url')
                logger.info(f"Using fallback subtitles: {subtitle_items[0].get('text')} for {video_id}")

            if not subtitle_url:
                logger.warning(f"No subtitle URL found for {video_id}")
                return None

            # Step 3: Convert subtitle URL to json format
            # API supports: srt, json, xml, ass
            endpoint = "/v2/video/subtitles"
            params = {
                "subtitleUrl": subtitle_url,
                "format": "json"
            }

            response = self._make_request(endpoint, params)

            if not response:
                return None

            # Step 4: Parse JSON format to our segment format
            # RapidAPI returns list of {startMs, durMs, text}
            segments = []

            if isinstance(response, list):
                for item in response:
                    text = item.get('text', '').strip()
                    if text:
                        segments.append({
                            'text': text,
                            'start': item.get('startMs', 0) / 1000.0,
                            'duration': item.get('durMs', 0) / 1000.0
                        })
            else:
                logger.warning(f"Unexpected subtitle response format for {video_id}")
                return None

            logger.info(f"Successfully fetched {len(segments)} subtitle segments via RapidAPI for {video_id}")
            return segments

        except Exception as e:
            logger.error(f"Failed to get subtitles from RapidAPI for {video_id}: {e}")
            return None

    def get_available_subtitles(self, video_id: str) -> List[Dict]:
        """
        Get list of available subtitle languages

        Args:
            video_id: YouTube video ID

        Returns:
            List of available subtitle tracks with language info
        """
        if not self.is_available():
            return []

        try:
            details = self.get_video_details(video_id)

            if not details:
                return []

            subtitles_data = details.get('subtitles', {})
            if not subtitles_data or subtitles_data.get('errorId') != 'Success':
                return []

            subtitle_items = subtitles_data.get('items', [])

            result = []
            for item in subtitle_items:
                result.append({
                    'language': item.get('code', ''),
                    'name': item.get('text', ''),
                    'is_auto': 'auto-generated' in item.get('text', '').lower(),
                    'url': item.get('url', '')
                })

            logger.info(f"Found {len(result)} subtitle tracks via RapidAPI for {video_id}")
            return result

        except Exception as e:
            logger.error(f"Failed to list subtitles from RapidAPI for {video_id}: {e}")
            return []

    def download_audio(self, video_id: str) -> Optional[str]:
        """
        Get audio download URL

        Args:
            video_id: YouTube video ID

        Returns:
            Audio download URL or None if failed
        """
        if not self.is_available():
            return None

        try:
            endpoint = "/v2/video/details"
            params = {"videoId": video_id}

            response = self._make_request(endpoint, params)

            if not response:
                return None

            # Extract audio URL from response
            formats = response.get('formats', [])
            audio_formats = [f for f in formats if f.get('mimeType', '').startswith('audio/')]

            if audio_formats:
                # Get best quality audio
                best_audio = max(audio_formats, key=lambda x: x.get('bitrate', 0))
                audio_url = best_audio.get('url')

                logger.info(f"Got audio download URL via RapidAPI for {video_id}")
                return audio_url

            return None

        except Exception as e:
            logger.error(f"Failed to get audio URL from RapidAPI for {video_id}: {e}")
            return None


# Global instance
rapidapi_youtube_service = RapidAPIYouTubeService()
