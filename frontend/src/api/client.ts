/**
 * API client for backend communication
 */

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export interface AddVideoRequest {
  url: string
}

export interface SubtitleSegment {
  text: string
  start: number
  duration: number
}

export interface ClientVideoUploadRequest {
  videoId: string
  title: string
  thumbnail: string
  author: string
  duration: number
  subtitles: SubtitleSegment[]
}

export interface VideoListResponse {
  videos: any[]
  total: number
  page: number
  per_page: number
}

export interface ChatRequest {
  message: string
  conversation_id?: string
}

/**
 * Add a new video to the library (legacy method using server-side extraction)
 */
export async function addVideo(url: string) {
  const response = await fetch(`${API_URL}/api/videos`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ url }),
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || error.message || 'Failed to add video')
  }

  return response.json()
}

/**
 * Upload video with client-extracted subtitles
 * This bypasses bot detection by extracting subtitles in the browser
 */
export async function uploadVideoFromClient(data: ClientVideoUploadRequest) {
  try {
    // Convert camelCase to snake_case for backend
    const requestData = {
      video_id: data.videoId,
      title: data.title,
      thumbnail: data.thumbnail,
      author: data.author,
      duration: data.duration,
      subtitles: data.subtitles
    }

    const response = await fetch(`${API_URL}/api/videos/client-upload`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestData),
    })

    if (!response.ok) {
      let errorMessage = 'Failed to upload video'
      try {
        const error = await response.json()
        errorMessage = error.detail || error.message || errorMessage
      } catch {
        errorMessage = `Server error: ${response.status} ${response.statusText}`
      }
      throw new Error(errorMessage)
    }

    return response.json()
  } catch (error) {
    if (error instanceof Error) {
      throw error
    }
    throw new Error('Network error: Failed to connect to server')
  }
}

/**
 * Get paginated list of videos
 */
export async function listVideos(params: {
  page?: number
  per_page?: number
  status?: string
}) {
  const queryParams = new URLSearchParams()
  if (params.page) queryParams.append('page', params.page.toString())
  if (params.per_page) queryParams.append('per_page', params.per_page.toString())
  if (params.status) queryParams.append('status', params.status)

  const response = await fetch(
    `${API_URL}/api/videos?${queryParams.toString()}`
  )

  if (!response.ok) {
    throw new Error('Failed to fetch videos')
  }

  return response.json() as Promise<VideoListResponse>
}

/**
 * Get video details by ID
 */
export async function getVideo(videoId: string) {
  const response = await fetch(`${API_URL}/api/videos/${videoId}`)

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error('Video not found')
    }
    throw new Error('Failed to fetch video')
  }

  return response.json()
}

/**
 * Get conversation history
 */
export async function getConversation(conversationId: string) {
  const response = await fetch(
    `${API_URL}/api/conversations/${conversationId}`
  )

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error('Conversation not found')
    }
    throw new Error('Failed to fetch conversation')
  }

  return response.json()
}

/**
 * Delete a single video
 */
export async function deleteVideo(videoId: string) {
  const response = await fetch(`${API_URL}/api/videos/${videoId}`, {
    method: 'DELETE',
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || 'Failed to delete video')
  }

  return response.json()
}

/**
 * Batch delete multiple videos
 */
export async function batchDeleteVideos(videoIds: string[]) {
  const response = await fetch(`${API_URL}/api/videos/batch-delete`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(videoIds),
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || 'Failed to batch delete videos')
  }

  return response.json()
}

/**
 * Stream chat response using Server-Sent Events
 */
export async function* streamChat(
  message: string,
  conversationId?: string
): AsyncGenerator<any, void, unknown> {
  const response = await fetch(`${API_URL}/api/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
    }),
  })

  if (!response.ok) {
    throw new Error('Failed to send message')
  }

  const reader = response.body?.getReader()
  if (!reader) {
    throw new Error('No response body')
  }

  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()

      if (done) break

      buffer += decoder.decode(value, { stream: true })

      // Process complete lines
      const lines = buffer.split('\n')
      buffer = lines.pop() || '' // Keep incomplete line in buffer

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6) // Remove 'data: ' prefix
          if (data.trim()) {
            try {
              const parsed = JSON.parse(data)
              yield parsed
            } catch (e) {
              console.error('Failed to parse SSE data:', data)
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock()
  }
}
