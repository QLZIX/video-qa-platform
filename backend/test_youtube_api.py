#!/usr/bin/env python3
"""
Test YouTube Data API v3 integration

This script tests:
1. YouTube API authentication
2. Video metadata retrieval
3. Captions availability check
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.youtube_service import youtube_service
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_api_availability():
    """Test if YouTube API is available"""
    print("\n" + "="*60)
    print("TEST 1: YouTube Data API Availability")
    print("="*60)

    if youtube_service.is_available():
        print("✅ YouTube Data API is available and initialized")
        return True
    else:
        print("❌ YouTube Data API is NOT available")
        print("   Please check YOUTUBE_API_KEY in .env file")
        return False


def test_video_metadata(video_id: str = "dQw4w9WgXcQ"):
    """Test video metadata retrieval"""
    print("\n" + "="*60)
    print(f"TEST 2: Video Metadata Retrieval - {video_id}")
    print("="*60)

    metadata = youtube_service.get_video_metadata(video_id)

    if metadata:
        print("✅ Successfully retrieved metadata:")
        print(f"   Title: {metadata.get('title')}")
        print(f"   Channel: {metadata.get('channel')}")
        print(f"   Duration: {metadata.get('duration')} seconds")
        print(f"   Views: {metadata.get('view_count'):,}")
        print(f"   Likes: {metadata.get('like_count'):,}")
        print(f"   Published: {metadata.get('published_at')}")
        print(f"   Thumbnail: {metadata.get('thumbnail')[:60]}...")
        return True
    else:
        print(f"❌ Failed to retrieve metadata for video {video_id}")
        return False


def test_captions_list(video_id: str = "dQw4w9WgXcQ"):
    """Test captions listing"""
    print("\n" + "="*60)
    print(f"TEST 3: Captions Availability - {video_id}")
    print("="*60)

    captions = youtube_service.get_captions_list(video_id)

    if captions:
        print(f"✅ Found {len(captions)} caption track(s):")
        for i, caption in enumerate(captions, 1):
            print(f"   {i}. Language: {caption['language']}")
            print(f"      Name: {caption['name']}")
            print(f"      Type: {caption['track_kind']}")
            print(f"      Auto-synced: {caption['is_auto_synced']}")
        return True
    else:
        print("⚠️  No captions found or cannot access captions")
        print("   Note: Caption content requires OAuth (not available with API key only)")
        return False


def test_video_availability(video_id: str = "dQw4w9WgXcQ"):
    """Test video availability check"""
    print("\n" + "="*60)
    print(f"TEST 4: Video Availability Check - {video_id}")
    print("="*60)

    is_available = youtube_service.check_video_availability(video_id)

    if is_available:
        print(f"✅ Video {video_id} is available and accessible")
        return True
    else:
        print(f"❌ Video {video_id} is not available or private")
        return False


def test_multiple_videos():
    """Test with multiple video IDs"""
    print("\n" + "="*60)
    print("TEST 5: Multiple Videos Test")
    print("="*60)

    test_videos = [
        ("dQw4w9WgXcQ", "Rick Astley - Never Gonna Give You Up"),
        ("jNQXAC9IVRw", "Me at the zoo (First YouTube video)"),
        ("9bZkp7q19f0", "PSY - Gangnam Style"),
    ]

    results = []
    for video_id, title in test_videos:
        print(f"\nTesting: {title} ({video_id})")
        metadata = youtube_service.get_video_metadata(video_id)
        if metadata:
            print(f"  ✅ Title: {metadata.get('title')}")
            print(f"  ✅ Duration: {metadata.get('duration')}s")
            results.append(True)
        else:
            print(f"  ❌ Failed to retrieve metadata")
            results.append(False)

    success_rate = sum(results) / len(results) * 100
    print(f"\nSuccess Rate: {success_rate:.0f}% ({sum(results)}/{len(results)})")
    return all(results)


def main():
    """Run all tests"""
    print("\n" + "🧪 " + "="*58)
    print("    YouTube Data API v3 Integration Test Suite")
    print("="*60)

    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv()

    results = []

    # Test 1: API Availability
    results.append(test_api_availability())

    if not results[0]:
        print("\n❌ Cannot proceed without API access. Please configure YOUTUBE_API_KEY in .env")
        sys.exit(1)

    # Test 2: Video Metadata
    results.append(test_video_metadata("dQw4w9WgXcQ"))

    # Test 3: Captions List
    results.append(test_captions_list("dQw4w9WgXcQ"))

    # Test 4: Video Availability
    results.append(test_video_availability("dQw4w9WgXcQ"))

    # Test 5: Multiple Videos
    results.append(test_multiple_videos())

    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)

    test_names = [
        "API Availability",
        "Video Metadata",
        "Captions List",
        "Video Availability",
        "Multiple Videos"
    ]

    for i, (name, result) in enumerate(zip(test_names, results), 1):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{i}. {name:<25} {status}")

    success_rate = sum(results) / len(results) * 100
    print(f"\nOverall Success Rate: {success_rate:.0f}% ({sum(results)}/{len(results)})")

    if success_rate == 100:
        print("\n🎉 All tests passed! YouTube Data API v3 is working correctly.")
    elif success_rate >= 80:
        print("\n⚠️  Most tests passed. Some features may have limitations.")
    else:
        print("\n❌ Multiple tests failed. Please check your API configuration.")

    print("="*60 + "\n")


if __name__ == "__main__":
    main()
