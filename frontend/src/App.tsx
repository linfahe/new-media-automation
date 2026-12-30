import { useEffect, useMemo, useState } from 'react'
import {
  App as AntApp,
  Button,
  Card,
  Empty,
  Form,
  Input,
  Layout,
  Menu,
  Space,
  Statistic,
  Tag,
  Typography,
  message,
} from 'antd'
import {
  CalendarOutlined,
  FileTextOutlined,
  FolderOpenOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  SettingOutlined,
  TeamOutlined,
} from '@ant-design/icons'
import { api, ApiError } from './api/client'
import type { ContentItem, ContentOverview, User } from './types'

const { Header, Sider, Content } = Layout

function LoginPage({ onLoggedIn }: { onLoggedIn: (user: User) => void }) {
  const [loading, setLoading] = useState(false)
  const [form] = Form.useForm<{ email: string; password: string }>()

  const submit = async (values: { email: string; password: string }) => {
    setLoading(true)
    try {
      const result = await api.login(values.email, values.password)
      window.localStorage.setItem(api.tokenKey, result.token)
      onLoggedIn(result.user)
      message.success('登录成功')
    } catch (error) {
      message.error(error instanceof Error ? error.message : '登录失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-decoration">
        <div className="brand-mark">新</div>
        <Typography.Title level={1}>新媒体自动化</Typography.Title>
        <Typography.Paragraph>
          让内容团队用一个清晰的工作台，管理内容资产和后续渠道接入。
        </Typography.Paragraph>
      </div>
      <Card className="login-card" bordered={false}>
        <Typography.Title level={2}>欢迎回来</Typography.Title>
        <Typography.Paragraph type="secondary">登录内容管理平台</Typography.Paragraph>
        <Form form={form} layout="vertical" onFinish={submit} requiredMark={false}>
          <Form.Item label="邮箱" name="email" rules={[{ required: true, type: 'email', message: '请输入有效邮箱' }]}>
            <Input size="large" placeholder="admin@example.com" autoComplete="email" />
          </Form.Item>
          <Form.Item label="密码" name="password" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password size="large" placeholder="请输入密码" autoComplete="current-password" />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={loading}>
            登录
          </Button>
        </Form>
        <Typography.Paragraph className="login-hint" type="secondary">
          首次运行使用 .env 中配置的管理员账号。
        </Typography.Paragraph>
      </Card>
    </div>
  )
}

function Dashboard({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [collapsed, setCollapsed] = useState(false)
  const [overview, setOverview] = useState<ContentOverview | null>(null)
  const [contentItems, setContentItems] = useState<ContentItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.overview(), api.listContent()])
      .then(([nextOverview, content]) => {
        setOverview(nextOverview)
        setContentItems(content.items)
      })
      .catch((error) => {
        if (error instanceof ApiError && error.status === 401) onLogout()
        else message.error(error instanceof Error ? error.message : '无法加载内容概览')
      })
      .finally(() => setLoading(false))
  }, [onLogout])

  const menuItems = useMemo(() => [
    { key: 'overview', icon: <FolderOpenOutlined />, label: '内容首页' },
    { key: 'library', icon: <FileTextOutlined />, label: '内容库' },
    { key: 'calendar', icon: <CalendarOutlined />, label: '内容日历' },
    { key: 'channels', icon: <TeamOutlined />, label: '渠道管理' },
    { key: 'settings', icon: <SettingOutlined />, label: '系统设置' },
  ], [])

  return (
    <Layout className="app-layout">
      <Sider collapsible collapsed={collapsed} trigger={null} className="app-sider">
        <div className="sider-brand">
          <div className="brand-mark small">新</div>
          {!collapsed && <span>新媒体自动化</span>}
        </div>
        <Menu theme="dark" mode="inline" defaultSelectedKeys={['overview']} items={menuItems} />
      </Sider>
      <Layout>
        <Header className="app-header">
          <Button
            type="text"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={() => setCollapsed((value) => !value)}
          />
          <Space size="middle">
            <span className="user-name">{user.display_name}</span>
            <Button type="text" icon={<LogoutOutlined />} onClick={onLogout}>退出</Button>
          </Space>
        </Header>
        <Content className="app-content">
          <div className="page-heading">
            <div>
              <Typography.Title level={2}>内容首页</Typography.Title>
              <Typography.Paragraph type="secondary">从这里开始规划和管理你的内容工作流。</Typography.Paragraph>
            </div>
            <Tag color="cyan">基础版本</Tag>
          </div>
          <div className="stats-grid">
            <Card loading={loading}><Statistic title="内容总数" value={overview?.summary.total ?? 0} /></Card>
            <Card loading={loading}><Statistic title="草稿" value={overview?.summary.drafts ?? 0} /></Card>
            <Card loading={loading}><Statistic title="已发布" value={overview?.summary.published ?? 0} /></Card>
          </div>
          <Card className="workspace-card" title="内容工作区" bordered={false}>
            {contentItems.length === 0 ? (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="还没有内容，后续可从内容库开始创建" />
            ) : (
              <div className="content-list">
                {contentItems.map((item) => (
                  <Card.Grid key={item.id} hoverable className="module-card">
                    <Typography.Title level={5}>{item.title}</Typography.Title>
                    <Typography.Paragraph type="secondary">{item.status}</Typography.Paragraph>
                  </Card.Grid>
                ))}
              </div>
            )}
            <div className="module-list">
              {(overview?.modules ?? []).map((module) => (
                <Card.Grid key={module.key} hoverable className="module-card">
                  <Typography.Title level={5}>{module.label}</Typography.Title>
                  <Typography.Paragraph type="secondary">{module.description}</Typography.Paragraph>
                  <Button type="link" disabled>即将开放</Button>
                </Card.Grid>
              ))}
            </div>
          </Card>
        </Content>
      </Layout>
    </Layout>
  )
}

function Application() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(true)

  const logout = async () => {
    try { await api.logout() } catch { /* A stale token can be cleared locally. */ }
    window.localStorage.removeItem(api.tokenKey)
    setUser(null)
  }

  useEffect(() => {
    if (!window.localStorage.getItem(api.tokenKey)) {
      setChecking(false)
      return
    }
    api.me()
      .then(setUser)
      .catch(() => window.localStorage.removeItem(api.tokenKey))
      .finally(() => setChecking(false))
  }, [])

  if (checking) return <div className="loading-page">正在加载...</div>
  if (!user) return <LoginPage onLoggedIn={setUser} />
  return <Dashboard user={user} onLogout={logout} />
}

export default function App() {
  return <AntApp><Application /></AntApp>
}
