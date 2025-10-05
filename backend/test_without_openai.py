"""
测试脚本：在不使用 OpenAI API 的情况下测试系统各组件

测试内容：
1. YouTube 视频元数据提取
2. YouTube 字幕提取
3. 文本分块处理
4. 数据库操作

不测试：OpenAI API（embeddings 和 GPT）
"""

import sys
import asyncio
from datetime import datetime

# YouTube 相关
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi

# 文本处理
import tiktoken

# 数据库
from sqlalchemy import select, func
from app.db.database import AsyncSessionLocal
from app.models.orm import Video, Transcript

# 颜色输出
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_success(msg):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_info(msg):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

def print_warning(msg):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")


# 测试 1: YouTube 视频元数据提取
def test_video_metadata(video_id: str):
    """测试 yt-dlp 获取视频元数据"""
    print("\n" + "="*60)
    print("测试 1: YouTube 视频元数据提取 (yt-dlp)")
    print("="*60)

    try:
        print_info(f"正在获取视频元数据: {video_id}")

        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)

            metadata = {
                'title': info.get('title', ''),
                'description': info.get('description', '')[:200] + '...' if info.get('description') else '',
                'thumbnail': info.get('thumbnail', ''),
                'duration': info.get('duration', 0),
                'channel': info.get('uploader', ''),
            }

            print_success("元数据获取成功！")
            print(f"  标题: {metadata['title']}")
            print(f"  频道: {metadata['channel']}")
            print(f"  时长: {metadata['duration']} 秒 ({metadata['duration']//60} 分钟)")
            print(f"  缩略图: {metadata['thumbnail'][:60]}...")
            print(f"  描述: {metadata['description']}")

            return metadata

    except Exception as e:
        print_error(f"元数据获取失败: {e}")
        return None


# 测试 2: YouTube 字幕提取
def test_transcript_extraction(video_id: str):
    """测试 youtube-transcript-api 获取字幕"""
    print("\n" + "="*60)
    print("测试 2: YouTube 字幕提取 (youtube-transcript-api)")
    print("="*60)

    try:
        print_info(f"正在获取字幕: {video_id}")

        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)

        print_success(f"字幕获取成功！共 {len(transcript_list)} 个片段")

        # 显示前 3 个片段
        print("\n前 3 个字幕片段示例:")
        for i, segment in enumerate(transcript_list[:3]):
            print(f"  [{i+1}] {segment['start']:.1f}s - {segment['text']}")

        # 计算总字符数
        total_chars = sum(len(seg['text']) for seg in transcript_list)
        print(f"\n字幕统计:")
        print(f"  片段数: {len(transcript_list)}")
        print(f"  总字符数: {total_chars}")
        print(f"  平均每片段字符数: {total_chars // len(transcript_list)}")

        return transcript_list

    except Exception as e:
        print_error(f"字幕获取失败: {e}")
        print_warning("提示: 此视频可能没有字幕，请尝试其他有字幕的视频")
        return None


# 测试 3: 文本分块处理
def test_text_chunking(transcripts, chunk_size=400, overlap=50):
    """测试文本分块算法"""
    print("\n" + "="*60)
    print("测试 3: 文本分块处理")
    print("="*60)

    if not transcripts:
        print_error("没有字幕数据可供分块")
        return None

    try:
        print_info(f"正在进行文本分块 (块大小: {chunk_size} tokens, 重叠: {overlap} tokens)")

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

            # 如果超过块大小，保存当前块
            if current_tokens + segment_tokens > chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunk_end_time = segment['start']

                chunks.append({
                    'text': chunk_text,
                    'start_time': chunk_start_time,
                    'end_time': chunk_end_time,
                    'token_count': current_tokens
                })

                # 开始新块，保留重叠部分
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

        # 保存最后一个块
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunk_end_time = transcripts[-1]['start'] + transcripts[-1].get('duration', 0)

            chunks.append({
                'text': chunk_text,
                'start_time': chunk_start_time,
                'end_time': chunk_end_time,
                'token_count': current_tokens
            })

        print_success(f"文本分块完成！共生成 {len(chunks)} 个块")

        # 显示统计信息
        total_tokens = sum(c['token_count'] for c in chunks)
        avg_tokens = total_tokens // len(chunks) if chunks else 0

        print(f"\n分块统计:")
        print(f"  块数量: {len(chunks)}")
        print(f"  总 tokens: {total_tokens}")
        print(f"  平均每块 tokens: {avg_tokens}")
        print(f"  最小块: {min(c['token_count'] for c in chunks)} tokens")
        print(f"  最大块: {max(c['token_count'] for c in chunks)} tokens")

        # 显示第一个块的示例
        if chunks:
            print(f"\n第一个块示例:")
            print(f"  时间范围: {chunks[0]['start_time']:.1f}s - {chunks[0]['end_time']:.1f}s")
            print(f"  Tokens: {chunks[0]['token_count']}")
            print(f"  内容: {chunks[0]['text'][:150]}...")

        return chunks

    except Exception as e:
        print_error(f"文本分块失败: {e}")
        return None


# 测试 4: 数据库操作
async def test_database_operations(video_id: str, metadata: dict, chunks: list):
    """测试数据库写入和查询"""
    print("\n" + "="*60)
    print("测试 4: 数据库操作")
    print("="*60)

    try:
        print_info("正在测试数据库连接和操作...")

        async with AsyncSessionLocal() as session:
            # 检查视频是否已存在
            result = await session.execute(
                select(Video).where(Video.video_id == video_id)
            )
            existing_video = result.scalar_one_or_none()

            if existing_video:
                print_warning(f"视频已存在于数据库中 (ID: {existing_video.id})")
                video = existing_video
            else:
                # 创建新视频记录
                video = Video(
                    video_id=video_id,
                    title=metadata.get('title', 'Test Video'),
                    description=metadata.get('description', ''),
                    thumbnail_url=metadata.get('thumbnail', ''),
                    duration=metadata.get('duration', 0),
                    channel_name=metadata.get('channel', ''),
                    status='processing',
                    created_at=datetime.utcnow()
                )
                session.add(video)
                await session.flush()
                print_success(f"视频记录创建成功 (ID: {video.id})")

            # 清除旧的 transcripts（如果存在）
            await session.execute(
                select(Transcript).where(Transcript.video_id == video.id)
            )
            existing_transcripts = result.scalars().all()
            if existing_transcripts:
                print_info(f"清除 {len(existing_transcripts)} 条旧的字幕记录...")
                for t in existing_transcripts:
                    await session.delete(t)

            # 写入字幕块（不包含 embeddings）
            print_info(f"正在写入 {len(chunks)} 个字幕块...")

            for i, chunk in enumerate(chunks[:5]):  # 只写入前 5 个块作为测试
                transcript = Transcript(
                    video_id=video.id,
                    text=chunk['text'],
                    start_time=chunk['start_time'],
                    end_time=chunk['end_time'],
                    chunk_index=i,
                    token_count=chunk['token_count']
                )
                session.add(transcript)

            await session.commit()
            print_success(f"成功写入 5 个字幕块到数据库")

            # 验证数据
            count_result = await session.execute(
                select(func.count()).select_from(Transcript).where(Transcript.video_id == video.id)
            )
            count = count_result.scalar()

            print_success(f"数据库验证: 视频 {video.video_id} 有 {count} 条字幕记录")

            return True

    except Exception as e:
        print_error(f"数据库操作失败: {e}")
        import traceback
        traceback.print_exc()
        return False


# 主测试函数
async def run_tests(video_id: str):
    """运行所有测试"""
    print("\n" + "="*60)
    print("系统组件测试 (不包含 OpenAI API)")
    print("="*60)
    print(f"测试视频 ID: {video_id}")
    print(f"视频链接: https://www.youtube.com/watch?v={video_id}")

    # 测试 1: 视频元数据
    metadata = test_video_metadata(video_id)
    if not metadata:
        print_error("\n❌ 测试失败: 无法获取视频元数据")
        print_warning("提示: 可能是网络问题或视频 ID 不正确")
        return False

    # 测试 2: 字幕提取
    transcripts = test_transcript_extraction(video_id)
    if not transcripts:
        print_error("\n❌ 测试失败: 无法获取视频字幕")
        print_warning("提示: 请使用有字幕的视频")
        return False

    # 测试 3: 文本分块
    chunks = test_text_chunking(transcripts)
    if not chunks:
        print_error("\n❌ 测试失败: 文本分块失败")
        return False

    # 测试 4: 数据库操作
    db_success = await test_database_operations(video_id, metadata, chunks)
    if not db_success:
        print_error("\n❌ 测试失败: 数据库操作失败")
        return False

    # 所有测试通过
    print("\n" + "="*60)
    print_success("✓ 所有测试通过！")
    print("="*60)
    print("\n总结:")
    print_success("1. ✓ YouTube 元数据提取正常")
    print_success("2. ✓ YouTube 字幕提取正常")
    print_success("3. ✓ 文本分块算法正常")
    print_success("4. ✓ 数据库操作正常")
    print("\n" + Colors.YELLOW + "下一步:" + Colors.END)
    print("  充值 OpenAI API 后，系统即可完整运行")
    print("  - Embeddings 生成 (向量化)")
    print("  - GPT-4 问答")

    return True


if __name__ == "__main__":
    # 默认测试视频（一个短视频，有英文字幕）
    default_video_id = "dQw4w9WgXcQ"  # Rick Astley - Never Gonna Give You Up

    if len(sys.argv) > 1:
        video_id = sys.argv[1]
    else:
        video_id = default_video_id
        print_info(f"使用默认测试视频: {video_id}")
        print_info("你也可以指定其他视频: python test_without_openai.py YOUR_VIDEO_ID")

    # 运行测试
    asyncio.run(run_tests(video_id))
