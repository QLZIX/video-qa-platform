"""Indexing pipeline tasks"""
import logging
import os
import tempfile
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path

import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
import tiktoken
from openai import OpenAI

from sqlalchemy import select
from app.tasks.celery_app import celery_app
from app.db.database import SyncSessionLocal
from app.models.orm import Video, Transcript, Embedding
from app.config import settings
from app.services.youtube_service import youtube_service
from app.services.rapidapi_youtube_service import rapidapi_youtube_service
from app.utils.error_messages import format_error_for_user

logger = logging.getLogger(__name__)

# Initialize OpenAI client (sync version)
openai_client = OpenAI(api_key=settings.openai_api_key)

# Create temp directory for audio files
TEMP_AUDIO_DIR = Path("/tmp/video_qa_audio")
TEMP_AUDIO_DIR.mkdir(exist_ok=True)

# Cookies directory - use mounted directory from host
# The backend/cookies directory is mounted to /app/cookies in docker-compose.yml
COOKIES_DIR = Path("/app/cookies")
COOKIES_DIR.mkdir(exist_ok=True)

# Fallback tmp directory for cookie operations
TEMP_COOKIES_DIR = Path("/tmp/video_qa_cookies")
TEMP_COOKIES_DIR.mkdir(exist_ok=True)

# Auto-convert JSON cookies if needed
def _init_cookies():
    """Initialize cookies by converting JSON to Netscape if needed"""
    from app.utils.cookies_converter import auto_convert_cookies

    if not COOKIES_DIR.exists():
        logger.warning(f"Cookies directory does not exist: {COOKIES_DIR}")
        return

    # Auto-convert JSON to Netscape in the cookies directory
    try:
        auto_convert_cookies(COOKIES_DIR)
        logger.info("Cookies initialization complete")
    except Exception as e:
        logger.warning(f"Could not auto-convert cookies: {e}")

_init_cookies()


def get_fresh_cookies_file() -> Path:
    """Get the cookies file path from the mounted directory"""
    cookies_file = COOKIES_DIR / "youtube.txt"

    if cookies_file.exists():
        logger.info(f"Using cookies file: {cookies_file}")
        return cookies_file
    else:
        logger.warning(f"Cookies file not found: {cookies_file}")
        return None


@celery_app.task(bind=True, max_retries=3, time_limit=1800, soft_time_limit=1700)
def index_video_task(self, video_db_id: str):
    """
    Main indexing pipeline task

    Steps:
    1. Get video metadata from YouTube
    2. Get transcripts (YouTube subtitles or Whisper)
    3. Chunk transcripts into semantic blocks
    4. Generate vector embeddings
    5. Store in database

    Args:
        video_db_id: Database UUID of the video record

    Note:
        - time_limit: 1800s (30 min) for long videos with Whisper transcription
        - soft_time_limit: 1700s to allow graceful cleanup
    """
    try:
        logger.info(f"[{video_db_id}] Starting indexing pipeline")

        session = SyncSessionLocal()
        try:
            # Get video from database
            video = session.query(Video).filter(Video.id == video_db_id).first()

            if not video:
                raise ValueError(f"Video {video_db_id} not found")

            try:
                # Step 1: Get video metadata if needed
                logger.info(f"[{video_db_id}] Step 1: Fetching video metadata")
                video.processing_step = "Fetching metadata"
                video.processing_progress = 10
                session.commit()

                if not video.title or video.title == "Loading..." or not video.duration:
                    metadata = get_video_metadata(video.video_id)
                    video.title = metadata.get('title', video.title)
                    video.description = metadata.get('description', video.description)
                    video.thumbnail_url = metadata.get('thumbnail', video.thumbnail_url)
                    video.duration = metadata.get('duration', video.duration)
                    video.channel_name = metadata.get('channel', video.channel_name)
                    session.commit()

                # Step 2: Get transcripts
                logger.info(f"[{video_db_id}] Step 2: Getting transcripts")
                video.processing_step = "Getting transcripts"
                video.processing_progress = 30
                session.commit()

                raw_transcripts = get_transcripts(video.video_id)

                if not raw_transcripts:
                    raise ValueError("No transcripts available")

                # Step 3: Chunk transcripts
                logger.info(f"[{video_db_id}] Step 3: Chunking text")
                video.processing_step = "Chunking transcripts"
                video.processing_progress = 50
                session.commit()

                chunks = chunk_transcripts(raw_transcripts)
                logger.info(f"[{video_db_id}] Created {len(chunks)} chunks")

                # Step 4: Generate embeddings
                logger.info(f"[{video_db_id}] Step 4: Generating embeddings")
                video.processing_step = "Generating embeddings"
                video.processing_progress = 70
                session.commit()

                embeddings = generate_embeddings([chunk['text'] for chunk in chunks])

                # Step 5: Store to database
                logger.info(f"[{video_db_id}] Step 5: Storing to database")
                video.processing_step = "Storing to database"
                video.processing_progress = 90
                session.commit()
                for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                    # Create transcript record
                    transcript = Transcript(
                        video_id=video.id,
                        text=chunk['text'],
                        start_time=chunk['start_time'],
                        end_time=chunk['end_time'],
                        chunk_index=i,
                        token_count=chunk['token_count']
                    )
                    session.add(transcript)
                    session.flush()  # Get transcript ID

                    # Create embedding record
                    embedding_record = Embedding(
                        transcript_id=transcript.id,
                        embedding=embedding
                    )
                    session.add(embedding_record)

                # Update video status
                video.status = "ready"
                video.processed_at = datetime.utcnow()
                session.commit()

                logger.info(f"[{video_db_id}] Indexing complete")
                return {"status": "success", "video_id": video_db_id, "chunks": len(chunks)}

            except Exception as e:
                # Update video status to failed with user-friendly error
                friendly_error = format_error_for_user(str(e), include_technical=False)
                video.status = "failed"
                video.error_message = friendly_error["message"]
                session.commit()
                logger.error(f"[{video_db_id}] Technical error: {str(e)}")
                raise

        finally:
            session.close()

    except Exception as e:
        logger.error(f"[{video_db_id}] Indexing failed: {e}", exc_info=True)

        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))

        return {"status": "failed", "video_id": video_db_id, "error": str(e)}


def get_video_metadata(video_id: str) -> Dict:
    """
    Get video metadata with fallback strategy

    Strategy (priority order):
    1. Try RapidAPI YouTube Media Downloader (bypasses bot detection, no cookies needed)
    2. Try YouTube Data API v3 (fast, reliable, no bot detection)
    3. Fallback to yt-dlp with cookies (requires manual cookie updates)
    """
    # Strategy 1: Try RapidAPI first (best for bypassing bot detection)
    if rapidapi_youtube_service.is_available():
        logger.info(f"Fetching metadata via RapidAPI for {video_id}")
        metadata = rapidapi_youtube_service.get_video_info(video_id)
        if metadata:
            logger.info(f"Successfully fetched metadata via RapidAPI for {video_id}")
            return metadata
        logger.warning(f"RapidAPI failed, trying YouTube Data API for {video_id}")

    # Strategy 2: Try YouTube Data API (free tier, reliable)
    if youtube_service.is_available():
        logger.info(f"Fetching metadata via YouTube Data API for {video_id}")
        metadata = youtube_service.get_video_metadata(video_id)
        if metadata:
            logger.info(f"Successfully fetched metadata via YouTube API for {video_id}")
            return metadata
        logger.warning(f"YouTube API failed, falling back to yt-dlp for {video_id}")

    # Strategy 3: Fallback to yt-dlp with cookies (requires manual updates)
    logger.info(f"Fetching metadata via yt-dlp (fallback) for {video_id}")
    cookies_file = get_fresh_cookies_file()

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        # Bypass bot detection
        'extractor_args': {'youtube': {'player_client': ['android', 'web']}},
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        }
    }

    # Add cookies if available
    if cookies_file and cookies_file.exists():
        ydl_opts['cookiefile'] = str(cookies_file)
        logger.info(f"Using cookies for metadata: {cookies_file}")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)

            return {
                'title': info.get('title', ''),
                'description': info.get('description', ''),
                'thumbnail': info.get('thumbnail', ''),
                'duration': info.get('duration', 0),
                'channel': info.get('uploader', ''),
            }
    except Exception as e:
        logger.error(f"Failed to get metadata for {video_id}: {e}")
        return {}


def download_audio(video_id: str) -> str:
    """Download audio from YouTube video for Whisper transcription

    Uses multiple strategies to bypass YouTube bot detection:
    1. Use cookies from host machine (updated by Get cookies.txt LOCALLY extension)
    2. Android/iOS/TV client impersonation
    3. OAuth authentication bypass
    """
    audio_path = TEMP_AUDIO_DIR / f"{video_id}.mp3"

    # Get cookies file from mounted directory
    cookies_file = get_fresh_cookies_file()

    # Strategy: Use cookies + android client for best success rate
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': str(TEMP_AUDIO_DIR / f'{video_id}.%(ext)s'),
        'quiet': False,  # Enable output for debugging
        'no_warnings': False,
        'verbose': False,
        # Critical: Use clients that bypass bot detection
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'ios', 'tv_embedded'],
                'skip': ['dash', 'hls'],  # Only need direct audio
            }
        },
        # Headers to impersonate mobile app
        'http_headers': {
            'User-Agent': 'com.google.android.youtube/19.09.37 (Linux; U; Android 14) gzip',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
        },
    }

    # Add cookies if available
    if cookies_file.exists():
        ydl_opts['cookiefile'] = str(cookies_file)
        logger.info(f"Using cookies for audio download: {cookies_file}")
    else:
        logger.warning(f"No cookies file found, audio download may fail")

    try:
        logger.info(f"Downloading audio for {video_id} using android_creator client")
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([f'https://www.youtube.com/watch?v={video_id}'])

        if audio_path.exists():
            file_size = audio_path.stat().st_size / (1024 * 1024)  # MB
            logger.info(f"Audio downloaded: {audio_path} ({file_size:.2f} MB)")
            return str(audio_path)
        else:
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

    except Exception as e:
        logger.error(f"Failed to download audio for {video_id}: {e}")
        raise


def transcribe_with_whisper(audio_file: str) -> List[Dict]:
    """Transcribe audio using OpenAI Whisper API

    Returns segments with text, start time, and duration.
    Compatible with OpenAI API v1.x
    """
    try:
        logger.info(f"Transcribing audio with Whisper: {audio_file}")

        with open(audio_file, 'rb') as f:
            # Use Whisper API with verbose_json format
            # Note: timestamp_granularities is only supported in API v1.14.0+
            transcript = openai_client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                response_format="verbose_json"
            )

        # Convert Whisper format to our format
        segments = []
        if hasattr(transcript, 'segments') and transcript.segments:
            # API returned segments with timestamps
            for segment in transcript.segments:
                segments.append({
                    'text': segment['text'].strip(),
                    'start': segment['start'],
                    'duration': segment['end'] - segment['start']
                })
        else:
            # Fallback: use the full text
            logger.warning("Whisper API did not return segments, using full text")
            segments.append({
                'text': transcript.text.strip(),
                'start': 0.0,
                'duration': 0.0
            })

        logger.info(f"Whisper transcription complete: {len(segments)} segments")
        return segments

    except Exception as e:
        logger.error(f"Whisper transcription failed: {e}")
        raise


def get_transcripts(video_id: str) -> List[Dict]:
    """
    Get transcripts with multi-level fallback strategy

    Strategy (priority order):
    1. Try RapidAPI (best for bypassing bot detection, no cookies needed)
    2. Try yt-dlp with android client (requires cookies for some videos)
    3. Fallback to youtube-transcript-api
    4. Fallback to Whisper transcription (requires audio download)
    """
    import json

    # Strategy 1: Try RapidAPI first (best option)
    if rapidapi_youtube_service.is_available():
        logger.info(f"Attempting to fetch subtitles via RapidAPI for {video_id}")

        # Get available subtitle languages
        available_langs = rapidapi_youtube_service.get_available_subtitles(video_id)

        if available_langs:
            # Try preferred languages in order
            for lang_code in ['en', 'zh-Hans', 'zh-Hant', 'zh']:
                matching_lang = next((l for l in available_langs if l['language'] == lang_code), None)
                if matching_lang:
                    segments = rapidapi_youtube_service.get_subtitles(video_id, lang_code)
                    if segments:
                        logger.info(f"Successfully fetched {len(segments)} segments via RapidAPI ({lang_code}) for {video_id}")
                        return segments

            # Try any available language
            if available_langs:
                first_lang = available_langs[0]['language']
                segments = rapidapi_youtube_service.get_subtitles(video_id, first_lang)
                if segments:
                    logger.info(f"Successfully fetched {len(segments)} segments via RapidAPI ({first_lang}) for {video_id}")
                    return segments

        logger.warning(f"RapidAPI subtitle extraction failed, trying yt-dlp for {video_id}")

    # Strategy 2: Try yt-dlp with android client and cookies
    cookies_file = COOKIES_DIR / "youtube.txt"

    ydl_opts = {
        'skip_download': True,
        'writesubtitles': True,
        'writeautomaticsub': True,
        'subtitleslangs': ['en', 'zh-Hans', 'zh-Hant', 'zh'],
        'subtitlesformat': 'json3',
        'quiet': False,
        'no_warnings': False,
        'verbose': False,
        # Critical: Use android client to bypass bot detection
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'ios', 'tv_embedded'],
                'skip': ['dash', 'hls'],
            }
        },
        # Impersonate Android YouTube app
        'http_headers': {
            'User-Agent': 'com.google.android.youtube/19.09.37 (Linux; U; Android 14) gzip',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
        }
    }

    # Add cookies if available
    if cookies_file.exists():
        ydl_opts['cookiefile'] = str(cookies_file)
        logger.info(f"Using cookies file: {cookies_file}")
    else:
        logger.warning(f"No cookies file found at {cookies_file}, proceeding without cookies")

    try:
        logger.info(f"Attempting to fetch subtitles with yt-dlp for {video_id}")

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)

            # Check if subtitles are available
            subtitles = info.get('subtitles', {})
            automatic_captions = info.get('automatic_captions', {})

            logger.info(f"Available subtitles: {list(subtitles.keys())}")
            logger.info(f"Available automatic captions: {list(automatic_captions.keys())}")

            # Try to get subtitles in order of preference
            transcript_data = None
            source_type = None

            # 1. Try manual subtitles (English)
            if 'en' in subtitles:
                for sub in subtitles['en']:
                    if sub.get('ext') == 'json3':
                        transcript_data = sub.get('data')
                        source_type = 'manual_en'
                        break

            # 2. Try manual subtitles (Chinese)
            if not transcript_data:
                for lang in ['zh-Hans', 'zh-Hant', 'zh']:
                    if lang in subtitles:
                        for sub in subtitles[lang]:
                            if sub.get('ext') == 'json3':
                                transcript_data = sub.get('data')
                                source_type = f'manual_{lang}'
                                break
                        if transcript_data:
                            break

            # 3. Try automatic captions (English)
            if not transcript_data and 'en' in automatic_captions:
                for sub in automatic_captions['en']:
                    if sub.get('ext') == 'json3':
                        transcript_data = sub.get('data')
                        source_type = 'auto_en'
                        break

            # 4. Try automatic captions (Chinese)
            if not transcript_data:
                for lang in ['zh-Hans', 'zh-Hant', 'zh']:
                    if lang in automatic_captions:
                        for sub in automatic_captions[lang]:
                            if sub.get('ext') == 'json3':
                                transcript_data = sub.get('data')
                                source_type = f'auto_{lang}'
                                break
                        if transcript_data:
                            break

            # 5. Try any available subtitle
            if not transcript_data:
                all_subs = {**subtitles, **automatic_captions}
                for lang, subs in all_subs.items():
                    for sub in subs:
                        if sub.get('ext') == 'json3':
                            transcript_data = sub.get('data')
                            source_type = f'fallback_{lang}'
                            break
                    if transcript_data:
                        break

            if not transcript_data:
                raise ValueError("No subtitles available for this video")

            logger.info(f"Using {source_type} subtitles for {video_id}")

            # Parse json3 format to our format
            segments = []
            if isinstance(transcript_data, str):
                transcript_data = json.loads(transcript_data)

            events = transcript_data.get('events', [])
            for event in events:
                segs = event.get('segs')
                if segs:
                    text = ''.join([s.get('utf8', '') for s in segs])
                    if text.strip():
                        segments.append({
                            'text': text.strip(),
                            'start': event.get('tStartMs', 0) / 1000.0,
                            'duration': event.get('dDurationMs', 0) / 1000.0
                        })

            logger.info(f"Got {len(segments)} subtitle segments for {video_id}")
            return segments

    except Exception as e:
        logger.error(f"yt-dlp subtitle extraction failed for {video_id}: {e}")

        # Strategy 3: Fallback to youtube-transcript-api
        logger.info(f"Fallback: Trying youtube-transcript-api for {video_id}")
        try:
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
            transcript = transcript_list.find_transcript(['en', 'zh-Hans', 'zh-Hant', 'zh'])
            transcript_data = transcript.fetch()
            logger.info(f"Got {len(transcript_data)} segments from youtube-transcript-api for {video_id}")
            return transcript_data
        except Exception as api_error:
            logger.error(f"youtube-transcript-api also failed for {video_id}: {api_error}")

            # Strategy 4: Fallback to Whisper transcription
            logger.info(f"Final fallback: Using Whisper transcription for {video_id}")
            audio_file = None
            try:
                # Download audio
                audio_file = download_audio(video_id)

                # Transcribe with Whisper
                segments = transcribe_with_whisper(audio_file)

                logger.info(f"Whisper transcription successful: {len(segments)} segments for {video_id}")
                return segments

            except Exception as whisper_error:
                logger.error(f"Whisper transcription also failed for {video_id}: {whisper_error}")
                raise ValueError(f"All transcription methods failed. Last error: {whisper_error}")

            finally:
                # Clean up audio file
                if audio_file and os.path.exists(audio_file):
                    try:
                        os.remove(audio_file)
                        logger.info(f"Cleaned up audio file: {audio_file}")
                    except Exception as cleanup_error:
                        logger.warning(f"Failed to clean up audio file {audio_file}: {cleanup_error}")


def chunk_transcripts(transcripts: List[Dict], chunk_size: int = 400, overlap: int = 50) -> List[Dict]:
    """
    Chunk transcripts into semantic blocks with overlap

    Args:
        transcripts: List of transcript segments with 'text', 'start', 'duration'
        chunk_size: Target tokens per chunk
        overlap: Overlap tokens between chunks

    Returns:
        List of chunks with 'text', 'start_time', 'end_time', 'token_count'
    """
    encoding = tiktoken.get_encoding("cl100k_base")
    chunks = []
    current_chunk = []
    current_tokens = 0
    chunk_start_time = 0

    for i, segment in enumerate(transcripts):
        text = segment['text'].strip()
        if not text:
            continue

        segment_tokens = len(encoding.encode(text))

        # Start new chunk if we exceed chunk_size
        if current_tokens + segment_tokens > chunk_size and current_chunk:
            # Save current chunk
            chunk_text = " ".join(current_chunk)
            chunk_end_time = segment['start']

            chunks.append({
                'text': chunk_text,
                'start_time': chunk_start_time,
                'end_time': chunk_end_time,
                'token_count': current_tokens
            })

            # Start new chunk with overlap
            # Keep last few segments for overlap
            overlap_segments = []
            overlap_tokens = 0
            for seg in reversed(current_chunk):
                seg_tokens = len(encoding.encode(seg))
                if overlap_tokens + seg_tokens <= overlap:
                    overlap_segments.insert(0, seg)
                    overlap_tokens += seg_tokens
                else:
                    break

            current_chunk = overlap_segments
            current_tokens = overlap_tokens
            chunk_start_time = segment['start']

        current_chunk.append(text)
        current_tokens += segment_tokens

        if i == 0:
            chunk_start_time = segment['start']

    # Add last chunk
    if current_chunk:
        chunk_text = " ".join(current_chunk)
        chunk_end_time = transcripts[-1]['start'] + transcripts[-1].get('duration', 0)

        chunks.append({
            'text': chunk_text,
            'start_time': chunk_start_time,
            'end_time': chunk_end_time,
            'token_count': current_tokens
        })

    return chunks


def generate_embeddings(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    """
    Generate vector embeddings using OpenAI API

    Args:
        texts: List of text strings
        batch_size: Number of texts to process in each batch

    Returns:
        List of embedding vectors
    """
    all_embeddings = []

    # Process in batches
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]

        try:
            response = openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=batch
            )

            embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(embeddings)

            logger.info(f"Generated embeddings for batch {i // batch_size + 1}/{(len(texts) + batch_size - 1) // batch_size}")

        except Exception as e:
            logger.error(f"Failed to generate embeddings for batch starting at {i}: {e}")
            raise

    return all_embeddings


@celery_app.task(bind=True, max_retries=3)
def index_video_with_client_subtitles_task(self, video_id: str, subtitles: List[Dict]):
    """
    Index a video using client-provided subtitles

    This task bypasses YouTube subtitle extraction and uses pre-extracted
    subtitles from the client browser.

    Args:
        video_id: UUID of the video in database
        subtitles: List of subtitle segments from client
            Format: [{"text": str, "start": float, "duration": float}, ...]
    """
    logger.info(f"Starting client-subtitle indexing for video {video_id}")
    logger.info(f"Received {len(subtitles)} subtitle segments from client")

    db = SyncSessionLocal()
    try:
        # Get video from database
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            raise ValueError(f"Video not found: {video_id}")

        logger.info(f"Processing video: {video.title} ({video.video_id})")

        # If no subtitles provided, fallback to server-side extraction
        if not subtitles or len(subtitles) == 0:
            logger.warning("No client subtitles provided, falling back to server-side extraction")
            # Call the original task
            return index_video_task.delay(str(video.id))

        # Step 1: Store transcripts in database
        logger.info(f"Storing {len(subtitles)} transcript segments...")
        for segment in subtitles:
            transcript = Transcript(
                video_id=video.id,
                text=segment['text'],
                start_time=segment['start'],
                end_time=segment['start'] + segment.get('duration', 0)
            )
            db.add(transcript)

        db.commit()
        logger.info("Transcripts stored successfully")

        # Step 2: Chunk transcripts
        logger.info("Chunking transcripts...")
        chunks = chunk_transcripts(subtitles, chunk_size=400, overlap=50)
        logger.info(f"Created {len(chunks)} chunks")

        # Step 3: Generate embeddings
        logger.info("Generating embeddings...")
        texts = [chunk['text'] for chunk in chunks]
        embeddings = generate_embeddings(texts)

        # Step 4: Store embeddings
        logger.info("Storing embeddings...")
        for chunk, embedding in zip(chunks, embeddings):
            # Find the corresponding transcript
            # Use the middle timestamp of the chunk
            mid_time = (chunk['start_time'] + chunk['end_time']) / 2
            transcript = db.query(Transcript).filter(
                Transcript.video_id == video.id,
                Transcript.start_time <= mid_time,
                Transcript.end_time >= mid_time
            ).first()

            if transcript:
                emb = Embedding(
                    transcript_id=transcript.id,
                    embedding=embedding,
                    chunk_text=chunk['text'],
                    chunk_index=chunks.index(chunk)
                )
                db.add(emb)

        db.commit()
        logger.info("Embeddings stored successfully")

        # Step 5: Update video status
        video.status = "ready"
        video.processed_at = datetime.utcnow()
        db.commit()

        logger.info(f"Video indexing completed successfully: {video.title}")

    except Exception as e:
        logger.error(f"Failed to index video {video_id}: {e}", exc_info=True)

        # Update video status to failed with user-friendly error
        try:
            video = db.query(Video).filter(Video.id == video_id).first()
            if video:
                friendly_error = format_error_for_user(str(e), include_technical=False)
                video.status = "failed"
                video.error_message = friendly_error["message"]
                db.commit()
        except Exception as update_error:
            logger.error(f"Failed to update video status: {update_error}")

        # Retry the task if retries are available
        raise self.retry(exc=e, countdown=60)

    finally:
        db.close()
