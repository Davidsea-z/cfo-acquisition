import axios from 'axios';

// 本地后端
const API_BASE = 'http://127.0.0.1:8000';

const client = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

// 请求拦截
client.interceptors.request.use(
  config => config,
  error => Promise.reject(error)
);

// 响应拦截
client.interceptors.response.use(
  response => response,
  error => {
    console.error('API Error:', error.response || error.message || error);
    return Promise.reject(error);
  }
);

// ============ 对话API ============

// 获取或创建session_id
const getSessionId = () => {
  let sessionId = localStorage.getItem('cfo_session_id');
  if (!sessionId) {
    sessionId = 'session_' + Date.now() + '_' + Math.random().toString(36).substring(2, 11);
    localStorage.setItem('cfo_session_id', sessionId);
  }
  return sessionId;
};

export interface ChatRequest {
  session_id?: string;  // 会话ID
  merchant_id?: string;
  merchant_name?: string;
  location?: string;
  category?: string;
  scores?: { heaven: number; hell: number; quality: number };
  six_dimensional_code?: string;
  message: string;
  conversation_history?: Array<{ role: string; content: string }>;
  collected_fields?: Record<string, any>;
}

export interface ChatResponse {
  response: string;
  merchant_id?: string;
  source: string;
  worker_id?: string;
  session_id?: string;
}

export const chat = (data: ChatRequest) => {
  // 自动添加session_id
  const payload = { ...data, session_id: data.session_id || getSessionId() };
  return client.post<ChatResponse>('/api/chat', payload);
};

// 流式对话 - 使用fetch接收SSE
export interface StreamMessage {
  content: string;
  done: boolean;
  source?: string;
  worker_id?: string;
  session_id?: string;
}

export type StreamCallback = (message: StreamMessage) => void;

export const chatStream = async (data: ChatRequest, onMessage: StreamCallback, onError?: (error: any) => void) => {
  try {
    // 自动添加session_id
    const payload = { ...data, session_id: data.session_id || getSessionId() };

    const response = await fetch(`${API_BASE}/api/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('无法读取响应');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true });

      // 处理SSE数据块
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const jsonStr = line.slice(6);
          if (jsonStr.trim() === '[DONE]') {
            return;
          }
          try {
            const message = JSON.parse(jsonStr) as StreamMessage;
            onMessage(message);
            if (message.done) {
              return;
            }
          } catch (e) {
            console.error('解析SSE数据失败:', e);
          }
        }
      }
    }
  } catch (error) {
    console.error('流式对话失败:', error);
    onError?.(error);
  }
};

export const getQuickQuestions = () =>
  client.get('/api/quick-questions');

// ============ 商户API ============

export interface Merchant {
  id: string;
  name: string;
  brand_name?: string;
  category?: string;
  location?: string;
  address?: string;
  mall_name?: string;
  avg_price?: number;
  rating?: number;
  review_count?: number;
  scores?: { heaven: number; hell: number; quality: number };
  six_dimensional_code?: string;
}

export const getMerchants = (params?: { city?: string; category?: string; keyword?: string; page?: number; page_size?: number }) =>
  client.get('/api/merchants', { params });

export const getMerchant = (id: string) =>
  client.get<Merchant>(`/api/merchants/${id}`);

export const getNearbyMerchants = (lat: number, lng: number, radius?: number, category?: string, limit?: number) =>
  client.get('/api/merchants/nearby', { params: { lat, lng, radius, category, limit } });

// ============ 线索API ============

export interface Lead {
  id: string;
  merchant_id: string;
  merchant_name: string;
  status: string;
  financing_needs?: number;
  financing_purpose?: string;
  assigned_to?: string;
  contact_date?: string;
  next_followup?: string;
  notes?: string;
  created_at: string;
}

export const getLeads = (params?: { status?: string; assigned_to?: string; page?: number; page_size?: number }) =>
  client.get('/api/leads', { params });

export const createLead = (data: { merchant_id: string; merchant_name: string; financing_needs?: number; financing_purpose?: string; assigned_to?: string; notes?: string }) =>
  client.post<Lead>('/api/leads', data);

export const updateLead = (id: string, data: Partial<Lead>) =>
  client.put<Lead>(`/api/leads/${id}`, data);

export const getLeadsStats = () =>
  client.get('/api/leads/stats');

// ============ OpenClaw中台API ============

export interface OpenClawStatus {
  status: string;
  data?: any;
  error?: string;
}

export const getOpenClawStatus = () =>
  client.get<OpenClawStatus>('/api/openclaw/status');

export const getOpenClawSessions = () =>
  client.get<OpenClawStatus>('/api/openclaw/sessions');

export const getOpenClawConfig = () =>
  client.get<OpenClawStatus>('/api/openclaw/config');

export const restartOpenClaw = () =>
  client.post<{status: string; message?: string; error?: string}>('/api/openclaw/restart');

// 模型管理
export interface ModelList {
  status: string;
  current_model: string;
  models: {
    claude: string[];
    gpt: string[];
    qwen: string[];
    deepseek: string[];
    gemini: string[];
    kimi: string[];
  };
  all_models: string[];
}

export const getAvailableModels = () =>
  client.get<ModelList>('/api/openclaw/models');

export const getCurrentModel = () =>
  client.get<{status: string; model: string}>('/api/openclaw/model');

export const setCurrentModel = (model: string) =>
  client.post<{status: string; model: string; message?: string}>('/api/openclaw/model', { model });

// 地理编码
export const reverseGeocode = (lat: number, lng: number) =>
  client.get<{status: string; data?: { city: string; district: string; province: string; formatted: string }; error?: string}>('/api/geocode', { params: { lat, lng } });

// 附近POI（百度地图）- 根据用户类型
export const getNearbyPoi = (lat: number, lng: number, radius: number = 3000, userType: string = '餐饮') =>
  client.get<{status: string; data?: { user_type: string; merchants: any[] }; error?: string}>('/api/nearby-poi', { params: { lat, lng, radius, user_type: userType } });

// 本地资讯
export interface LocalNews {
  location: string;
  local_news: string[];
  industry_news: string[];
}

export const getLocalNews = (district: string) =>
  client.get<{status: string; data: LocalNews}>('/api/local-news', { params: { district } });

export const getLocalMerchants = (district: string, city: string = '广州') =>
  client.get<{status: string; data: any[]}>('/api/local-merchants', { params: { district, city } });

export const getNearbyMerchantsByCoords = (lat: number, lng: number, radius: number = 3) =>
  client.get<{status: string; data: any[]}>('/api/nearby-merchants', { params: { lat, lng, radius } });

// ============ 投资方案API ============

export const generateAssessment = (collectedFields: Record<string, any>, merchantName?: string, location?: string, category?: string) =>
  client.post<{status: string; data?: { assessment: string; fields_summary: any }; error?: string}>(
    '/api/assessment',
    {
      collected_fields: collectedFields,
      merchant_name: merchantName,
      location: location,
      category: category
    }
  );

export default client;