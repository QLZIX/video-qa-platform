"""Chat and Q&A API endpoints"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
import json
import uuid
from datetime import datetime
from typing import List, Dict

from openai import AsyncOpenAI

from app.models.schemas import ChatRequest, ConversationResponse, VideoSource, Message as MessageSchema
from app.models.orm import Conversation, Message, Video, Transcript, Embedding
from app.db.database import get_db
from app.config import settings

router = APIRouter()

# Initialize OpenAI client
openai_client = AsyncOpenAI(api_key=settings.openai_api_key)


@router.post("/chat")
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """
    Stream-based Q&A endpoint using Server-Sent Events (SSE)

    Request body:
    - message: User question
    - conversation_id: Optional conversation ID for context

    Response format (SSE):
    - event: message, data: {"type": "text", "content": "..."}
    - event: message, data: {"type": "source", "video_id": "...", "timestamp": 120, ...}
    - event: message, data: {"type": "done", "conversation_id": "..."}
    """

    async def event_generator():
        """Generate SSE events"""
        try:
            # Step 1: Get or create conversation
            if request.conversation_id:
                result = await db.execute(
                    select(Conversation).where(Conversation.id == request.conversation_id)
                )
                conversation = result.scalar_one_or_none()
                if not conversation:
                    raise HTTPException(404, "Conversation not found")
            else:
                conversation = Conversation()
                db.add(conversation)
                await db.flush()

            # Step 2: Get conversation history
            history_result = await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(Message.created_at)
            )
            history = history_result.scalars().all()

            # Step 3: Vectorize user question
            embed_response = await openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=request.message
            )
            query_embedding = embed_response.data[0].embedding

            # Step 4: Vector similarity search
            sources = await vector_search(db, query_embedding, top_k=5)

            # Step 5: Build context from retrieved chunks
            context_text = "\n\n".join([
                f"[Video: {s['title']}, Timestamp: {format_timestamp(s['start_time'])}]\n{s['text']}"
                for s in sources
            ])

            # Step 6: Build RAG prompt
            messages = []

            # Add system prompt
            messages.append({
                "role": "system",
                "content": "You are a helpful assistant that answers questions based on YouTube video transcripts. Use the provided context to answer the user's question. If the context doesn't contain relevant information, say so."
            })

            # Add conversation history
            for msg in history[-5:]:  # Last 5 messages for context
                messages.append({
                    "role": msg.role,
                    "content": msg.content
                })

            # Add current question with context
            messages.append({
                "role": "user",
                "content": f"Context from videos:\n\n{context_text}\n\nQuestion: {request.message}"
            })

            # Step 7: Stream LLM response
            response_text = ""
            stream = await openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                stream=True,
                temperature=0.7,
                max_tokens=1000
            )

            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    response_text += content
                    yield f"data: {json.dumps({'type': 'text', 'content': content})}\n\n"

            # Step 8: Send video sources
            for source in sources:
                source_data = {
                    'type': 'source',
                    'video_id': source['video_youtube_id'],
                    'title': source['title'],
                    'thumbnail': source['thumbnail'],
                    'timestamp': source['start_time'],
                    'relevance_score': source['similarity'],
                    'text_snippet': source['text'][:200] + '...' if len(source['text']) > 200 else source['text']
                }
                yield f"data: {json.dumps(source_data)}\n\n"

            # Step 9: Save conversation
            user_message = Message(
                conversation_id=conversation.id,
                role="user",
                content=request.message
            )
            db.add(user_message)

            assistant_message = Message(
                conversation_id=conversation.id,
                role="assistant",
                content=response_text,
                sources=[{
                    'video_id': s['video_youtube_id'],
                    'title': s['title'],
                    'thumbnail': s['thumbnail'],
                    'timestamp': s['start_time'],
                    'relevance_score': s['similarity'],
                    'text_snippet': s['text'][:200]
                } for s in sources]
            )
            db.add(assistant_message)

            conversation.updated_at = datetime.utcnow()
            await db.commit()

            # Step 10: Send done event
            yield f"data: {json.dumps({'type': 'done', 'conversation_id': str(conversation.id)})}\n\n"

        except Exception as e:
            error_data = {
                'type': 'error',
                'message': str(e)
            }
            yield f"data: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )


async def vector_search(db: AsyncSession, query_embedding: List[float], top_k: int = 5) -> List[Dict]:
    """
    Perform vector similarity search

    Args:
        db: Database session
        query_embedding: Query vector
        top_k: Number of results to return

    Returns:
        List of matching transcript chunks with metadata
    """
    # Convert to pgvector format
    query_vector_str = "[" + ",".join(map(str, query_embedding)) + "]"

    # Perform vector search using cosine similarity
    query = text(f"""
        SELECT
            t.id,
            t.text,
            t.start_time,
            t.end_time,
            v.id as video_id,
            v.video_id as video_youtube_id,
            v.title,
            v.thumbnail_url,
            1 - (e.embedding <=> '{query_vector_str}'::vector) as similarity
        FROM embeddings e
        JOIN transcripts t ON e.transcript_id = t.id
        JOIN videos v ON t.video_id = v.id
        WHERE v.status = 'ready'
        ORDER BY e.embedding <=> '{query_vector_str}'::vector
        LIMIT {top_k}
    """)

    result = await db.execute(query)
    rows = result.fetchall()

    return [
        {
            'transcript_id': str(row[0]),
            'text': row[1],
            'start_time': float(row[2]),
            'end_time': float(row[3]),
            'video_id': str(row[4]),
            'video_youtube_id': row[5],
            'title': row[6],
            'thumbnail': row[7] or '',
            'similarity': float(row[8])
        }
        for row in rows
    ]


def format_timestamp(seconds: float) -> str:
    """Format seconds as MM:SS or HH:MM:SS"""
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes}:{secs:02d}"


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get conversation history

    Path parameters:
    - conversation_id: Conversation UUID
    """
    try:
        # Get conversation
        result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            raise HTTPException(404, "Conversation not found")

        # Get messages
        messages_result = await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at)
        )
        messages = messages_result.scalars().all()

        # Convert to response
        message_responses = []
        for msg in messages:
            sources = None
            if msg.sources:
                sources = [
                    VideoSource(
                        video_id=s['video_id'],
                        title=s['title'],
                        thumbnail=s['thumbnail'],
                        timestamp=s['timestamp'],
                        relevance_score=s['relevance_score'],
                        text_snippet=s['text_snippet']
                    )
                    for s in msg.sources
                ]

            message_responses.append(
                MessageSchema(
                    id=str(msg.id),
                    role=msg.role,
                    content=msg.content,
                    sources=sources,
                    created_at=msg.created_at
                )
            )

        return ConversationResponse(
            id=str(conversation.id),
            messages=message_responses,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to get conversation: {str(e)}")
