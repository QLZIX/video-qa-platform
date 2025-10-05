/**
 * Type definitions for the application
 */

export enum VideoStatus {
  PROCESSING = 'processing',
  READY = 'ready',
  FAILED = 'failed',
}

export interface Video {
  id: string
  video_id: string
  title: string
  thumbnail: string
  duration: number
  status: VideoStatus
  processing_step?: string
  processing_progress?: number
  error_message?: string
  created_at: string
  processed_at?: string
}

export interface VideoDetail extends Video {
  description?: string
  channel_name?: string
  transcripts_count: number
}

export interface VideoSource {
  video_id: string
  title: string
  thumbnail: string
  timestamp: number
  relevance_score: number
  text_snippet: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: VideoSource[]
  created_at: string
  isStreaming?: boolean
}

export interface Conversation {
  id: string
  messages: Message[]
  created_at: string
  updated_at: string
}
