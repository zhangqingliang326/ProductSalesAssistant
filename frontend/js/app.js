/**
 * Product Sales Assistant - Frontend JavaScript
 * Single page app with 3 tabs: Knowledge Base / AI Chat / Recommendation
 */
const API_BASE = '';

// ============ State ============
let currentTab = 'knowledge';
let chatHistory = [];
let chatMsgId = 0;  // counter for unique message IDs
let selectedProfile = {
  identity: '学生',
  gender: '不限',
  major: '计算机科学',
  scenario: '办公',
  budget_min: 0,
  budget_max: 15000,
  battery_priority: '中等',
  screen_size: '14寸',
  weight_preference: '中等',
  special_needs: '无',
};
let feedbackState = {};  // msgId -> 'up' | 'down'

// ============ Tab Navigation ============
function switchTab(tab) {
  currentTab = tab;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

  const btn = document.querySelector(`[data-tab="${tab}"]`);
  const pane = document.getElementById(`tab-${tab}`);
  if (btn) btn.classList.add('active');
  if (pane) pane.classList.add('active');

  // Load config when opening settings tab
  if (tab === 'settings') {
    loadConfig();
  }
  // Load chat history when opening chat tab
  if (tab === 'chat') {
    loadChatHistory();
  }
}

// ============ Toast ============
function showToast(msg, type = 'info') {
  const existing = document.querySelector('.toast');
  if (existing) existing.remove();

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = msg;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 3000);
}

// ============ Loading ============
function setLoading(btn, loading, text = '') {
  if (loading) {
    btn.disabled = true;
    btn.dataset.originalText = btn.textContent;
    btn.innerHTML = '<span class="spinner"></span> 处理中...';
  } else {
    btn.disabled = false;
    btn.textContent = btn.dataset.originalText || text;
  }
}

// ============ Knowledge Base ============
async function loadKnowledgeList() {
  try {
    const res = await fetch(`${API_BASE}/api/knowledge/list`);
    const data = await res.json();
    renderKnowledgeList(data.items);
    updateStats(data.total);
  } catch (e) {
    console.error('Failed to load knowledge list:', e);
  }
}

function renderKnowledgeList(items) {
  const container = document.getElementById('knowledge-list');
  if (!items.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="icon">📚</div>
        <p>知识库还是空的</p>
        <p style="font-size:12px;margin-top:4px;">抓取网页、上传文件或粘贴文字开始吧</p>
      </div>`;
    return;
  }
  container.innerHTML = items.map(item => `
    <div class="knowledge-item">
      <div class="info">
        <div class="title">${escapeHtml(item.title)}</div>
        <div class="meta">
          <span class="tag tag-gray">${escapeHtml(item.source)}</span>
          <span style="margin-left:8px;">${item.content_preview}</span>
        </div>
      </div>
      <div class="actions">
        <button class="btn btn-sm btn-danger" onclick="deleteKnowledge('${item.id}')">删除</button>
      </div>
    </div>
  `).join('');
}

function updateStats(totalDocs) {
  // Stats will be updated via API
  const statsBar = document.getElementById('stats-bar');
  if (statsBar) {
    fetch(`${API_BASE}/api/knowledge/stats`)
      .then(r => r.json())
      .then(data => {
        statsBar.innerHTML = `
          <div class="stat-card"><div class="num">${data.total_documents}</div><div class="label">文档数</div></div>
          <div class="stat-card"><div class="num">${data.total_chunks}</div><div class="label">内容片段</div></div>
        `;
      })
      .catch(() => {
        statsBar.innerHTML = `
          <div class="stat-card"><div class="num">${totalDocs}</div><div class="label">文档数</div></div>
        `;
      });
  }
}

async function handleScrape() {
  const url = document.getElementById('scrape-url').value.trim();
  if (!url) {
    showToast('请输入产品链接', 'error');
    return;
  }
  const btn = document.getElementById('scrape-btn');
  setLoading(btn, true);
  try {
    const res = await fetch(`${API_BASE}/api/knowledge/scrape`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message || '抓取成功', 'success');
      document.getElementById('scrape-url').value = '';
      loadKnowledgeList();
    } else {
      showToast(data.detail || '抓取失败', 'error');
    }
  } catch (e) {
    showToast('网络错误，请重试', 'error');
  } finally {
    setLoading(btn, false);
  }
}

async function handleAddText() {
  const title = document.getElementById('text-title').value.trim();
  const content = document.getElementById('text-content').value.trim();
  if (!title || !content) {
    showToast('请填写标题和内容', 'error');
    return;
  }
  const btn = document.getElementById('add-text-btn');
  setLoading(btn, true);
  try {
    const res = await fetch(`${API_BASE}/api/knowledge/add-text`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ title, content, source: '手动录入' }),
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message || '添加成功', 'success');
      document.getElementById('text-title').value = '';
      document.getElementById('text-content').value = '';
      loadKnowledgeList();
    } else {
      showToast(data.detail || '添加失败', 'error');
    }
  } catch (e) {
    showToast('网络错误', 'error');
  } finally {
    setLoading(btn, false);
  }
}

async function handleFileUpload(file) {
  if (!file) return;
  const btn = document.getElementById('upload-btn');
  setLoading(btn, true);
  try {
    const reader = new FileReader();
    reader.onload = async (e) => {
      try {
        const base64 = e.target.result.split(',')[1];
        const res = await fetch(`${API_BASE}/api/knowledge/upload`, {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            filename: file.name,
            content_base64: base64,
          }),
        });
        const data = await res.json();
        if (res.ok) {
          showToast(data.message || '上传成功', 'success');
          loadKnowledgeList();
        } else {
          showToast(data.detail || '上传失败', 'error');
        }
      } catch (err) {
        showToast('上传失败', 'error');
      } finally {
        setLoading(btn, false);
      }
    };
    reader.readAsDataURL(file);
  } catch (e) {
    showToast('文件读取失败', 'error');
    setLoading(btn, false);
  }
}

async function deleteKnowledge(id) {
  if (!confirm('确定要删除这条记录吗？')) return;
  try {
    const res = await fetch(`${API_BASE}/api/knowledge/delete`, {
      method: 'DELETE',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ id }),
    });
    const data = await res.json();
    if (res.ok) {
      showToast('已删除', 'success');
      loadKnowledgeList();
    } else {
      showToast('删除失败', 'error');
    }
  } catch (e) {
    showToast('网络错误', 'error');
  }
}

// ============ Chat ============
async function sendMessage() {
  const input = document.getElementById('chat-input');
  const question = input.value.trim();
  if (!question) return;

  // Add user message
  const userMsg = { id: 'msg_' + (++chatMsgId), role: 'user', content: question };
  chatHistory.push(userMsg);
  renderChat();
  input.value = '';

  const btn = document.getElementById('send-btn');
  btn.disabled = true;

  try {
    const res = await fetch(`${API_BASE}/api/chat/ask`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        question,
        history: chatHistory.slice(0, -1).map(m => ({role: m.role, content: m.content})),
      }),
    });
    const data = await res.json();
    if (res.ok) {
      const assistantMsg = {
        id: 'msg_' + (++chatMsgId),
        role: 'assistant',
        content: data.answer,
      };
      chatHistory.push(assistantMsg);
    } else {
      chatHistory.push({
        id: 'msg_' + (++chatMsgId),
        role: 'assistant',
        content: `错误: ${data.detail || '服务异常'}`,
      });
    }
  } catch (e) {
    chatHistory.push({
      id: 'msg_' + (++chatMsgId),
      role: 'assistant',
      content: '网络连接失败，请检查服务是否正常运行。',
    });
  } finally {
    btn.disabled = false;
    renderChat();
    scrollToBottom();
    saveChatHistory();
  }
}

function renderChat() {
  const container = document.getElementById('chat-messages');
  if (!container) return;

  if (chatHistory.length === 0) {
    container.innerHTML = `
      <div class="chat-welcome">
        <div class="icon">💬</div>
        <h2>联想产品销售助手</h2>
        <p>我是你的产品顾问，基于知识库为你解答问题</p>
        <p style="margin-top:12px;">试试问我：<br>
          "小新Pro 16和ThinkBook 16+有什么区别？"<br>
          "学生买什么笔记本适合编程？"
        </p>
      </div>`;
    return;
  }

  container.innerHTML = chatHistory.map(msg => {
    if (msg.role === 'user') {
      return `
        <div class="message user">
          <div class="msg-label">👤 你</div>
          <div class="msg-content">${formatMessage(msg.content)}</div>
        </div>`;
    }
    // Assistant message with feedback
    const msgId = msg.id || '';
    const fb = feedbackState[msgId] || '';
    const fbClass = fb ? 'feedback-active' : '';
    return `
      <div class="message assistant">
        <div class="msg-label">🤖 助手</div>
        <div class="msg-content">${formatMessage(msg.content)}</div>
        <div class="feedback-bar ${fbClass}" ${msgId ? `data-msg-id="${msgId}"` : ''}>
          <span class="feedback-label">这条回答有帮助吗？</span>
          <button class="feedback-btn ${fb === 'up' ? 'active' : ''}" onclick="submitFeedback('${msgId}', 'up')" ${fb ? 'disabled' : ''}>👍 有用</button>
          <button class="feedback-btn ${fb === 'down' ? 'active' : ''}" onclick="submitFeedback('${msgId}', 'down')" ${fb ? 'disabled' : ''}>👎 没用</button>
          ${fb ? `<span style="font-size:11px;color:var(--text-light);">已评价</span>` : ''}
        </div>
      </div>`;
  }).join('');
}

function formatMessage(text) {
  // Simple markdown-like formatting
  let html = escapeHtml(text);
  // Bold
  html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  // Line breaks
  html = html.replace(/\n/g, '<br>');
  // Lists
  html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
  html = html.replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>');
  return html;
}

function scrollToBottom() {
  const container = document.getElementById('chat-messages');
  if (container) {
    container.scrollTop = container.scrollHeight;
  }
}

// ============ Recommendation ============
function selectProfileTag(category, value) {
  selectedProfile[category] = value;
  // Update UI
  const container = document.getElementById(`profile-${category}`);
  if (container) {
    container.querySelectorAll('.profile-tag').forEach(tag => {
      tag.classList.toggle('selected', tag.dataset.value === value);
    });
  }
}

async function doRecommend() {
  const btn = document.getElementById('recommend-btn');
  setLoading(btn, true);
  try {
    const res = await fetch(`${API_BASE}/api/recommend/products`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(selectedProfile),
    });
    const data = await res.json();
    if (res.ok) {
      document.getElementById('recommend-result').innerHTML = `
        <div class="recommend-result">${formatMessage(data.recommendations)}</div>`;
      document.getElementById('recommend-result').style.display = 'block';
    } else {
      showToast(data.detail || '推荐失败', 'error');
    }
  } catch (e) {
    showToast('网络错误，请重试', 'error');
  } finally {
    setLoading(btn, false);
  }
}

// ============ Utilities ============
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// ============ Chat History ============
async function loadChatHistory() {
  try {
    const res = await fetch(`${API_BASE}/api/chat-history/`);
    const data = await res.json();
    if (data.history && data.history.length > 0) {
      chatHistory = data.history;
      renderChat();
    }
  } catch (e) {
    console.error('Failed to load chat history:', e);
  }
}

async function saveChatHistory() {
  try {
    await fetch(`${API_BASE}/api/chat-history/save`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ history: chatHistory }),
    });
  } catch (e) {
    console.error('Failed to save chat history:', e);
  }
}

async function clearChatHistory() {
  if (!confirm('确定要清空对话记录吗？')) return;
  try {
    await fetch(`${API_BASE}/api/chat-history/clear`, { method: 'POST' });
    chatHistory = [];
    renderChat();
    showToast('对话已清空', 'success');
  } catch (e) {
    showToast('清空失败', 'error');
  }
}

// ============ Feedback ============
async function submitFeedback(msgId, rating) {
  // Prevent double rating
  if (feedbackState[msgId]) {
    showToast('你已经评价过了', 'info');
    return;
  }
  try {
    const res = await fetch(`${API_BASE}/api/feedback/`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        message_id: msgId,
        rating: rating,
        message_snippet: chatHistory.find(m => m.id === msgId)?.content || '',
      }),
    });
    const data = await res.json();
    if (data.success) {
      feedbackState[msgId] = rating;
      renderChat();  // re-render to update button states
    }
  } catch (e) {
    showToast('反馈提交失败', 'error');
  }
}

// ============ Knowledge Search ============
async function searchKnowledge() {
  const query = document.getElementById('kb-search-input')?.value.trim();
  if (!query) {
    loadKnowledgeList();
    return;
  }
  try {
    const res = await fetch(`${API_BASE}/api/knowledge/search`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ query, limit: 10 }),
    });
    const data = await res.json();
    renderKnowledgeList(data.items, data.query);
  } catch (e) {
    showToast('搜索失败', 'error');
  }
}

function renderKnowledgeList(items, searchQuery = '') {
  const container = document.getElementById('knowledge-list');
  if (!container) return;

  if (!items.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="icon">${searchQuery ? '🔍' : '📚'}</div>
        <p>${searchQuery ? `没有找到与"${escapeHtml(searchQuery)}"相关的文档` : '知识库还是空的'}</p>
        ${!searchQuery ? '<p style="font-size:12px;margin-top:4px;">抓取网页、上传文件或粘贴文字开始吧</p>' : ''}
      </div>`;
    return;
  }

  container.innerHTML = items.map(item => `
    <div class="knowledge-item">
      <div class="info">
        <div class="title">${escapeHtml(item.title)}</div>
        <div class="meta">
          <span class="tag tag-gray">${escapeHtml(item.source)}</span>
          ${searchQuery ? '<span class="tag tag-blue" style="margin-left:6px;">搜索结果</span>' : ''}
          <span style="margin-left:8px;">${item.content_preview || ''}</span>
        </div>
        ${item.distance ? `<div style="font-size:11px;color:var(--text-light);margin-top:2px;">相关度: ${(1 - item.distance).toFixed(2)}</div>` : ''}
      </div>
      <div class="actions">
        <button class="btn btn-sm btn-danger" onclick="deleteKnowledge('${item.id}')">删除</button>
      </div>
    </div>
  `).join('');
}

// ============ Config / Settings ============
async function loadConfig() {
  try {
    const res = await fetch(`${API_BASE}/api/config/`);
    const data = await res.json();
    if (res.ok) {
      document.getElementById('cfg-url').value = data.llm_api_url || '';
      document.getElementById('cfg-key').value = data.llm_api_key_full || '';
      document.getElementById('cfg-model').value = data.llm_model || '';
    }
  } catch (e) {
    console.error('Failed to load config:', e);
  }
}

async function testConfig() {
  const url = document.getElementById('cfg-url').value.trim();
  const key = document.getElementById('cfg-key').value.trim();
  const model = document.getElementById('cfg-model').value.trim();
  const resultDiv = document.getElementById('cfg-result');
  const btn = document.getElementById('cfg-test-btn');

  if (!url || !key) {
    showToast('请填写 API 地址和 API Key', 'error');
    return;
  }

  setLoading(btn, true);
  resultDiv.innerHTML = '<span style="color:var(--text-light);">⏳ 正在测试连接...</span>';

  try {
    const res = await fetch(`${API_BASE}/api/config/test`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ llm_api_url: url, llm_api_key: key, llm_model: model }),
    });
    const data = await res.json();
    if (data.success) {
      resultDiv.innerHTML = `<div style="color:green;padding:8px;background:#f0f9f0;border-radius:6px;">✅ ${escapeHtml(data.message)}</div>`;
    } else {
      resultDiv.innerHTML = `<div style="color:red;padding:8px;background:#fff0f0;border-radius:6px;">❌ ${escapeHtml(data.message)}</div>`;
    }
  } catch (e) {
    resultDiv.innerHTML = `<div style="color:red;">❌ 网络错误：${escapeHtml(e.message)}</div>`;
  } finally {
    setLoading(btn, false);
  }
}

async function saveConfig() {
  const url = document.getElementById('cfg-url').value.trim();
  const key = document.getElementById('cfg-key').value.trim();
  const model = document.getElementById('cfg-model').value.trim();
  const btn = document.getElementById('cfg-save-btn');

  if (!url || !key) {
    showToast('请填写 API 地址和 API Key', 'error');
    return;
  }

  setLoading(btn, true);
  try {
    const res = await fetch(`${API_BASE}/api/config/save`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ llm_api_url: url, llm_api_key: key, llm_model: model }),
    });
    const data = await res.json();
    if (data.success) {
      showToast('配置已保存！请重启后端服务生效。', 'success');
    } else {
      showToast(data.message || '保存失败', 'error');
    }
  } catch (e) {
    showToast('网络错误', 'error');
  } finally {
    setLoading(btn, false);
  }
}

// ============ Initialize ============
document.addEventListener('DOMContentLoaded', () => {
  // Tab navigation
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  // Chat input enter key
  document.getElementById('chat-input')?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  // File upload drag and drop
  const uploadZone = document.getElementById('upload-zone');
  if (uploadZone) {
    uploadZone.addEventListener('dragover', (e) => {
      e.preventDefault();
      uploadZone.style.borderColor = 'var(--lenovo-red)';
    });
    uploadZone.addEventListener('dragleave', () => {
      uploadZone.style.borderColor = '';
    });
    uploadZone.addEventListener('drop', (e) => {
      e.preventDefault();
      uploadZone.style.borderColor = '';
      const file = e.dataTransfer.files[0];
      if (file) handleFileUpload(file);
    });
    uploadZone.addEventListener('click', () => {
      const input = document.getElementById('file-input');
      if (input) input.click();
    });
    document.getElementById('file-input')?.addEventListener('change', (e) => {
      if (e.target.files[0]) handleFileUpload(e.target.files[0]);
    });
  }

  // Knowledge base search
  const searchInput = document.getElementById('kb-search-input');
  if (searchInput) {
    let searchTimer;
    searchInput.addEventListener('input', () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => searchKnowledge(), 500);
    });
    searchInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        searchKnowledge();
      }
    });
  }

  // Load initial data
  loadKnowledgeList();
  renderChat();
});
