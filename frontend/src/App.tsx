import { useEffect, useState } from 'react'
import { api } from './api'
import Catalog from './Catalog'
import Chat from './Chat'
import Connect from './Connect'
import Dashboard from './Dashboard'
import Discovery from './Discovery'
import type { CatalogVersion } from './types'

type Page = 'overview' | 'connect' | 'discovery' | 'catalog' | 'chat'
const PAGES: { id: Page; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'connect', label: 'Connect' },
  { id: 'discovery', label: 'Discovery' },
  { id: 'catalog', label: 'Catalog' },
  { id: 'chat', label: 'Chat agent' },
]

// The page lives in the URL hash (#/catalog), so reload and back/forward work without a router.
function pageFromHash(): Page {
  const id = window.location.hash.replace(/^#\/?/, '')
  return PAGES.some((p) => p.id === id) ? (id as Page) : 'overview'
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash)
  const [product, setProduct] = useState<string | null>(null)

  useEffect(() => {
    const onHash = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    api<CatalogVersion[]>('/api/catalogs')
      .then((found) => setProduct(found[0]?.product ?? null))
      .catch(() => setProduct(null))
  }, [page]) // a discovery may have made the first catalog

  const go = (next: Page) => {
    window.location.hash = `/${next}`
  }

  return (
    <>
      <header className="top">
        <strong>Agent Catalog</strong>
        <nav>
          {PAGES.map((p) => (
            <a key={p.id} href={`#/${p.id}`} className={page === p.id ? 'active' : ''} aria-current={page === p.id ? 'page' : undefined}>
              {p.label}
            </a>
          ))}
        </nav>
        {product && <span className="muted">product: {product}</span>}
      </header>
      <main className="page">
        {page === 'overview' && <Dashboard go={go} />}
        {page === 'connect' && <Connect />}
        {page === 'discovery' && <Discovery onOpenCatalog={() => go('catalog')} />}
        {page === 'catalog' && <Catalog product={product} />}
        {page === 'chat' && <Chat product={product} />}
      </main>
    </>
  )
}
