import { useState } from 'react'
import { App as AntApp, Button, Card, Form, Input, Typography } from 'antd'
import { api } from '../api/client'
import type { User } from '../types'

type LoginPageProps = {
  onLoggedIn: (user: User) => void
}

export function LoginPage({ onLoggedIn }: LoginPageProps) {
  const { message } = AntApp.useApp()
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
      <Card className="login-card" variant="borderless">
        <Typography.Title level={2}>欢迎回来</Typography.Title>
        <Typography.Paragraph type="secondary">登录内容管理平台</Typography.Paragraph>
        <Form form={form} layout="vertical" onFinish={submit} requiredMark={false}>
          <Form.Item
            label="邮箱"
            name="email"
            rules={[{ required: true, type: 'email', message: '请输入有效邮箱' }]}
          >
            <Input size="large" placeholder="admin@example.com" autoComplete="email" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[{ required: true, message: '请输入密码' }]}
          >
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
