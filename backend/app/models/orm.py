"""SQLAlchemy ORM models"""
from sqlalchemy import Column, String, Integer, Text, TIMESTAMP, ForeignKey, DECIMAL, ARRAY, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
import uuid
from datetime import datetime

from app.db.database import Base


class Video(Base):
    """Video ORM model"""
    __tablename__ = "videos"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    video_id = Column(String(20), unique=True, nullable=False, index=True)
    title = Column(Text, nullable=False)
    description = Column(Text)
    thumbnail_url = Column(Text)
    duration = Column(Integer)
    channel_name = Column(String(255))
    published_at = Column(TIMESTAMP)
    status = Column(String(20), default="processing", index=True)
    processing_step = Column(String(50))  # Current processing step
    processing_progress = Column(Integer, default=0)  # 0-100
    error_message = Column(Text)
    priority = Column(Integer, default=0, index=True)  # 0=normal, 1=high, 2=urgent
    is_preloaded = Column(Boolean, default=False)  # True for pre-processed videos
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)
    processed_at = Column(TIMESTAMP)

    # Relationships
    transcripts = relationship("Transcript", back_populates="video", cascade="all, delete-orphan")


class Transcript(Base):
    """Transcript ORM model"""
    __tablename__ = "transcripts"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    video_id = Column(PG_UUID(as_uuid=True), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(Text, nullable=False)
    start_time = Column(DECIMAL(10, 3), nullable=False)
    end_time = Column(DECIMAL(10, 3), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    token_count = Column(Integer)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    # Relationships
    video = relationship("Video", back_populates="transcripts")
    embedding = relationship("Embedding", back_populates="transcript", uselist=False, cascade="all, delete-orphan")


class Embedding(Base):
    """Embedding ORM model"""
    __tablename__ = "embeddings"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transcript_id = Column(PG_UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    embedding = Column(Vector(1536), nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    # Relationships
    transcript = relationship("Transcript", back_populates="embedding")


class Conversation(Base):
    """Conversation ORM model"""
    __tablename__ = "conversations"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    """Message ORM model"""
    __tablename__ = "messages"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(PG_UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")


class Collection(Base):
    """Video collection ORM model"""
    __tablename__ = "collections"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255))
    keywords = Column(ARRAY(Text), nullable=False)
    status = Column(String(20), default="processing", index=True)  # processing/completed/cancelled/failed
    total_videos = Column(Integer, default=0)
    processed_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    skipped_count = Column(Integer, default=0)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    completed_at = Column(TIMESTAMP)

    # Relationships
    collection_videos = relationship("CollectionVideo", back_populates="collection", cascade="all, delete-orphan")


class CollectionVideo(Base):
    """Collection video relationship ORM model"""
    __tablename__ = "collection_videos"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_id = Column(PG_UUID(as_uuid=True), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    video_id = Column(PG_UUID(as_uuid=True), ForeignKey("videos.id", ondelete="CASCADE"), nullable=True)
    youtube_video_id = Column(String(20), nullable=False)
    status = Column(String(20), default="pending", index=True)  # pending/processing/success/failed/skipped
    error_message = Column(Text)
    added_at = Column(TIMESTAMP, default=datetime.utcnow)

    # Relationships
    collection = relationship("Collection", back_populates="collection_videos")
    video = relationship("Video")
