import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Boxes, Library, LayoutDashboard, MessageSquare, PanelLeftClose, PanelLeftOpen, Plug, ScanSearch, ShieldCheck } from 'lucide-react'
import { api } from './api'
import Catalog from './Catalog'
import Chat from './Chat'
import Connections from './Connect'
import Dashboard from './Dashboard'
import Discovery from './Discovery'
import type { CatalogVersion, ConnectionStatus } from './types'
import { Badge } from './ui'
import VerificationPage from './Verification'

export type Page = 'overview' | 'connections' | 'discovery' | 'catalog' | 'chat' | 'verification'
const PAGES: { id: Page; label: string; icon: ReactNode }[] = [
  { id: 'overview', label: 'Overview', icon: <LayoutDashboard size={18} /> },
  { id: 'connections', label: 'Connections', icon: <Plug size={18} /> },
  { id: 'discovery', label: 'Discovery', icon: <ScanSearch size={18} /> },
  { id: 'catalog', label: 'Action Catalog', icon: <Library size={18} /> },
  { id: 'chat', label: 'Agent Chat', icon: <MessageSquare size={18} /> },
  { id: 'verification', label: 'Verification', icon: <ShieldCheck size={18} /> },
]
const OLD: Record<string, Page> = { connect: 'connections' } // links from before the redesign

// What every page needs: the product of the latest catalog and its connection status.
export type Workspace = {
  version: CatalogVersion | null
  connection: ConnectionStatus | null
  loaded: boolean
  refresh: () => void
  go: (page: Page) => void
}

// The page lives in the URL hash (#/catalog), so reload and back/forward work without a router.
function pageFromHash(): Page {
  const id = window.location.hash.replace(/^#\/?/, '')
  if (OLD[id]) return OLD[id]
  return PAGES.some((p) => p.id === id) ? (id as Page) : 'overview'
}

function ConnectionBadge({ connection }: { connection: ConnectionStatus | null }) {
  if (!connection) return null
  const key = connection.api_key?.test.ok ?? false
  const session = !!connection.session && !connection.session.expired && connection.session.test.ok
  if (key && session) return <Badge tone="success">Connected</Badge>
  if (key || session)
    return (
      <Badge tone="warning" title={key ? 'API key connected, no browser session' : 'Browser session connected, no API key'}>
        {key ? 'API key only' : 'Session only'}
      </Badge>
    )
  return <Badge>Not connected</Badge>
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash)
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebar') === 'collapsed')
  const [version, setVersion] = useState<CatalogVersion | null>(null)
  const [connection, setConnection] = useState<ConnectionStatus | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const onHash = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    let stop = false
    async function load() {
      try {
        const found = (await api<CatalogVersion[]>('/api/catalogs'))[0] ?? null
        const status = found ? await api<ConnectionStatus>(`/api/connections/${found.product}`).catch(() => null) : null
        if (stop) return
        setVersion(found)
        setConnection(status)
      } catch {
        if (!stop) setVersion(null)
      } finally {
        if (!stop) setLoaded(true)
      }
    }
    void load()
    return () => {
      stop = true
    }
  }, [page, tick]) // a discovery may make the first catalog, a connection may change

  const refresh = useCallback(() => setTick((t) => t + 1), [])
  const go = useCallback((next: Page) => {
    window.location.hash = `/${next}`
  }, [])
  const toggle = () => {
    localStorage.setItem('sidebar', collapsed ? 'open' : 'collapsed')
    setCollapsed(!collapsed)
  }

  const ws: Workspace = { version, connection, loaded, refresh, go }
  const current = PAGES.find((p) => p.id === page)

  return (
    <div className="app">
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
        <div className="brand">
          <Boxes size={20} />
          <span className="brand-name">Agent Catalog</span>
        </div>
        <nav className="nav" aria-label="Pages">
          {PAGES.map((p) => (
            <a key={p.id} href={`#/${p.id}`} className={page === p.id ? 'active' : ''} aria-current={page === p.id ? 'page' : undefined} title={collapsed ? p.label : undefined}>
              {p.icon}
              <span className="nav-label">{p.label}</span>
            </a>
          ))}
        </nav>
        <button type="button" className="btn ghost collapse" onClick={toggle} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-expanded={!collapsed}>
          {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          <span className="nav-label">Collapse</span>
        </button>
      </aside>
      <div className="main">
        <header className="topbar">
          <span className="title">{current?.label}</span>
          <div className="right">
            {version ? (
              <>
                <span className="muted">Product</span>
                <strong>{version.product}</strong>
                <span className="muted small">v{version.version}</span>
                <ConnectionBadge connection={connection} />
              </>
            ) : (
              loaded && <span className="muted">No product yet</span>
            )}
          </div>
        </header>
        <main className="content">
          {page === 'overview' && <Dashboard ws={ws} />}
          {page === 'connections' && <Connections ws={ws} />}
          {page === 'discovery' && <Discovery ws={ws} />}
          {page === 'catalog' && <Catalog ws={ws} />}
          {page === 'chat' && <Chat ws={ws} />}
          {page === 'verification' && <VerificationPage ws={ws} />}
        </main>
      </div>
    </div>
  )
}
