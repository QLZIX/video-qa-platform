import { Routes, Route, Link } from 'react-router-dom'
import HomePage from './pages/HomePage'
import VideoListPage from './pages/VideoListPage'
import ChatPage from './pages/ChatPage'
import AdminPage from './pages/AdminPage'
import CollectionPage from './pages/CollectionPage'
import CollectionProgressPage from './pages/CollectionProgressPage'

function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      {/* Navigation */}
      <nav className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16">
            <div className="flex space-x-8">
              <Link
                to="/"
                className="inline-flex items-center px-1 pt-1 text-sm font-medium text-gray-900"
              >
                首页
              </Link>
              <Link
                to="/videos"
                className="inline-flex items-center px-1 pt-1 text-sm font-medium text-gray-500 hover:text-gray-900"
              >
                视频库
              </Link>
              <Link
                to="/chat"
                className="inline-flex items-center px-1 pt-1 text-sm font-medium text-gray-500 hover:text-gray-900"
              >
                问答
              </Link>
              <Link
                to="/collection"
                className="inline-flex items-center px-1 pt-1 text-sm font-medium text-gray-500 hover:text-gray-900"
              >
                智能采集
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Main content */}
      <main>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/videos" element={<VideoListPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="/collection" element={<CollectionPage />} />
          <Route path="/collection/:collectionId/progress" element={<CollectionProgressPage />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
