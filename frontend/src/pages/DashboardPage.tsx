import { useEffect, useMemo, useState } from 'react'
import {
  App as AntApp,
  Button,
  Card,
  Empty,
  Layout,
  Menu,
  Space,
  Statistic,
  Tag,
  Typography,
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
import { api, ApiError } from '../api/client'
import type { ContentItem, ContentOverview, User } from '../types'

const { Header, Sider, Content } = Layout

type DashboardPageProps = {
  user: User
  onLogout: () => void
}

const SECTION_META: Record<string, { title: string; subtitle: string }> = {
  overview: {
    title: '内容首页',
    subtitle: '从这里开始规划和管理你的内容工作流。',
  },
  library: {
    title: '内容库',
    subtitle: '集中管理文章、素材与草稿资产。',
  },
  calendar: {
    title: '内容日历',
    subtitle: '排期与追踪后续多渠道发布节奏。',
  },
  channels: {
    title: '渠道管理',
    subtitle: '管理各内容平台的账号授权与发布配置。',
  },
  settings: {
    title: '系统设置',
    subtitle: '查看平台运行信息与基础工作区配置。',
  },
}

export function DashboardPage({ user, onLogout }: DashboardPageProps) {
  const { message } = AntApp.useApp()
  const [collapsed, setCollapsed] = useState(false)
  const [activeKey, setActiveKey] = useState('overview')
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
  }, [message, onLogout])

  const menuItems = useMemo(
    () => [
      { key: 'overview', icon: <FolderOpenOutlined />, label: '内容首页' },
      { key: 'library', icon: <FileTextOutlined />, label: '内容库' },
      { key: 'calendar', icon: <CalendarOutlined />, label: '内容日历' },
      { key: 'channels', icon: <TeamOutlined />, label: '渠道管理' },
      { key: 'settings', icon: <SettingOutlined />, label: '系统设置' },
    ],
    [],
  )

  const currentSection = SECTION_META[activeKey] ?? SECTION_META.overview

  return (
    <Layout className="app-layout">
      <Sider collapsible collapsed={collapsed} trigger={null} className="app-sider">
        <div className="sider-brand">
          <div className="brand-mark small">新</div>
          {!collapsed && <span>新媒体自动化</span>}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[activeKey]}
          onClick={({ key }) => setActiveKey(key)}
          items={menuItems}
        />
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
            <Button type="text" icon={<LogoutOutlined />} onClick={onLogout}>
              退出
            </Button>
          </Space>
        </Header>
        <Content className="app-content">
          <div className="page-heading">
            <div>
              <Typography.Title level={2}>{currentSection.title}</Typography.Title>
              <Typography.Paragraph type="secondary">{currentSection.subtitle}</Typography.Paragraph>
            </div>
            <Tag color="cyan">基础版本</Tag>
          </div>

          {activeKey === 'overview' ? (
            <>
              <div className="stats-grid">
                <Card loading={loading}>
                  <Statistic title="内容总数" value={overview?.summary.total ?? 0} />
                </Card>
                <Card loading={loading}>
                  <Statistic title="草稿" value={overview?.summary.drafts ?? 0} />
                </Card>
                <Card loading={loading}>
                  <Statistic title="已发布" value={overview?.summary.published ?? 0} />
                </Card>
              </div>
              <Card className="workspace-card" title="内容工作区" variant="borderless">
                {contentItems.length === 0 ? (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="还没有内容，后续可从内容库开始创建"
                  />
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
                      <Button type="link" onClick={() => setActiveKey(module.key)}>
                        查看模块
                      </Button>
                    </Card.Grid>
                  ))}
                </div>
              </Card>
            </>
          ) : (
            <Card className="workspace-card" variant="borderless">
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={`${currentSection.title}模块已预留扩展位，即将开放`}
              >
                <Button onClick={() => setActiveKey('overview')}>返回内容首页</Button>
              </Empty>
            </Card>
          )}
        </Content>
      </Layout>
    </Layout>
  )
}
