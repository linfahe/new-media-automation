export type User = {
  id: number
  email: string
  display_name: string
}

export type ContentOverview = {
  summary: {
    total: number
    drafts: number
    published: number
  }
  modules: Array<{
    key: string
    label: string
    description: string
  }>
}


export type ContentItem = {
  id: number
  title: string
  status: string
  created_at: string
}

export type ContentList = {
  items: ContentItem[]
  total: number
}
