import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

interface CollectionStatus {
  collection_id: string
  status: string
  total: number
  processed: number
  succeeded: number
  failed: number
  skipped: number
  current_video: {
    title: string
    youtube_video_id: string
    progress: number
  } | null
  progress_percentage: number
}

export default function CollectionProgressPage() {
  const { collectionId } = useParams<{ collectionId: string }>()
  const navigate = useNavigate()
  const [status, setStatus] = useState<CollectionStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [autoRefresh, setAutoRefresh] = useState(true)

  const fetchStatus = async () => {
    if (!collectionId) return

    try {
      const response = await fetch(`${API_URL}/api/collection/${collectionId}/status`)

      if (!response.ok) {
        const error = await response.json()
        throw new Error(error.detail || '获取状态失败')
      }

      const data = await response.json()
      setStatus(data)

      // Stop auto-refresh if completed or cancelled
      if (data.status === 'completed' || data.status === 'cancelled' || data.status === 'failed') {
        setAutoRefresh(false)
      }

    } catch (err) {
      setError(err instanceof Error ? err.message : '获取状态失败')
      setAutoRefresh(false)
    }
  }

  useEffect(() => {
    fetchStatus()
  }, [collectionId])

  useEffect(() => {
    if (!autoRefresh) return

    const interval = setInterval(fetchStatus, 3000) // Refresh every 3 seconds
    return () => clearInterval(interval)
  }, [autoRefresh, collectionId])

  const handleCancel = async () => {
    if (!collectionId || !confirm('确定要取消采集吗？')) return

    try {
      const response = await fetch(`${API_URL}/api/collection/${collectionId}`, {
        method: 'DELETE'
      })

      if (!response.ok) {
        const error = await response.json()
        throw new Error(error.detail || '取消失败')
      }

      await fetchStatus()
    } catch (err) {
      setError(err instanceof Error ? err.message : '取消失败')
    }
  }

  const getStatusBadge = (status: string) => {
    const colors: Record<string, string> = {
      processing: 'bg-yellow-100 text-yellow-800',
      completed: 'bg-green-100 text-green-800',
      cancelled: 'bg-gray-100 text-gray-800',
      failed: 'bg-red-100 text-red-800',
    }

    const labels: Record<string, string> = {
      processing: '处理中',
      completed: '已完成',
      cancelled: '已取消',
      failed: '失败',
    }

    return (
      <span className={`px-3 py-1 text-sm font-medium rounded-full ${colors[status] || colors.processing}`}>
        {labels[status] || status}
      </span>
    )
  }

  if (error) {
    return (
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded">
          {error}
        </div>
        <button
          onClick={() => navigate('/collection')}
          className="mt-4 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          返回采集页面
        </button>
      </div>
    )
  }

  if (!status) {
    return (
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="text-center text-gray-600">加载中...</div>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-4">
          <button
            onClick={() => navigate('/collection')}
            className="text-gray-600 hover:text-gray-900"
            title="返回智能采集"
          >
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
          </button>
          <h1 className="text-3xl font-bold">采集进度</h1>
        </div>
        {getStatusBadge(status.status)}
      </div>

      {/* Overall Progress */}
      <div className="bg-white p-6 rounded-lg shadow mb-6">
        <div className="mb-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-700">总进度</span>
            <span className="text-sm font-medium text-gray-900">
              {status.processed}/{status.total} ({status.progress_percentage}%)
            </span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-4">
            <div
              className="bg-blue-600 h-4 rounded-full transition-all duration-300"
              style={{ width: `${status.progress_percentage}%` }}
            />
          </div>
        </div>

        {/* Statistics */}
        <div className="grid grid-cols-4 gap-4 mt-6">
          <div className="text-center">
            <div className="text-2xl font-bold text-green-600">{status.succeeded}</div>
            <div className="text-sm text-gray-600">成功</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-red-600">{status.failed}</div>
            <div className="text-sm text-gray-600">失败</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-yellow-600">{status.skipped}</div>
            <div className="text-sm text-gray-600">跳过</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-gray-600">
              {status.total - status.processed}
            </div>
            <div className="text-sm text-gray-600">等待</div>
          </div>
        </div>
      </div>

      {/* Current Video */}
      {status.current_video && status.status === 'processing' && (
        <div className="bg-white p-6 rounded-lg shadow mb-6">
          <h2 className="text-lg font-semibold mb-4">当前处理</h2>

          <div className="mb-3">
            <div className="text-sm font-medium text-gray-900 mb-1">
              {status.current_video.title}
            </div>
            <div className="text-xs text-gray-500">
              视频ID: {status.current_video.youtube_video_id}
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <span className="text-sm text-gray-600">视频处理进度</span>
              <span className="text-sm text-gray-900">
                {status.current_video.progress}%
              </span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div
                className="bg-green-600 h-2 rounded-full transition-all duration-300"
                style={{ width: `${status.current_video.progress}%` }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Completion Message */}
      {status.status === 'completed' && (
        <div className="bg-green-50 border border-green-200 p-4 rounded-lg mb-6">
          <div className="text-green-800 font-medium">
            ✓ 采集完成！
          </div>
          <div className="text-green-700 text-sm mt-1">
            成功处理 {status.succeeded} 个视频，失败 {status.failed} 个，跳过 {status.skipped} 个（已存在）
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-4">
        <button
          onClick={() => navigate('/videos')}
          className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
        >
          查看视频库
        </button>

        {status.status === 'processing' && (
          <button
            onClick={handleCancel}
            className="px-6 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700"
          >
            取消采集
          </button>
        )}

        <button
          onClick={() => navigate('/collection')}
          className="px-6 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300"
        >
          新建采集
        </button>
      </div>

      {/* Auto-refresh indicator */}
      {autoRefresh && (
        <div className="mt-4 text-sm text-gray-500 flex items-center gap-2">
          <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
          自动刷新中...
        </div>
      )}
    </div>
  )
}
