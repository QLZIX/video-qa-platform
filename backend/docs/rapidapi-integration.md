# RapidAPI YouTube Media Downloader Integration

## Overview

This project integrates RapidAPI's YouTube Media Downloader API to bypass YouTube's bot detection mechanisms. This provides a more reliable alternative to cookies-based authentication for fetching video metadata and subtitles.

## Architecture

### Fallback Strategy (Priority Order)

The system uses a multi-level fallback strategy to ensure maximum reliability:

1. **RapidAPI YouTube Media Downloader** (Primary)
   - ✅ No cookies required
   - ✅ Bypasses bot detection automatically
   - ✅ Commercial API with SLA guarantees
   - ⚠️ Requires paid API subscription

2. **YouTube Data API v3** (Secondary)
   - ✅ Free tier available (10,000 units/day)
   - ✅ Official Google API, very reliable
   - ❌ Cannot fetch subtitle content (only metadata)
   - ❌ Limited quota

3. **yt-dlp with Cookies** (Tertiary)
   - ✅ Free and open source
   - ⚠️ Requires manual cookie updates
   - ⚠️ May fail with bot detection
   - ⚠️ Cookies expire periodically

4. **youtube-transcript-api** (Quaternary)
   - ✅ Free, direct subtitle access
   - ⚠️ May fail with bot detection
   - ❌ Subtitles only, no video metadata

5. **OpenAI Whisper** (Final Fallback)
   - ✅ Always works if audio download succeeds
   - ❌ Expensive (audio transcription costs)
   - ❌ Slow (requires audio download + transcription)

## Setup

### 1. Get RapidAPI Key

1. Visit [RapidAPI YouTube Media Downloader](https://rapidapi.com/DataFanatic/api/youtube-media-downloader)
2. Subscribe to a plan (Free tier or Paid tier)
3. Copy your API key from the dashboard

### 2. Configure Environment Variables

Add to your `.env` file:

```bash
# RapidAPI Configuration
RAPIDAPI_KEY=your-rapidapi-key-here
RAPIDAPI_HOST=youtube-media-downloader.p.rapidapi.com
```

### 3. Update Configuration

The configuration is automatically loaded from environment variables in `app/config.py`:

```python
# RapidAPI (YouTube Media Downloader)
rapidapi_key: Optional[str] = None
rapidapi_host: str = "youtube-media-downloader.p.rapidapi.com"
```

## Usage

### Automatic Fallback

The system automatically uses RapidAPI when available. No code changes needed:

```python
# In app/tasks/indexing.py

# Metadata fetching (auto-fallback)
metadata = get_video_metadata(video_id)

# Subtitle fetching (auto-fallback)
subtitles = get_transcripts(video_id)
```

### Manual Service Usage

You can also use the RapidAPI service directly:

```python
from app.services.rapidapi_youtube_service import rapidapi_youtube_service

# Check if service is available
if rapidapi_youtube_service.is_available():
    # Get video info
    info = rapidapi_youtube_service.get_video_info(video_id)

    # Get available subtitle languages
    langs = rapidapi_youtube_service.get_available_subtitles(video_id)

    # Get subtitles for specific language
    subtitles = rapidapi_youtube_service.get_subtitles(video_id, lang='en')
```

## API Endpoints Used

### 1. Video Information
- **Endpoint**: `/v2/video/info`
- **Purpose**: Get video metadata (title, thumbnail, duration, etc.)
- **Fallback**: YouTube Data API → yt-dlp

### 2. Subtitle List
- **Endpoint**: `/v2/video/subtitles/list`
- **Purpose**: Get available subtitle languages
- **Fallback**: yt-dlp subtitle detection

### 3. Subtitle Content
- **Endpoint**: `/v2/video/subtitles`
- **Purpose**: Download subtitle content for specific language
- **Fallback**: yt-dlp → youtube-transcript-api → Whisper

## Cost Optimization

### RapidAPI Pricing Tiers

Check current pricing at: https://rapidapi.com/DataFanatic/api/youtube-media-downloader/pricing

**Recommended Strategy:**
- Use RapidAPI for videos that fail with free methods
- Monitor API usage to stay within quota
- Configure quota alerts in RapidAPI dashboard

### Quota Management

The system automatically falls back to free methods when:
- RapidAPI key is not configured
- RapidAPI quota is exceeded (returns error)
- RapidAPI service is unavailable

## Monitoring

### Logging

All fallback attempts are logged with priority information:

```
INFO: Fetching metadata via RapidAPI for dQw4w9WgXcQ
INFO: Successfully fetched metadata via RapidAPI for dQw4w9WgXcQ

# On RapidAPI failure:
WARNING: RapidAPI failed, trying YouTube Data API for dQw4w9WgXcQ
INFO: Successfully fetched metadata via YouTube API for dQw4w9WgXcQ
```

### Error Handling

The service gracefully degrades:
1. RapidAPI error → Log warning, try next method
2. All methods fail → Return user-friendly error message
3. No impact on existing cookie-based workflow

## Troubleshooting

### RapidAPI Not Working

**Check:**
1. API key is correctly set in `.env`
2. API subscription is active on RapidAPI dashboard
3. Quota is not exceeded
4. Network connectivity to RapidAPI servers

**Debug:**
```python
from app.services.rapidapi_youtube_service import rapidapi_youtube_service

# Check service status
print(f"Available: {rapidapi_youtube_service.is_available()}")
print(f"API Key: {rapidapi_youtube_service.api_key[:10]}...")
```

### Fallback Always Used

If RapidAPI is never used, check:
1. Environment variable naming: `RAPIDAPI_KEY` (not `RAPID_API_KEY`)
2. .env file is in correct location (`backend/.env`)
3. Application was restarted after adding env vars

## Migration from Cookies-Only

### Before (Cookies Required)
```python
# Required manual cookie updates
# Cookies expire every few weeks
# Bot detection failures common
```

### After (RapidAPI Primary)
```python
# No cookie updates needed
# Automatic bot detection bypass
# Cookies as backup only
```

### Backward Compatibility

✅ Existing cookie-based workflow still works
✅ No breaking changes to API
✅ Optional opt-in to RapidAPI

## Benefits

1. **Reliability**: Commercial API with SLA guarantees
2. **Maintenance**: No manual cookie updates required
3. **Bot Detection**: Automatically bypassed by RapidAPI
4. **Scalability**: Handle high volume without rate limits
5. **Fallback**: Graceful degradation to free methods

## API Documentation

For complete RapidAPI documentation, visit:
https://rapidapi.com/DataFanatic/api/youtube-media-downloader

## Support

- RapidAPI Issues: Contact RapidAPI support
- Integration Issues: Check application logs
- Fallback Issues: Verify YouTube Data API key and cookies
