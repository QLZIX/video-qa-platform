#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Simple YouTube Data API v3 test"""
import os
import sys
from dotenv import load_dotenv
from googleapiclient.discovery import build

# Fix Windows console encoding
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Load environment variables
load_dotenv()

YOUTUBE_API_KEY = os.getenv('YOUTUBE_API_KEY')

print("="*60)
print("YouTube Data API v3 Test")
print("="*60)

if not YOUTUBE_API_KEY:
    print("[X] YOUTUBE_API_KEY not found in .env file")
    print("\nPlease add the following to .env:")
    print("YOUTUBE_API_KEY=your_api_key_here")
    exit(1)

print(f"[OK] API Key found: {YOUTUBE_API_KEY[:10]}...{YOUTUBE_API_KEY[-4:]}")

try:
    print("\n[*] Initializing YouTube API client...")
    youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    print("[OK] YouTube API client initialized")

    # Test video ID
    video_id = "dQw4w9WgXcQ"  # Rick Astley - Never Gonna Give You Up
    print(f"\n[*] Testing with video: {video_id}")

    # Request video metadata
    print("[*] Fetching video metadata...")
    request = youtube.videos().list(
        part='snippet,contentDetails,statistics',
        id=video_id
    )
    response = request.execute()

    if not response.get('items'):
        print(f"[X] Video {video_id} not found")
        exit(1)

    video_data = response['items'][0]
    snippet = video_data.get('snippet', {})
    content_details = video_data.get('contentDetails', {})
    statistics = video_data.get('statistics', {})

    print("\n" + "="*60)
    print("[OK] SUCCESS - Video Metadata Retrieved")
    print("="*60)
    print(f"Title: {snippet.get('title')}")
    print(f"Channel: {snippet.get('channelTitle')}")
    print(f"Duration: {content_details.get('duration')}")
    print(f"Views: {int(statistics.get('viewCount', 0)):,}")
    print(f"Likes: {int(statistics.get('likeCount', 0)):,}")
    print(f"Published: {snippet.get('publishedAt')}")
    print(f"Thumbnail: {snippet.get('thumbnails', {}).get('high', {}).get('url', '')}")
    print("="*60)

    print("\n[SUCCESS] YouTube Data API v3 is working correctly!")

except Exception as e:
    print(f"\n[X] Error: {e}")
    print("\nPossible issues:")
    print("1. Invalid API key")
    print("2. API not enabled in Google Cloud Console")
    print("3. Network connectivity issues")
    print("\nPlease check:")
    print("- API Key: https://console.cloud.google.com/apis/credentials")
    print("- Enable API: https://console.cloud.google.com/apis/library/youtube.googleapis.com")
    exit(1)
