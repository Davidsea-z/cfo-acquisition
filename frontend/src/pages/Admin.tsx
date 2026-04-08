import { useState, useEffect } from 'react';
import { Card, Table, Tag, Button, Space, Select, Tabs, Statistic, Row, Col, Spin, Alert, Divider, message } from 'antd';
import { TeamOutlined, ShopOutlined, RiseOutlined, CalendarOutlined, RobotOutlined, ReloadOutlined, SettingOutlined, CloudServerOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { getOpenClawStatus, getOpenClawSessions, getOpenClawConfig, restartOpenClaw, OpenClawStatus, getAvailableModels, setCurrentModel as setModelApi } from '../api/client';

interface Lead {
  id: string;
  merchant_name: string;
  status: string;
  financing_needs?: number;
  financing_purpose?: string;
  assigned_to: string;
  contact_date?: string;
  next_followup?: string;
}

const mockLeads: Lead[] = [
  { id: 'l1', merchant_name: '海底捞火锅（福田店）', status: 'qualified', financing_needs: 500000, financing_purpose: '开新店', assigned_to: '张三', contact_date: '2026-04-01', next_followup: '2026-04-05' },
  { id: 'l2', merchant_name: '瑞幸咖啡（南山店）', status: 'new', financing_needs: undefined, financing_purpose: undefined, assigned_to: '李四', contact_date: '2026-04-04', next_followup: undefined },
  { id: 'l3', merchant_name: '奈雪的茶（罗湖店）', status: 'contacting', financing_needs: 300000, financing_purpose: '备货', assigned_to: '王五', contact_date: '2026-04-02', next_followup: '2026-04-06' },
  { id: 'l4', merchant_name: '木屋烧烤（宝安店）', status: 'converted', financing_needs: 800000, financing_purpose: '装修升级', assigned_to: '张三', contact_date: '2026-03-28', next_followup: undefined },
  { id: 'l5', merchant_name: '喜茶（福田店）', status: 'lost', financing_needs: undefined, financing_purpose: undefined, assigned_to: '李四', contact_date: '2026-03-25', next_followup: undefined },
];

const statusMap: Record<string, { color: string; text: string }> = {
  new: { color: 'blue', text: '新建' },
  contacting: { color: 'orange', text: '联系中' },
  qualified: { color: 'green', text: '意向' },
  converted: { color: 'gold', text: '成交' },
  lost: { color: 'red', text: '流失' },
};

export default function Admin() {
  const [activeTab, setActiveTab] = useState('dashboard');

  const leadColumns: ColumnsType<Lead> = [
    { title: '商户', dataIndex: 'merchant_name', key: 'merchant_name' },
    { title: '状态', dataIndex: 'status', key: 'status', render: (status: string) => (
      <Tag color={statusMap[status]?.color}>{statusMap[status]?.text}</Tag>
    )},
    { title: '融资需求', dataIndex: 'financing_needs', key: 'financing_needs', render: (v) => v ? `¥${v.toLocaleString()}` : '-' },
    { title: '用途', dataIndex: 'financing_purpose', key: 'financing_purpose' },
    { title: '分配给', dataIndex: 'assigned_to', key: 'assigned_to' },
    { title: '下次跟进', dataIndex: 'next_followup', key: 'next_followup' },
    { title: '操作', key: 'action', render: () => (
      <Space>
        <Button size="small">查看</Button>
        <Button size="small">跟进</Button>
      </Space>
    )},
  ];

  const tabItems = [
    { key: 'dashboard', label: '📊 仪表盘' },
    { key: 'leads', label: '📋 线索管理' },
    { key: 'merchants', label: '👥 商户管理' },
    { key: 'openclaw', label: '🤖 OpenClaw中台' },
    { key: 'settings', label: '⚙️ 系统配置' },
  ];

  return (
    <div className="min-h-screen bg-gray-100">
      {/* 顶部导航 */}
      <div className="bg-white shadow-sm">
        <div className="max-w-6xl mx-auto px-4 py-3 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <ShopOutlined className="text-blue-500 text-xl" />
            <span className="font-bold text-lg">获客系统管理后台</span>
          </div>
          <div className="flex items-center gap-4">
            <span className="text-gray-500">当前用户：管理员</span>
            <Button>退出</Button>
          </div>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6">
        <Tabs
          activeKey={activeTab}
          onChange={setActiveTab}
          items={tabItems}
        />

        {activeTab === 'dashboard' && (
          <div className="space-y-6">
            {/* 统计卡片 */}
            <Row gutter={16}>
              <Col span={6}>
                <Card>
                  <Statistic title="今日新增" value={12} prefix={<TeamOutlined />} />
                </Card>
              </Col>
              <Col span={6}>
                <Card>
                  <Statistic title="待跟进" value={8} prefix={<CalendarOutlined />} valueStyle={{ color: 'orange' }} />
                </Card>
              </Col>
              <Col span={6}>
                <Card>
                  <Statistic title="意向客户" value={5} prefix={<ShopOutlined />} valueStyle={{ color: 'green' }} />
                </Card>
              </Col>
              <Col span={6}>
                <Card>
                  <Statistic title="本月成交" value={3} prefix={<RiseOutlined />} valueStyle={{ color: 'gold' }} />
                </Card>
              </Col>
            </Row>

            {/* 线索列表 */}
            <Card title="最近线索">
              <Table
                dataSource={mockLeads}
                columns={leadColumns}
                rowKey="id"
                pagination={{ pageSize: 5 }}
                size="small"
              />
            </Card>
          </div>
        )}

        {activeTab === 'leads' && (
          <Card title="线索管理">
            <div className="mb-4 flex justify-between">
              <Space>
                <Select placeholder="状态" style={{ width: 120 }} allowClear>
                  <Select.Option value="new">新建</Select.Option>
                  <Select.Option value="contacting">联系中</Select.Option>
                  <Select.Option value="qualified">意向</Select.Option>
                  <Select.Option value="converted">成交</Select.Option>
                  <Select.Option value="lost">流失</Select.Option>
                </Select>
                <Select placeholder="分配给" style={{ width: 120 }} allowClear>
                  <Select.Option value="张三">张三</Select.Option>
                  <Select.Option value="李四">李四</Select.Option>
                  <Select.Option value="王五">王五</Select.Option>
                </Select>
              </Space>
              <Button type="primary">新建线索</Button>
            </div>
            <Table
              dataSource={mockLeads}
              columns={leadColumns}
              rowKey="id"
              pagination={{ pageSize: 10 }}
            />
          </Card>
        )}

        {activeTab === 'merchants' && (
          <Card title="商户管理">
            <p className="text-gray-500">商户管理功能开发中...</p>
          </Card>
        )}

        {activeTab === 'openclaw' && <OpenClawPanel />}

        {activeTab === 'settings' && (
          <Card title="系统配置">
            <div className="space-y-4">
              <div>
                <label className="block text-gray-600 mb-2">AI模型选择</label>
                <Select defaultValue="cloud-qwen3" style={{ width: 200 }}>
                  <Select.Option value="cloud-qwen3">Qwen3 Max</Select.Option>
                  <Select.Option value="cloud-sonnet">Claude Sonnet 4.6</Select.Option>
                  <Select.Option value="cloud-gpt">GPT-5.2</Select.Option>
                </Select>
              </div>
              <div>
                <label className="block text-gray-600 mb-2">响应超时时间</label>
                <Select defaultValue="10" style={{ width: 200 }}>
                  <Select.Option value="5">5秒</Select.Option>
                  <Select.Option value="10">10秒</Select.Option>
                  <Select.Option value="30">30秒</Select.Option>
                </Select>
              </div>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}

// OpenClaw 中台面板组件
function OpenClawPanel() {
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<OpenClawStatus | null>(null);
  const [sessions, setSessions] = useState<OpenClawStatus | null>(null);
  const [config, setConfig] = useState<OpenClawStatus | null>(null);
  const [modelList, setModelList] = useState<any>(null);
  const [currentModel, setCurrentModel] = useState<string>('claude-sonnet-4-6');
  const [modelLoading, setModelLoading] = useState(false);

  const loadStatus = async () => {
    setLoading(true);
    try {
      const [s, ses, c, models] = await Promise.all([
        getOpenClawStatus(),
        getOpenClawSessions(),
        getOpenClawConfig(),
        getAvailableModels()
      ]);
      setStatus(s.data);
      setSessions(ses.data);
      setConfig(c.data);
      if (models.data?.status === 'ok') {
        setModelList(models.data);
        setCurrentModel(models.data.current_model);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handleRestart = async () => {
    setLoading(true);
    try {
      await restartOpenClaw();
      await loadStatus();
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handleModelChange = async (model: string) => {
    setModelLoading(true);
    try {
      await setModelApi(model);
      setCurrentModel(model);
      message.success(`已切换到模型: ${model}`);
    } catch (e: any) {
      message.error('切换失败');
    } finally {
      setModelLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center">
        <h2 className="text-lg font-bold">🤖 OpenClaw 中台管理</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={loadStatus} loading={loading}>
            刷新
          </Button>
          <Button icon={<ReloadOutlined />} onClick={handleRestart} loading={loading} danger>
            重启服务
          </Button>
        </Space>
      </div>

      {loading && <Spin tip="加载中..." />}

      {/* 模型选择 */}
      <Card title="🧠 模型管理">
        <div className="space-y-4">
          <div className="flex items-center gap-4">
            <span className="text-gray-600">当前模型:</span>
            <Select
              value={currentModel}
              onChange={handleModelChange}
              loading={modelLoading}
              style={{ minWidth: 300 }}
              showSearch
              filterOption={(input, option: any) =>
                (option?.label ?? '').toLowerCase().includes(input.toLowerCase())
              }
            >
              {modelList?.models?.claude?.map((m: string) => (
                <Select.Option key={m} value={m}>🔵 Claude - {m}</Select.Option>
              ))}
              {modelList?.models?.gpt?.map((m: string) => (
                <Select.Option key={m} value={m}>🟢 GPT - {m}</Select.Option>
              ))}
              {modelList?.models?.qwen?.map((m: string) => (
                <Select.Option key={m} value={m}>🟠 Qwen - {m}</Select.Option>
              ))}
              {modelList?.models?.deepseek?.map((m: string) => (
                <Select.Option key={m} value={m}>🔷 DeepSeek - {m}</Select.Option>
              ))}
              {modelList?.models?.gemini?.map((m: string) => (
                <Select.Option key={m} value={m}>🌟 Gemini - {m}</Select.Option>
              ))}
              {modelList?.models?.kimi?.map((m: string) => (
                <Select.Option key={m} value={m}>🐱 Kimi - {m}</Select.Option>
              ))}
            </Select>
          </div>
          <div className="text-xs text-gray-400">
            共 {modelList?.all_models?.length || 0} 个可用模型
          </div>
        </div>
      </Card>

      <Row gutter={16}>
        <Col span={12}>
          <Card title="📊 服务状态" loading={loading}>
            {status?.status === 'ok' ? (
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">Gateway:</span>
                  <Tag color="green">运行中</Tag>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">模式:</span>
                  <span>{status?.data?.gateway?.mode || 'local'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">端口:</span>
                  <span>{status?.data?.gateway?.port || '18789'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Agents:</span>
                  <span>{status?.data?.Agents || '1'}</span>
                </div>
              </div>
            ) : (
              <Alert type="error" message={status?.error || '获取状态失败'} />
            )}
          </Card>
        </Col>

        <Col span={12}>
          <Card title="⚙️ OpenClaw配置" loading={loading}>
            {config?.status === 'ok' ? (
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">当前模型:</span>
                  <Tag color="blue">{currentModel}</Tag>
                </div>
                <Divider />
                <div className="text-gray-500">备用模型:</div>
                <div className="flex flex-wrap gap-2">
                  {modelList?.models?.claude?.slice(0, 3).map((m: string) => (
                    <Tag key={m}>{m}</Tag>
                  ))}
                </div>
              </div>
            ) : (
              <Alert type="warning" message="无法获取配置" />
            )}
          </Card>
        </Col>
      </Row>

      <Card title="🔗 连接信息" loading={loading}>
        <Row gutter={16}>
          <Col span={8}>
            <Statistic
              title="Gateway URL"
              value="ws://127.0.0.1:18789"
              prefix={<CloudServerOutlined />}
            />
          </Col>
          <Col span={8}>
            <Statistic
              title="Dashboard"
              value="http://127.0.0.1:18789/"
              prefix={<SettingOutlined />}
            />
          </Col>
          <Col span={8}>
            <Statistic
              title="状态"
              value="正常"
              prefix={<RobotOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Col>
        </Row>
      </Card>

      <Card title="📝 活跃会话" loading={loading}>
        {sessions?.status === 'ok' ? (
          <div className="text-gray-500">
            {sessions?.data?.message || '暂无活跃会话'}
          </div>
        ) : (
          <div className="text-gray-500">无法获取会话信息</div>
        )}
      </Card>
    </div>
  );
}