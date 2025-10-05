import React, { useState, useEffect } from 'react';

interface CookiesInfo {
  exists: boolean;
  last_modified?: string;
  file_size?: number;
  age_hours?: number;
}

const AdminPage: React.FC = () => {
  const [cookiesInfo, setCookiesInfo] = useState<CookiesInfo | null>(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

  // Fetch cookies status
  const fetchCookiesStatus = async () => {
    try {
      const response = await fetch(`${API_URL}/api/admin/cookies/status`);
      const data = await response.json();
      setCookiesInfo(data);
    } catch (error) {
      console.error('Failed to fetch cookies status:', error);
    }
  };

  useEffect(() => {
    fetchCookiesStatus();
  }, []);

  // Handle file selection
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setSelectedFile(e.target.files[0]);
      setMessage(null);
    }
  };

  // Handle file upload
  const handleUpload = async () => {
    if (!selectedFile) {
      setMessage({ type: 'error', text: '请先选择文件' });
      return;
    }

    setUploading(true);
    setMessage(null);

    try {
      const formData = new FormData();
      formData.append('file', selectedFile);

      const response = await fetch(`${API_URL}/api/admin/cookies/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || '上传失败');
      }

      const result = await response.json();
      setMessage({ type: 'success', text: 'Cookies 文件上传成功！' });
      setSelectedFile(null);

      // Reset file input
      const fileInput = document.getElementById('cookiesFile') as HTMLInputElement;
      if (fileInput) fileInput.value = '';

      // Refresh cookies status
      await fetchCookiesStatus();
    } catch (error) {
      setMessage({
        type: 'error',
        text: error instanceof Error ? error.message : '上传失败'
      });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div style={{
      maxWidth: '800px',
      margin: '40px auto',
      padding: '20px',
      fontFamily: 'Arial, sans-serif'
    }}>
      <div style={{
        backgroundColor: '#f0f0f0',
        padding: '15px',
        borderRadius: '8px',
        marginBottom: '20px',
        borderLeft: '4px solid #666'
      }}>
        <h1 style={{ margin: '0 0 10px 0', fontSize: '24px' }}>🔧 系统管理</h1>
        <p style={{ margin: 0, color: '#666', fontSize: '14px' }}>
          隐藏管理入口 - 访问方式: 直接输入 URL <code>/admin</code>
        </p>
      </div>

      {/* Critical Alert Banner */}
      {cookiesInfo && cookiesInfo.exists && cookiesInfo.age_hours && cookiesInfo.age_hours > 336 && (
        <div style={{
          backgroundColor: '#fee',
          border: '2px solid #f00',
          borderRadius: '8px',
          padding: '20px',
          marginBottom: '20px',
          textAlign: 'center'
        }}>
          <h2 style={{ color: '#c00', marginTop: 0 }}>🚨 紧急：Cookies 已严重过期</h2>
          <p style={{ fontSize: '16px', marginBottom: '15px' }}>
            您的 YouTube cookies 已超过 {(cookiesInfo.age_hours / 24).toFixed(0)} 天未更新，
            <strong>视频处理可能失败</strong>！
          </p>
          <p style={{ fontSize: '14px', color: '#666' }}>
            建议：每周更新一次 cookies 以确保系统正常运行
          </p>
        </div>
      )}

      {/* Warning Alert Banner */}
      {cookiesInfo && cookiesInfo.exists && cookiesInfo.age_hours &&
       cookiesInfo.age_hours > 168 && cookiesInfo.age_hours <= 336 && (
        <div style={{
          backgroundColor: '#fffbf0',
          border: '2px solid #ff9800',
          borderRadius: '8px',
          padding: '15px',
          marginBottom: '20px',
          textAlign: 'center'
        }}>
          <h3 style={{ color: '#ff9800', marginTop: 0 }}>⚠️ 提醒：建议更新 Cookies</h3>
          <p style={{ fontSize: '14px', marginBottom: 0 }}>
            您的 cookies 已超过 7 天，建议尽快更新以避免视频处理失败
          </p>
        </div>
      )}

      {/* Cookies Status Card */}
      <div style={{
        border: '1px solid #ddd',
        borderRadius: '8px',
        padding: '20px',
        marginBottom: '30px',
        backgroundColor: '#f9f9f9'
      }}>
        <h2 style={{ marginTop: 0 }}>YouTube Cookies 状态</h2>

        {cookiesInfo ? (
          <div>
            <p>
              <strong>状态：</strong>
              <span style={{
                color: cookiesInfo.exists ? 'green' : 'red',
                marginLeft: '10px'
              }}>
                {cookiesInfo.exists ? '✓ 已配置' : '✗ 未配置'}
              </span>
            </p>

            {cookiesInfo.exists && (
              <>
                <p>
                  <strong>最后更新：</strong>
                  {cookiesInfo.last_modified ?
                    new Date(cookiesInfo.last_modified).toLocaleString('zh-CN') :
                    '未知'
                  }
                </p>
                <p>
                  <strong>文件大小：</strong>
                  {cookiesInfo.file_size ?
                    `${(cookiesInfo.file_size / 1024).toFixed(2)} KB` :
                    '未知'
                  }
                </p>
                <p>
                  <strong>文件年龄：</strong>
                  <span style={{
                    color: cookiesInfo.age_hours && cookiesInfo.age_hours > 336 ? 'red' :
                           cookiesInfo.age_hours && cookiesInfo.age_hours > 168 ? 'orange' : 'inherit'
                  }}>
                    {cookiesInfo.age_hours ?
                      `${cookiesInfo.age_hours.toFixed(1)} 小时 (${(cookiesInfo.age_hours / 24).toFixed(1)} 天)` :
                      '未知'
                    }
                  </span>
                  {cookiesInfo.age_hours && cookiesInfo.age_hours > 336 && (
                    <span style={{ color: 'red', marginLeft: '10px', fontWeight: 'bold' }}>
                      🚨 严重过期，请立即更新！
                    </span>
                  )}
                  {cookiesInfo.age_hours && cookiesInfo.age_hours > 168 && cookiesInfo.age_hours <= 336 && (
                    <span style={{ color: 'orange', marginLeft: '10px' }}>
                      ⚠️ 建议更新
                    </span>
                  )}
                </p>
              </>
            )}
          </div>
        ) : (
          <p>加载中...</p>
        )}
      </div>

      {/* Upload Card */}
      <div style={{
        border: '1px solid #ddd',
        borderRadius: '8px',
        padding: '20px',
        backgroundColor: '#f9f9f9'
      }}>
        <h2 style={{ marginTop: 0 }}>上传新的 Cookies 文件</h2>

        <div style={{
          backgroundColor: '#e8f4f8',
          border: '1px solid #b3d9e8',
          borderRadius: '4px',
          padding: '15px',
          marginBottom: '20px'
        }}>
          <h3 style={{ marginTop: 0, fontSize: '16px' }}>📋 使用说明</h3>
          <ol style={{ marginBottom: 0, paddingLeft: '20px' }}>
            <li>在浏览器中安装 "Get cookies.txt LOCALLY" 扩展</li>
            <li>访问 <a href="https://www.youtube.com" target="_blank" rel="noopener noreferrer">youtube.com</a> 并登录</li>
            <li>点击扩展图标，选择 "Export" 导出 cookies</li>
            <li>将下载的文件上传到下方</li>
          </ol>
        </div>

        <div style={{ marginBottom: '20px' }}>
          <input
            id="cookiesFile"
            type="file"
            accept=".txt"
            onChange={handleFileChange}
            style={{
              padding: '10px',
              border: '1px solid #ddd',
              borderRadius: '4px',
              width: '100%',
              boxSizing: 'border-box'
            }}
          />
        </div>

        {selectedFile && (
          <p style={{
            color: '#666',
            fontSize: '14px',
            marginBottom: '15px'
          }}>
            已选择: {selectedFile.name} ({(selectedFile.size / 1024).toFixed(2)} KB)
          </p>
        )}

        <button
          onClick={handleUpload}
          disabled={!selectedFile || uploading}
          style={{
            padding: '12px 24px',
            backgroundColor: !selectedFile || uploading ? '#ccc' : '#007bff',
            color: 'white',
            border: 'none',
            borderRadius: '4px',
            cursor: !selectedFile || uploading ? 'not-allowed' : 'pointer',
            fontSize: '16px',
            fontWeight: 'bold'
          }}
        >
          {uploading ? '上传中...' : '上传 Cookies'}
        </button>

        {message && (
          <div style={{
            marginTop: '20px',
            padding: '15px',
            backgroundColor: message.type === 'success' ? '#d4edda' : '#f8d7da',
            color: message.type === 'success' ? '#155724' : '#721c24',
            border: `1px solid ${message.type === 'success' ? '#c3e6cb' : '#f5c6cb'}`,
            borderRadius: '4px'
          }}>
            {message.text}
          </div>
        )}
      </div>

      {/* Warning */}
      <div style={{
        marginTop: '30px',
        padding: '15px',
        backgroundColor: '#fff3cd',
        border: '1px solid #ffeaa7',
        borderRadius: '4px',
        fontSize: '14px'
      }}>
        <strong>⚠️ 注意：</strong> 请定期更新 cookies 文件以避免 YouTube 的 bot 检测。
        建议每周更新一次。
      </div>
    </div>
  );
};

export default AdminPage;
