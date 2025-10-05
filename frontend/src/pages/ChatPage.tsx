import { useState, useRef, useEffect } from 'react'
import { Message, VideoSource } from '../types'
import { streamChat } from '../api/client'

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [conversationId, setConversationId] = useState<string | undefined>()
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleSend(e: React.FormEvent) {
    e.preventDefault()
    if (!input.trim() || loading) return

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input,
      created_at: new Date().toISOString(),
    }

    setMessages((prev) => [...prev, userMessage])
    setInput('')
    setLoading(true)

    try {
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: '',
        sources: [],
        created_at: new Date().toISOString(),
        isStreaming: true,
      }

      setMessages((prev) => [...prev, assistantMessage])

      // Stream response
      for await (const event of streamChat(input, conversationId)) {
        if (event.type === 'text') {
          // Update assistant message content
          setMessages((prev) => {
            const updated = [...prev]
            const lastMessage = updated[updated.length - 1]
            if (lastMessage && lastMessage.role === 'assistant') {
              // Create new object to ensure React detects the change
              return [
                ...updated.slice(0, -1),
                { ...lastMessage, content: lastMessage.content + event.content }
              ]
            }
            return updated
          })
        } else if (event.type === 'source') {
          // Add video source
          const source: VideoSource = {
            video_id: event.video_id,
            title: event.title,
            thumbnail: event.thumbnail,
            timestamp: event.timestamp,
            relevance_score: event.relevance_score,
            text_snippet: event.text_snippet,
          }

          setMessages((prev) => {
            const updated = [...prev]
            const lastMessage = updated[updated.length - 1]
            if (lastMessage && lastMessage.role === 'assistant') {
              const newSources = [...(lastMessage.sources || []), source]
              return [
                ...updated.slice(0, -1),
                { ...lastMessage, sources: newSources }
              ]
            }
            return updated
          })
        } else if (event.type === 'done') {
          // Mark streaming as complete
          setMessages((prev) => {
            const updated = [...prev]
            const lastMessage = updated[updated.length - 1]
            if (lastMessage && lastMessage.role === 'assistant') {
              return [
                ...updated.slice(0, -1),
                { ...lastMessage, isStreaming: false }
              ]
            }
            return updated
          })

          setConversationId(event.conversation_id)
        } else if (event.type === 'error') {
          alert('错误: ' + event.message)
        }
      }
    } catch (err) {
      alert(err instanceof Error ? err.message : '发送消息失败')
    } finally {
      setLoading(false)
    }
  }

  function formatTimestamp(seconds: number): string {
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    const secs = Math.floor(seconds % 60)

    if (hours > 0) {
      return `${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
    }
    return `${minutes}:${secs.toString().padStart(2, '0')}`
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8 h-[calc(100vh-80px)] flex flex-col">
      <h1 className="text-3xl font-bold mb-6">智能问答</h1>

      {/* Chat messages */}
      <div className="flex-1 bg-white rounded-lg shadow overflow-y-auto p-6 space-y-6 mb-4">
        {messages.length === 0 ? (
          <div className="text-center text-gray-500 py-12">
            <p className="text-lg mb-2">开始与您的视频对话</p>
            <p className="text-sm">您可以询问视频中的任何内容</p>
          </div>
        ) : (
          messages.map((message) => (
            <div
              key={message.id}
              className={`flex ${
                message.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              <div
                className={`max-w-[80%] rounded-lg px-4 py-3 ${
                  message.role === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-100 text-gray-900'
                }`}
              >
                <div className="whitespace-pre-wrap">{message.content}</div>

                {message.isStreaming && (
                  <span className="inline-block w-2 h-4 bg-current animate-pulse ml-1"></span>
                )}

                {/* Video sources */}
                {message.sources && message.sources.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-gray-200 space-y-2">
                    <div className="text-sm font-medium text-gray-700 mb-2">
                      相关视频片段:
                    </div>
                    {message.sources.map((source, idx) => (
                      <a
                        key={idx}
                        href={`https://www.youtube.com/watch?v=${source.video_id}&t=${Math.floor(source.timestamp)}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block bg-white rounded p-3 hover:shadow-md transition-shadow"
                      >
                        <div className="flex gap-3">
                          {source.thumbnail && (
                            <img
                              src={source.thumbnail}
                              alt={source.title}
                              className="w-24 h-16 object-cover rounded flex-shrink-0"
                            />
                          )}
                          <div className="flex-1 min-w-0">
                            <div className="text-sm font-medium text-gray-900 truncate">
                              {source.title}
                            </div>
                            <div className="text-xs text-gray-500 mt-1">
                              时间: {formatTimestamp(source.timestamp)} · 相关度:{' '}
                              {(source.relevance_score * 100).toFixed(0)}%
                            </div>
                            <div className="text-xs text-gray-600 mt-1 line-clamp-2">
                              {source.text_snippet}
                            </div>
                          </div>
                        </div>
                      </a>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input form */}
      <form onSubmit={handleSend} className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="输入您的问题..."
          className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors font-medium"
        >
          {loading ? '发送中...' : '发送'}
        </button>
      </form>
    </div>
  )
}
