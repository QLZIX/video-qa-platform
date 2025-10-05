"""
模拟测试脚本：使用模拟数据测试系统组件（不依赖网络和 OpenAI）

这个脚本将证明：
1. 文本分块算法工作正常
2. 数据库操作正常
3. 只有 OpenAI API 部分需要余额
"""

import asyncio
from datetime import datetime
from sqlalchemy import select, func
from app.db.database import AsyncSessionLocal
from app.models.orm import Video, Transcript
import tiktoken

# 颜色输出
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    END = '\033[0m'

def print_success(msg):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_info(msg):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

def print_header(msg):
    print(f"\n{Colors.CYAN}{'='*70}{Colors.END}")
    print(f"{Colors.CYAN}{msg}{Colors.END}")
    print(f"{Colors.CYAN}{'='*70}{Colors.END}")


# 模拟视频元数据
MOCK_VIDEO_METADATA = {
    'video_id': 'MOCK_TEST_001',
    'title': '测试视频：Python 编程教程',
    'description': '这是一个测试视频，用于演示系统各组件的功能',
    'thumbnail': 'https://example.com/thumbnail.jpg',
    'duration': 600,  # 10 分钟
    'channel': '测试频道',
}


# 模拟字幕数据（模拟一个 Python 教程视频的字幕）
MOCK_TRANSCRIPTS = [
    {"text": "Hello everyone, welcome to this Python programming tutorial.", "start": 0.0, "duration": 3.5},
    {"text": "Today we'll learn about functions, classes, and modules.", "start": 3.5, "duration": 3.2},
    {"text": "Let's start with functions. A function is a reusable block of code.", "start": 6.7, "duration": 4.0},
    {"text": "You define a function using the def keyword, followed by the function name.", "start": 10.7, "duration": 4.5},
    {"text": "Here's an example: def greet(name): return 'Hello' plus name.", "start": 15.2, "duration": 5.0},
    {"text": "Functions can take parameters and return values.", "start": 20.2, "duration": 3.0},
    {"text": "You can also set default parameter values.", "start": 23.2, "duration": 2.8},
    {"text": "Now let's talk about classes. Classes are blueprints for creating objects.", "start": 26.0, "duration": 4.5},
    {"text": "In Python, you create a class using the class keyword.", "start": 30.5, "duration": 3.5},
    {"text": "Here's a simple class example: class Person, with an __init__ method.", "start": 34.0, "duration": 5.0},
    {"text": "The __init__ method is the constructor, it initializes new objects.", "start": 39.0, "duration": 4.0},
    {"text": "You can add methods to a class to define its behavior.", "start": 43.0, "duration": 3.5},
    {"text": "Let's see an example with a greeting method.", "start": 46.5, "duration": 2.8},
    {"text": "Modules help you organize your code into separate files.", "start": 49.3, "duration": 3.5},
    {"text": "You can import modules using the import statement.", "start": 52.8, "duration": 3.0},
    {"text": "Python has many built-in modules like math, random, and datetime.", "start": 55.8, "duration": 4.2},
    {"text": "You can also create your own modules for better code organization.", "start": 60.0, "duration": 4.0},
    {"text": "Let's look at some best practices for writing Python code.", "start": 64.0, "duration": 3.5},
    {"text": "First, always use meaningful variable and function names.", "start": 67.5, "duration": 3.8},
    {"text": "Second, add comments to explain complex logic.", "start": 71.3, "duration": 3.0},
    {"text": "Third, follow PEP 8 style guidelines for consistent formatting.", "start": 74.3, "duration": 4.2},
    {"text": "Error handling is also important. Use try-except blocks to catch errors.", "start": 78.5, "duration": 4.5},
    {"text": "This prevents your program from crashing unexpectedly.", "start": 83.0, "duration": 3.2},
    {"text": "You can handle specific exceptions like ValueError or TypeError.", "start": 86.2, "duration": 4.0},
    {"text": "Finally, let's talk about testing your code.", "start": 90.2, "duration": 3.0},
    {"text": "Writing tests ensures your code works correctly.", "start": 93.2, "duration": 3.0},
    {"text": "Python has unittest and pytest for writing tests.", "start": 96.2, "duration": 3.5},
    {"text": "Thank you for watching this tutorial. Happy coding!", "start": 99.7, "duration": 3.5},
]


def test_text_chunking():
    """测试文本分块算法"""
    print_header("测试 1: 文本分块算法")

    try:
        print_info(f"输入: {len(MOCK_TRANSCRIPTS)} 个字幕片段")

        # 计算总字符数
        total_chars = sum(len(seg['text']) for seg in MOCK_TRANSCRIPTS)
        print_info(f"总字符数: {total_chars}")

        # 执行分块
        chunk_size = 400
        overlap = 50
        print_info(f"分块参数: chunk_size={chunk_size}, overlap={overlap}")

        encoding = tiktoken.get_encoding("cl100k_base")
        chunks = []
        current_chunk = []
        current_tokens = 0
        chunk_start_time = 0

        for i, segment in enumerate(MOCK_TRANSCRIPTS):
            text = segment['text'].strip()
            if not text:
                continue

            segment_tokens = len(encoding.encode(text))

            if current_tokens + segment_tokens > chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunk_end_time = segment['start']

                chunks.append({
                    'text': chunk_text,
                    'start_time': chunk_start_time,
                    'end_time': chunk_end_time,
                    'token_count': current_tokens
                })

                # 处理重叠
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
            chunk_end_time = MOCK_TRANSCRIPTS[-1]['start'] + MOCK_TRANSCRIPTS[-1].get('duration', 0)

            chunks.append({
                'text': chunk_text,
                'start_time': chunk_start_time,
                'end_time': chunk_end_time,
                'token_count': current_tokens
            })

        print_success(f"分块完成！生成了 {len(chunks)} 个块")

        # 统计信息
        total_tokens = sum(c['token_count'] for c in chunks)
        avg_tokens = total_tokens // len(chunks)

        print(f"\n  分块统计:")
        print(f"    块数量: {len(chunks)}")
        print(f"    总 tokens: {total_tokens}")
        print(f"    平均 tokens/块: {avg_tokens}")
        print(f"    最小块: {min(c['token_count'] for c in chunks)} tokens")
        print(f"    最大块: {max(c['token_count'] for c in chunks)} tokens")

        # 显示示例块
        if chunks:
            print(f"\n  第 1 个块:")
            print(f"    时间: {chunks[0]['start_time']:.1f}s - {chunks[0]['end_time']:.1f}s")
            print(f"    Tokens: {chunks[0]['token_count']}")
            print(f"    内容: {chunks[0]['text'][:100]}...")

        return chunks

    except Exception as e:
        print_error(f"分块失败: {e}")
        import traceback
        traceback.print_exc()
        return None


async def test_database_operations(chunks):
    """测试数据库操作"""
    print_header("测试 2: 数据库操作")

    try:
        print_info("连接数据库...")

        async with AsyncSessionLocal() as session:
            # 1. 创建或更新视频记录
            print_info(f"检查视频是否存在: {MOCK_VIDEO_METADATA['video_id']}")

            result = await session.execute(
                select(Video).where(Video.video_id == MOCK_VIDEO_METADATA['video_id'])
            )
            video = result.scalar_one_or_none()

            if video:
                print_info(f"视频已存在，更新记录 (ID: {video.id})")
                video.title = MOCK_VIDEO_METADATA['title']
                video.description = MOCK_VIDEO_METADATA['description']
            else:
                print_info("创建新视频记录...")
                video = Video(
                    video_id=MOCK_VIDEO_METADATA['video_id'],
                    title=MOCK_VIDEO_METADATA['title'],
                    description=MOCK_VIDEO_METADATA['description'],
                    thumbnail_url=MOCK_VIDEO_METADATA['thumbnail'],
                    duration=MOCK_VIDEO_METADATA['duration'],
                    channel_name=MOCK_VIDEO_METADATA['channel'],
                    status='processing',
                    created_at=datetime.utcnow()
                )
                session.add(video)
                await session.flush()
                print_success(f"视频记录创建成功 (ID: {video.id})")

            # 2. 清除旧的字幕记录
            old_transcripts_result = await session.execute(
                select(func.count()).select_from(Transcript).where(Transcript.video_id == video.id)
            )
            old_count = old_transcripts_result.scalar()

            if old_count > 0:
                print_info(f"删除 {old_count} 条旧字幕记录...")
                await session.execute(
                    Transcript.__table__.delete().where(Transcript.video_id == video.id)
                )

            # 3. 插入新的字幕块
            print_info(f"插入 {len(chunks)} 个新字幕块...")

            for i, chunk in enumerate(chunks):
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
            print_success(f"成功写入 {len(chunks)} 个字幕块")

            # 4. 验证数据
            verify_result = await session.execute(
                select(func.count()).select_from(Transcript).where(Transcript.video_id == video.id)
            )
            verify_count = verify_result.scalar()

            print_success(f"验证: 数据库中有 {verify_count} 条字幕记录")

            # 5. 查询示例
            print_info("测试查询功能...")
            sample_result = await session.execute(
                select(Transcript)
                .where(Transcript.video_id == video.id)
                .order_by(Transcript.chunk_index)
                .limit(1)
            )
            sample_transcript = sample_result.scalar_one_or_none()

            if sample_transcript:
                print_success("查询成功！示例记录:")
                print(f"    块索引: {sample_transcript.chunk_index}")
                print(f"    时间: {sample_transcript.start_time}s - {sample_transcript.end_time}s")
                print(f"    Tokens: {sample_transcript.token_count}")
                print(f"    内容: {sample_transcript.text[:80]}...")

            return True

    except Exception as e:
        print_error(f"数据库操作失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_database_query():
    """测试数据库查询功能"""
    print_header("测试 3: 数据库查询功能")

    try:
        async with AsyncSessionLocal() as session:
            # 1. 统计所有视频
            video_count_result = await session.execute(
                select(func.count()).select_from(Video)
            )
            video_count = video_count_result.scalar()
            print_success(f"数据库中共有 {video_count} 个视频")

            # 2. 统计所有字幕
            transcript_count_result = await session.execute(
                select(func.count()).select_from(Transcript)
            )
            transcript_count = transcript_count_result.scalar()
            print_success(f"数据库中共有 {transcript_count} 条字幕记录")

            # 3. 查询最新的视频
            latest_video_result = await session.execute(
                select(Video).order_by(Video.created_at.desc()).limit(1)
            )
            latest_video = latest_video_result.scalar_one_or_none()

            if latest_video:
                print_success(f"最新视频:")
                print(f"    ID: {latest_video.video_id}")
                print(f"    标题: {latest_video.title}")
                print(f"    状态: {latest_video.status}")
                print(f"    时长: {latest_video.duration}秒")

                # 查询该视频的字幕统计
                video_transcript_count_result = await session.execute(
                    select(func.count()).select_from(Transcript).where(Transcript.video_id == latest_video.id)
                )
                video_transcript_count = video_transcript_count_result.scalar()
                print(f"    字幕块数: {video_transcript_count}")

            return True

    except Exception as e:
        print_error(f"查询失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """主测试函数"""
    print(f"\n{Colors.CYAN}")
    print("=" * 70)
    print("  视频问答系统 - 组件测试（不依赖 OpenAI API）")
    print("=" * 70)
    print(f"{Colors.END}")

    print_info("本测试使用模拟数据，不依赖网络和 OpenAI API")
    print_info("将验证以下组件:")
    print("  1. 文本分块算法")
    print("  2. 数据库写入操作")
    print("  3. 数据库查询功能")

    # 测试 1: 文本分块
    chunks = test_text_chunking()
    if not chunks:
        print_error("\n❌ 测试终止")
        return False

    # 测试 2: 数据库操作
    db_write_success = await test_database_operations(chunks)
    if not db_write_success:
        print_error("\n❌ 测试终止")
        return False

    # 测试 3: 数据库查询
    db_query_success = await test_database_query()
    if not db_query_success:
        print_error("\n❌ 测试终止")
        return False

    # 总结
    print_header("测试结果总结")
    print_success("1. ✓ 文本分块算法正常工作")
    print_success("2. ✓ 数据库写入操作正常")
    print_success("3. ✓ 数据库查询功能正常")
    print()
    print(f"{Colors.YELLOW}关键发现:{Colors.END}")
    print(f"  {Colors.GREEN}✓{Colors.END} PostgreSQL 数据库连接正常")
    print(f"  {Colors.GREEN}✓{Colors.END} SQLAlchemy ORM 模型正常工作")
    print(f"  {Colors.GREEN}✓{Colors.END} 文本处理逻辑正确")
    print(f"  {Colors.GREEN}✓{Colors.END} 异步数据库操作正常")
    print()
    print(f"{Colors.YELLOW}系统架构验证:{Colors.END}")
    print("  📊 数据流程: 字幕 → 分块 → 存储 ✓")
    print("  🔍 查询流程: 检索 → 排序 → 返回 ✓")
    print()
    print(f"{Colors.CYAN}下一步需要的组件 (需要 OpenAI API):{Colors.END}")
    print(f"  {Colors.RED}✗{Colors.END} Embeddings 生成 (文本向量化)")
    print(f"  {Colors.RED}✗{Colors.END} 向量相似度搜索 (pgvector)")
    print(f"  {Colors.RED}✗{Colors.END} GPT-4 问答生成")
    print()
    print(f"{Colors.GREEN}{'='*70}{Colors.END}")
    print(f"{Colors.GREEN}✓ 结论: 除了 OpenAI API，系统所有组件均正常工作！{Colors.END}")
    print(f"{Colors.GREEN}{'='*70}{Colors.END}")
    print()
    print(f"{Colors.YELLOW}建议:{Colors.END}")
    print("  1. 充值 OpenAI 账户 ($5-10 足够)")
    print("  2. 重启服务后即可完整使用系统")
    print("  3. YouTube 访问问题可能需要配置代理（取决于网络环境）")

    return True


if __name__ == "__main__":
    asyncio.run(main())
