import { useState, useEffect } from 'react'
import { Video, VideoStatus } from '../types'
import { addVideo, listVideos, batchDeleteVideos } from '../api/client'
import { extractVideoId } from '../utils/youtube'

export default function VideoListPage() {
  const [videos, setVideos] = useState<Video[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [videoUrl, setVideoUrl] = useState('')
  const [adding, setAdding] = useState(false)
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [selectedVideos, setSelectedVideos] = useState<Set<string>>(new Set())
  const [deleting, setDeleting] = useState(false)
  const perPage = 20

  // Fetch videos on mount and when page changes
  useEffect(() => {
    fetchVideos()
  }, [page])

  // Auto-refresh for processing videos
  useEffect(() => {
    const hasProcessing = videos.some(v => v.status === VideoStatus.PROCESSING)
    if (hasProcessing) {
      const interval = setInterval(fetchVideos, 5000)
      return () => clearInterval(interval)
    }
  }, [videos])

  async function fetchVideos() {
    try {
      setLoading(true)
      const response = await listVideos({ page, per_page: perPage })
      setVideos(response.videos)
      setTotal(response.total)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch videos')
    } finally {
      setLoading(false)
    }
  }

  async function handleAddVideo(e: React.FormEvent) {
    e.preventDefault()
    if (!videoUrl.trim()) return

    try {
      setAdding(true)
      setError(null)

      // 1. 客户端验证URL格式
      const videoId = extractVideoId(videoUrl)
      if (!videoId) {
        setError('无效的YouTube URL格式')
        return
      }

      console.log('✅ YouTube视频ID:', videoId)
      console.log('📤 提交到服务器处理...')

      // 2. 提交到服务器 (使用YouTube Data API + cookies)
      await addVideo(videoUrl)

      setVideoUrl('')
      fetchVideos()

    } catch (err) {
      console.error('添加视频失败:', err)
      if (err instanceof Error) {
        setError(err.message)
      } else if (typeof err === 'string') {
        setError(err)
      } else {
        setError('添加视频失败,请稍后重试')
      }
    } finally {
      setAdding(false)
    }
  }

  function getStatusBadge(status: VideoStatus) {
    const colors = {
      [VideoStatus.PROCESSING]: 'bg-yellow-100 text-yellow-800',
      [VideoStatus.READY]: 'bg-green-100 text-green-800',
      [VideoStatus.FAILED]: 'bg-red-100 text-red-800',
    }

    const labels = {
      [VideoStatus.PROCESSING]: '处理中',
      [VideoStatus.READY]: '就绪',
      [VideoStatus.FAILED]: '失败',
    }

    return (
      <span
        className={`px-2 py-1 text-xs font-medium rounded-full ${colors[status]}`}
      >
        {labels[status]}
      </span>
    )
  }

  function formatDuration(seconds: number): string {
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    const secs = seconds % 60

    if (hours > 0) {
      return `${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
    }
    return `${minutes}:${secs.toString().padStart(2, '0')}`
  }

  function toggleVideoSelection(videoId: string) {
    setSelectedVideos(prev => {
      const newSet = new Set(prev)
      if (newSet.has(videoId)) {
        newSet.delete(videoId)
      } else {
        newSet.add(videoId)
      }
      return newSet
    })
  }

  function selectAllFailed() {
    const failedIds = videos
      .filter(v => v.status === VideoStatus.FAILED)
      .map(v => v.id)
    setSelectedVideos(new Set(failedIds))
  }

  function clearSelection() {
    setSelectedVideos(new Set())
  }

  async function handleBatchDelete() {
    if (selectedVideos.size === 0) return

    if (!confirm(`确定要删除 ${selectedVideos.size} 个视频吗？此操作不可撤销。`)) {
      return
    }

    try {
      setDeleting(true)
      setError(null)

      await batchDeleteVideos(Array.from(selectedVideos))

      setSelectedVideos(new Set())
      await fetchVideos()
    } catch (err) {
      setError(err instanceof Error ? err.message : '批量删除失败')
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <h1 className="text-3xl font-bold mb-6">视频库</h1>

      {/* Add video form */}
      <div className="bg-white p-6 rounded-lg shadow mb-6">
        <h2 className="text-lg font-semibold mb-4">添加视频</h2>
        <form onSubmit={handleAddVideo} className="flex gap-4">
          <input
            type="text"
            value={videoUrl}
            onChange={(e) => setVideoUrl(e.target.value)}
            placeholder="输入 YouTube 视频链接..."
            className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            disabled={adding}
          />
          <button
            type="submit"
            disabled={adding || !videoUrl.trim()}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors"
          >
            {adding ? '添加中...' : '添加'}
          </button>
        </form>

        {/* User guidance */}
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mt-4">
          <h3 className="text-sm font-semibold text-blue-900 mb-2">
            💡 推荐视频类型
          </h3>
          <ul className="text-sm text-blue-800 space-y-1">
            <li>✅ 有公开字幕的视频 (教育、TED演讲、技术教程)</li>
            <li>✅ 热门视频和官方频道内容</li>
            <li>✅ 推荐测试: <code className="bg-blue-100 px-1">https://www.youtube.com/watch?v=dQw4w9WgXcQ</code></li>
          </ul>
          <p className="text-xs text-blue-600 mt-2">
            ⚙️ 系统使用YouTube Data API + 服务器端cookies提取,成功率约70-80%
          </p>
        </div>
      </div>

      {/* Error message */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded mb-6">
          {error}
        </div>
      )}

      {/* Batch actions */}
      {videos.length > 0 && (
        <div className="bg-white p-4 rounded-lg shadow mb-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              onClick={selectAllFailed}
              className="px-4 py-2 text-sm bg-gray-100 hover:bg-gray-200 rounded transition-colors"
            >
              选择所有失败的视频
            </button>
            <button
              onClick={clearSelection}
              disabled={selectedVideos.size === 0}
              className="px-4 py-2 text-sm bg-gray-100 hover:bg-gray-200 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              清除选择
            </button>
            <span className="text-sm text-gray-600">
              已选择 {selectedVideos.size} 个视频
            </span>
          </div>
          <button
            onClick={handleBatchDelete}
            disabled={selectedVideos.size === 0 || deleting}
            className="px-6 py-2 bg-red-600 text-white rounded hover:bg-red-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors"
          >
            {deleting ? '删除中...' : `删除选中 (${selectedVideos.size})`}
          </button>
        </div>
      )}

      {/* Video list */}
      <div className="bg-white rounded-lg shadow">
        {loading && videos.length === 0 ? (
          <div className="p-8 text-center text-gray-600">加载中...</div>
        ) : videos.length === 0 ? (
          <div className="p-8 text-center text-gray-600">
            暂无视频,请添加视频开始使用
          </div>
        ) : (
          <div className="divide-y divide-gray-200">
            {videos.map((video) => (
              <div key={video.id} className="p-4 hover:bg-gray-50 transition-colors">
                <div className="flex gap-4">
                  {/* Checkbox */}
                  <div className="flex items-center">
                    <input
                      type="checkbox"
                      checked={selectedVideos.has(video.id)}
                      onChange={() => toggleVideoSelection(video.id)}
                      className="w-5 h-5 text-blue-600 rounded cursor-pointer"
                    />
                  </div>

                  {/* Thumbnail */}
                  <div className="flex-shrink-0">
                    {video.thumbnail ? (
                      <img
                        src={video.thumbnail}
                        alt={video.title}
                        className="w-40 h-24 object-cover rounded"
                      />
                    ) : (
                      <div className="w-40 h-24 bg-gray-200 rounded flex items-center justify-center">
                        <span className="text-gray-400">无缩略图</span>
                      </div>
                    )}
                  </div>

                  {/* Info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1">
                        <h3 className="text-lg font-medium text-gray-900 truncate">
                          {video.title}
                        </h3>
                        <div className="mt-1 flex items-center gap-3 text-sm text-gray-500">
                          <span>{formatDuration(video.duration)}</span>
                          <span>•</span>
                          <span>
                            {new Date(video.created_at).toLocaleDateString('zh-CN')}
                          </span>
                        </div>
                      </div>
                      {getStatusBadge(video.status)}
                    </div>

                    {/* Processing progress */}
                    {video.status === VideoStatus.PROCESSING && video.processing_step && (
                      <div className="mt-3">
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-sm text-gray-600">{video.processing_step}</span>
                          <span className="text-sm text-gray-600">{video.processing_progress || 0}%</span>
                        </div>
                        <div className="w-full bg-gray-200 rounded-full h-2">
                          <div
                            className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                            style={{ width: `${video.processing_progress || 0}%` }}
                          />
                        </div>
                      </div>
                    )}

                    {video.error_message && (
                      <div className="mt-2 text-sm text-red-600">
                        错误: {video.error_message}
                      </div>
                    )}

                    <div className="mt-2">
                      <a
                        href={`https://www.youtube.com/watch?v=${video.video_id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm text-blue-600 hover:underline"
                      >
                        在 YouTube 观看 →
                      </a>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Pagination */}
        {total > perPage && (
          <div className="px-4 py-3 border-t border-gray-200 flex items-center justify-between">
            <div className="text-sm text-gray-700">
              共 {total} 个视频，第 {page} / {Math.ceil(total / perPage)} 页
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                className="px-4 py-2 border border-gray-300 rounded hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                上一页
              </button>
              <button
                onClick={() => setPage(p => p + 1)}
                disabled={page >= Math.ceil(total / perPage)}
                className="px-4 py-2 border border-gray-300 rounded hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                下一页
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
