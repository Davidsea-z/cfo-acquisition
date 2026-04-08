import { useState, useEffect, useRef } from 'react';
import { Input, Button, Card, Spin, message, Select, Tag, Progress } from 'antd';
import { SendOutlined, EnvironmentOutlined, ThunderboltOutlined, CheckCircleOutlined } from '@ant-design/icons';
import { getQuickQuestions, getNearbyPoi, reverseGeocode, getLocalNews, LocalNews, generateAssessment, chatStream, StreamMessage, createLead } from '../api/client';

const { TextArea } = Input;

interface Message {
  role: 'user' | 'ai';
  content: string;
  source?: string;
  workerId?: string;
}

interface Merchant {
  name: string;
  address?: string;
  category?: string;
  rating?: string;
  distance?: string;
  type?: string;
}

interface NearbyPoiData {
  user_type: string;
  merchants: Merchant[];
}

interface QuickQuestion {
  id: number;
  text: string;
}

// 核心字段定义
const CORE_FIELDS = [
  { key: 'store_name', label: '门店名称', placeholder: '请输入门店名称' },
  { key: 'brand_name', label: '所属品牌', placeholder: '请输入品牌名称' },
  { key: 'revenue_3m_avg', label: '日均流水', placeholder: '如：15000元' },
  { key: 'revenue_trend', label: '流水趋势', isSelect: true, options: ['上升', '平稳', '下降'] },
  { key: 'funding_amount', label: '期望金额', placeholder: '如：50万元' },
  { key: 'funding_purpose', label: '资金用途', isSelect: true, options: ['开店', '装修', '设备', '周转', '扩张'] },
];

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([
    { role: 'ai', content: '您好！我是滴灌通融资顾问。请问有什么可以帮您？' }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [quickQuestions, setQuickQuestions] = useState<QuickQuestion[]>([]);
  const [nearbyPoi, setNearbyPoi] = useState<NearbyPoiData | null>(null);
  const [userType, setUserType] = useState<string>('餐饮');
  const [location, setLocation] = useState<string>('定位中...');
  const [localNews, setLocalNews] = useState<LocalNews | null>(null);

  // 新增：字段收集状态
  const [collectedFields, setCollectedFields] = useState<Record<string, any>>({});
  const [sessionId, setSessionId] = useState<string>('');

  // 初始化sessionId
  useEffect(() => {
    const stored = localStorage.getItem('cfo_session_id');
    if (stored) {
      setSessionId(stored);
    } else {
      const newId = 'session_' + Date.now() + '_' + Math.random().toString(36).substring(2, 11);
      localStorage.setItem('cfo_session_id', newId);
      setSessionId(newId);
    }
  }, []);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // 滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // 加载附近POI（百度地图）
  const loadNearbyPoi = async (lat: number, lng: number, type: string = '餐饮') => {
    try {
      const res = await getNearbyPoi(lat, lng, 3000, type);
      if (res.data?.status === 'ok' && res.data?.data) {
        setNearbyPoi(res.data.data);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const loadLocalNews = async (district: string) => {
    try {
      const res = await getLocalNews(district);
      if (res.data?.status === 'ok' && res.data?.data) {
        setLocalNews(res.data.data);
      }
    } catch (e) {
      console.error(e);
    }
  };

  // 加载快速提问
  useEffect(() => {
    loadQuickQuestions();
    // 获取用户位置
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        async (position) => {
          const { latitude, longitude } = position.coords;
          // 通过后端调用百度API逆坐标
          try {
            const res = await reverseGeocode(latitude, longitude);
            if (res.data?.status === 'ok' && res.data?.data) {
              const { city, district } = res.data.data;
              if (city || district) {
                const loc = city && district ? `${city}·${district}` : (city || district);
                setLocation(loc);
                // 根据坐标获取附近商户
                loadNearbyPoi(latitude, longitude, userType);
                loadLocalNews(district);
                return;
              }
            }
          } catch (e) {
            console.error('逆坐标失败:', e);
          }
          // 失败则显示坐标，用默认
          setLocation('深圳·福田区');
          loadNearbyPoi(22.54, 114.06, userType);
          loadLocalNews('福田区');
        },
        (error) => {
          console.log('获取位置失败:', error.message);
          setLocation('深圳·福田区');
          loadNearbyPoi(22.54, 114.06, userType);
        },
        { enableHighAccuracy: false, timeout: 30000, maximumAge: 300000 }
      );
    } else {
      setLocation('深圳·福田区');
      loadNearbyPoi(22.54, 114.06, userType);
    }
  }, []);

  const loadQuickQuestions = async () => {
    try {
      const res = await getQuickQuestions();
      setQuickQuestions(res.data.questions);
    } catch (e) {
      console.error(e);
    }
  };

  const handleSend = async () => {
    if (!input.trim()) return;

    // 检查是否触发生成方案
    const generateKeywords = ['生成方案', '给我方案', '看看方案', '评估一下', '能贷多少', '能投多少'];
    const isGenerateRequest = generateKeywords.some(k => input.includes(k));

    const userMsg: Message = { role: 'user', content: input };
    setMessages(prev => [...prev, userMsg]);
    setInput('');

    // 创建AI消息占位
    const aiMsg: Message = { role: 'ai', content: '', source: 'mcisaas', workerId: 'streaming' };
    setMessages(prev => [...prev, aiMsg]);
    setLoading(true);

    try {
      const merchant = nearbyPoi?.merchants[0];

      // 如果是生成方案请求且已有核心字段
      if (isGenerateRequest && collectedFields.revenue_3m_avg && collectedFields.funding_amount) {
        const res = await generateAssessment(
          collectedFields,
          collectedFields.store_name || undefined,
          location,
          merchant?.type
        );
        if (res.data?.status === 'ok' && res.data?.data) {
          // 更新AI消息
          setMessages(prev => prev.map(m =>
            m === aiMsg || (m.role === 'ai' && m.workerId === 'streaming')
              ? { ...m, content: res.data?.data?.assessment || '', source: 'mcisaas', workerId: 'assessment' }
              : m
          ));
        }
        setLoading(false);
        return;
      }

      // 使用流式对话
      let fullContent = '';

      // 只发送用户明确提供的门店名称，不自动用附近商户
      const userStoreName = collectedFields.store_name;

      await chatStream(
        {
          session_id: sessionId,
          merchant_name: userStoreName || undefined,  // 只发送用户填写的店名
          location: location,
          category: merchant?.type,
          message: input,
          conversation_history: messages.map(m => ({ role: m.role, content: m.content })),
          collected_fields: collectedFields
        },
        (msg: StreamMessage) => {
          if (!msg.done) {
            fullContent += msg.content;
            // 实时更新消息内容
            setMessages(prev => prev.map(m =>
              m === aiMsg || (m.role === 'ai' && m.workerId === 'streaming')
                ? { ...m, content: fullContent }
                : m
            ));
          } else {
            // 完成时更新源信息
            setMessages(prev => prev.map(m =>
              m === aiMsg || (m.role === 'ai' && m.workerId === 'streaming')
                ? { ...m, source: msg.source || 'mcisaas', workerId: msg.worker_id || 'ai-1' }
                : m
            ));

            // 从AI回复中提取字段 [字段:store_name=xxx,revenue_3m_avg=xxx] 格式
            const fieldMatch = fullContent.match(/\[字段:([^\]]+)\]/);
            if (fieldMatch) {
              const fieldStr = fieldMatch[1];
              const aiExtractedFields: Record<string, any> = {};
              fieldStr.split(',').forEach(pair => {
                const [key, value] = pair.split('=');
                if (key && value && CORE_FIELDS.some(f => f.key === key)) {
                  aiExtractedFields[key] = value.trim();
                }
              });
              if (Object.keys(aiExtractedFields).length > 0) {
                setCollectedFields(prev => ({ ...prev, ...aiExtractedFields }));
              }
            }

            // AI回复完成后，自动创建线索（如果有核心信息）
            const finalFields = { ...collectedFields };
            if ((finalFields.revenue_3m_avg || finalFields.funding_amount) && finalFields.store_name) {
              // 使用自执行async函数
              (async () => {
                try {
                  await createLead({
                    merchant_id: `auto_${Date.now()}`,
                    merchant_name: finalFields.store_name,
                    financing_needs: finalFields.funding_amount ? parseInt(finalFields.funding_amount) * 10000 : undefined,
                    financing_purpose: finalFields.funding_purpose,
                    notes: `日均流水: ${finalFields.revenue_3m_avg}元, 趋势: ${finalFields.revenue_trend || '待确认'}, 来源: AI对话`
                  });
                  console.log('✅ 线索已自动创建');
                } catch (e) {
                  console.error('创建线索失败:', e);
                }
              })();
            }
          }
        },
        (error: any) => {
          console.error('流式对话错误:', error);
          message.error('对话失败，请稍后重试');
          setMessages(prev => prev.map(m =>
            m === aiMsg || (m.role === 'ai' && m.workerId === 'streaming')
              ? { ...m, content: '对话失败，请稍后重试', source: 'error', workerId: 'error' }
              : m
          ));
        }
      );

      // 尝试从AI回复中提取字段
      const newFields = { ...collectedFields };
      const aiResponse = fullContent;

      // 门店名称 - 从用户输入中提取
      if (!newFields.store_name) {
        // 从用户输入中提取
        const nameMatch = input.match(/(?:店名|叫|名字|我叫|是)[是为]?(.+?)[，。,\.；;]/);
        if (nameMatch) newFields.store_name = nameMatch[1].trim();
      }

      // 所属品牌
      if (!newFields.brand_name && (input.includes('品牌') || input.includes('加盟'))) {
        const brandMatch = input.match(/品牌[是叫]?(.+?)[，。,\.]/);
        if (brandMatch) newFields.brand_name = brandMatch[1].trim();
      }

      // 日均流水 - 支持多种格式，需要更精确
      if (!newFields.revenue_3m_avg) {
        // "月流水10万" -> 100000/30 = 3333
        const monthlyMatch = input.match(/月流水(\d+)\s*[万w]?/i) || aiResponse.match(/月流水(\d+)\s*[万w]?/i);
        if (monthlyMatch) {
          const val = parseInt(monthlyMatch[1]) * (monthlyMatch[0].includes('万') ? 10000 : 1);
          newFields.revenue_3m_avg = Math.round(val / 30).toString();
        }
        // "日均流水3000" 或 "每天3000"，排除"多少钱"这类问句
        const dailyMatch = input.match(/(?:日均|每天|一天)\s*流水?\s*(\d+)/i) ||
                          aiResponse.match(/(?:日均|每天|一天)\s*流水?\s*(\d+)/i);
        if (dailyMatch && !dailyMatch[0].includes('?')) newFields.revenue_3m_avg = dailyMatch[1];
      }

      // 流水趋势 - 只从用户输入中提取，需要明确提到"流水"
      if (!newFields.revenue_trend) {
        const userInput = input.toLowerCase();
        if (userInput.includes('流水') && (userInput.includes('稳定') || userInput.includes('平稳'))) {
          newFields.revenue_trend = '平稳';
        } else if (userInput.includes('流水') && (userInput.includes('上升') || userInput.includes('增长') || userInput.includes('变好'))) {
          newFields.revenue_trend = '上升';
        } else if (userInput.includes('流水') && (userInput.includes('下降') || userInput.includes('下滑') || userInput.includes('变差'))) {
          newFields.revenue_trend = '下降';
        }
      }

      // 期望金额（需要更精确匹配）
      if (!newFields.funding_amount) {
        // "需要/想借/要 50万"
        const amountMatch = input.match(/(?:需要|想借|要|申请|融|贷)\s*(\d+)\s*万/i) ||
                          aiResponse.match(/(?:需要|想借|要|申请|融|贷)\s*(\d+)\s*万/i);
        if (amountMatch) newFields.funding_amount = amountMatch[1];
      }

      // 资金用途
      if (!newFields.funding_purpose) {
        if (input.includes('装修')) newFields.funding_purpose = '装修';
        else if (input.includes('设备')) newFields.funding_purpose = '设备';
        else if (input.includes('开店') || input.includes('新店') || input.includes('扩店')) newFields.funding_purpose = '开店';
        else if (input.includes('扩张') || input.includes('扩店')) newFields.funding_purpose = '扩张';
        else if (input.includes('周转')) newFields.funding_purpose = '周转';
      }

      const hasNewFields = Object.keys(newFields).length > Object.keys(collectedFields).length;
      if (hasNewFields) {
        setCollectedFields(newFields);

        // 核心字段收集完（流水+金额）时，提示可以生成方案
        if (newFields.revenue_3m_avg && newFields.funding_amount && (!collectedFields.revenue_3m_avg || !collectedFields.funding_amount)) {
          // 可以自动询问是否生成方案，或等待用户触发
        }
      }

    } catch (e: any) {
      console.error('对话错误:', e);
      const errorMsg = e?.response?.data?.detail || e?.response?.data?.response || e.message || '对话失败，请稍后重试';
      message.error(errorMsg);
      setMessages(prev => prev.map(m =>
        m === aiMsg || (m.role === 'ai' && m.workerId === 'streaming')
          ? { ...m, content: errorMsg, source: 'error', workerId: 'error' }
          : m
      ));
    } finally {
      setLoading(false);
    }
  };

  const handleQuickQuestion = (question: string) => {
    setInput(question);
  };

  return (
    <div className="min-h-screen bg-gray-100">
      {/* 顶部导航 */}
      <div className="bg-white shadow-sm sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 py-3 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <ThunderboltOutlined className="text-yellow-500 text-xl" />
            <span className="font-bold text-lg">滴灌通融资助手</span>
          </div>
          <div className="flex items-center gap-2 text-gray-500">
            <EnvironmentOutlined />
            <span>{location}</span>
            <Select
              value={userType}
              onChange={(val) => {
                setUserType(val);
                // 重新加载附近商户
                navigator.geolocation.getCurrentPosition(
                  (pos) => loadNearbyPoi(pos.coords.latitude, pos.coords.longitude, val),
                  () => loadNearbyPoi(23.19, 113.27, val)
                );
              }}
              size="small"
              style={{ width: 80 }}
            >
              <Select.Option value="餐饮">餐饮</Select.Option>
              <Select.Option value="酒店">酒店</Select.Option>
              <Select.Option value="零售">零售</Select.Option>
              <Select.Option value="生活服务">生活服务</Select.Option>
            </Select>
          </div>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* 左侧：资讯和商户信息 */}
          <div className="space-y-4">
            {/* 附近动态 */}
            <Card title="🏠 附近动态" size="small">
              <div className="space-y-2 text-sm text-gray-600">
                {localNews?.local_news?.map((news, i) => (
                  <p key={i}>• {news}</p>
                )) || <p>• 加载中...</p>}
              </div>
            </Card>

            {/* 行业资讯 */}
            <Card title="📊 行业资讯" size="small">
              <div className="space-y-2 text-sm text-gray-600">
                {localNews?.industry_news?.map((news, i) => (
                  <p key={i}>• {news}</p>
                )) || <p>• 加载中...</p>}
              </div>
            </Card>

            {/* 商户信息 */}
            <Card title="🏪 附近商户" size="small">
              {nearbyPoi?.merchants && nearbyPoi.merchants.length > 0 ? (
                <div className="space-y-2">
                  {nearbyPoi.merchants.slice(0, 3).map((m, i) => (
                    <div key={i} className="border-b pb-2 last:border-0">
                      <div className="flex justify-between items-start">
                        <p className="font-medium text-sm">{m.name}</p>
                        {m.distance && <span className="text-xs text-blue-500">{m.distance}m</span>}
                      </div>
                      <p className="text-xs text-gray-400 truncate">{m.address}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-400 text-sm">暂无商户信息</p>
              )}
            </Card>

            {/* 字段收集进度 */}
            <Card
              title="📋 信息收集进度"
              size="small"
              extra={
                (collectedFields.revenue_3m_avg || collectedFields.funding_amount) && (
                  <Button
                    type="primary"
                    size="small"
                    onClick={async () => {
                      if (!collectedFields.revenue_3m_avg || !collectedFields.funding_amount) {
                        message.warning('请先填写日均流水和期望金额');
                        return;
                      }
                      setLoading(true);
                      try {
                        const res = await generateAssessment(
                          collectedFields,
                          collectedFields.store_name || undefined,
                          location,
                          nearbyPoi?.merchants[0]?.type
                        );
                        if (res.data?.status === 'ok' && res.data?.data) {
                          setMessages(prev => [...prev, {
                            role: 'ai',
                            content: res.data?.data?.assessment || '方案生成失败',
                            source: 'mcisaas',
                            workerId: 'assessment'
                          }]);
                        }
                      } catch (e) {
                        message.error('生成方案失败');
                      } finally {
                        setLoading(false);
                      }
                    }}
                  >
                    生成方案
                  </Button>
                )
              }
            >
              <div className="space-y-2">
                {/* 进度条 - 修复：确保始终显示，且有字段时显示具体百分比 */}
                <Progress
                  percent={Math.min(Math.round((Object.keys(collectedFields).length / CORE_FIELDS.length) * 100), 100)}
                  size="small"
                  status={Object.keys(collectedFields).length > 0 ? "normal" : "active"}
                  strokeColor={{ from: '#108ee9', to: '#87d068' }}
                />

                {/* 字段状态列表 */}
                <div className="space-y-1">
                  {CORE_FIELDS.map(field => (
                    <div key={field.key} className="flex items-center justify-between text-sm">
                      <span className="text-gray-600">{field.label}</span>
                      {collectedFields[field.key] ? (
                        <Tag color="green" icon={<CheckCircleOutlined />}>
                          {field.isSelect ? collectedFields[field.key] : '已填'}
                        </Tag>
                      ) : (
                        <Tag color="default">待填</Tag>
                      )}
                    </div>
                  ))}
                </div>

                {/* 提示信息 */}
                {Object.keys(collectedFields).length === 0 && (
                  <p className="text-xs text-gray-400 mt-2">
                    和AI顾问对话时会自动收集信息
                  </p>
                )}
              </div>
            </Card>
          </div>

          {/* 右侧：AI对话 */}
          <div className="md:col-span-2">
            <Card className="h-[600px] flex flex-col overflow-hidden">
              {/* 对话区域 */}
              <div className="flex-1 overflow-y-auto space-y-4 p-4 mb-14">
                {messages.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[80%] p-3 rounded-lg ${
                        msg.role === 'user'
                          ? 'bg-blue-500 text-white'
                          : 'bg-gray-100 text-gray-800'
                      }`}
                    >
                      <div className="text-sm">{msg.content}</div>
                      {msg.role === 'ai' && (
                        <div className="text-xs mt-1 text-gray-400 flex items-center gap-1">
                          <span className={msg.source === 'mcisaas' ? 'text-green-600' : 'text-orange-600'}>
                            {msg.source === 'mcisaas' ? '🤖 AI' : '📋 备用规则'}
                          </span>
                          {msg.workerId && <span>({msg.workerId})</span>}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="flex justify-start">
                    <div className="bg-gray-100 p-3 rounded-lg">
                      <Spin size="small" /> 思考中...
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              {/* 快速提问 */}
              <div className="px-4 py-2 border-t flex flex-wrap gap-2">
                {quickQuestions.slice(0, 4).map(q => (
                  <button
                    key={q.id}
                    onClick={() => handleQuickQuestion(q.text)}
                    className="text-xs bg-gray-100 hover:bg-gray-200 px-2 py-1 rounded text-gray-600"
                  >
                    {q.text}
                  </button>
                ))}
              </div>

              {/* 输入区域 */}
              <div className="p-4 border-t flex gap-2">
                <TextArea
                  value={input}
                  onChange={e => setInput(e.target.value)}
                  onPressEnter={e => {
                    if (!e.shiftKey) {
                      e.preventDefault();
                      handleSend();
                    }
                  }}
                  placeholder="请输入您的问题..."
                  autoSize={{ minRows: 1, maxRows: 4 }}
                  className="flex-1"
                />
                <Button
                  type="primary"
                  icon={<SendOutlined />}
                  onClick={handleSend}
                  loading={loading}
                >
                  发送
                </Button>
              </div>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}