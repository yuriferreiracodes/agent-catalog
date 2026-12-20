// Unit tests for the pure logic of the frontend, with Node's own test runner (no extra dependency):
// `npm test`. Node strips the types (the project uses erasable syntax only).
import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { ApiError, allActions, allPages, api, errorText } from '../src/api.ts'
import { duration, inlineMarkdown, routeLabel, splitUrls } from '../src/format.ts'

const realFetch = globalThis.fetch
afterEach(() => {
  globalThis.fetch = realFetch
})

function serve(answer: (url: string, init?: RequestInit) => Response) {
  const calls: { url: string; init?: RequestInit }[] = []
  globalThis.fetch = (async (input: string | URL | Request, init?: RequestInit) => {
    calls.push({ url: String(input), init })
    return answer(String(input), init)
  }) as typeof fetch
  return calls
}

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })

test('api returns the JSON body and sends JSON by default', async () => {
  const calls = serve(() => json({ ok: true }))
  assert.deepEqual(await api('/api/health'), { ok: true })
  assert.equal(new Headers(calls[0].init?.headers).get('content-type'), 'application/json')
})

test('a caller can send another content type (a HAR file is a file, not JSON)', async () => {
  const calls = serve(() => json({}))
  await api('/upload', { method: 'POST', body: 'x', headers: { 'content-type': 'application/octet-stream' } })
  assert.equal(new Headers(calls[0].init?.headers).get('content-type'), 'application/octet-stream')
})

test('an error shows the server detail, or the status when there is none', async () => {
  serve(() => json({ detail: 'no catalog for acme' }, 404))
  await assert.rejects(api('/x'), (e: unknown) => e instanceof ApiError && e.message === 'no catalog for acme')
  serve(() => new Response('oops', { status: 502 }))
  await assert.rejects(api('/x'), { message: 'request failed (502)' })
  assert.equal(errorText(new Error('boom')), 'boom')
  assert.equal(errorText('plain'), 'plain')
})

test('204 has no body', async () => {
  serve(() => new Response(null, { status: 204 }))
  assert.equal(await api('/x'), undefined)
})

test('allActions reads page after page until a page is short (no 500 cap)', async () => {
  const total = 1203
  const calls = serve((url) => {
    const query = new URL(url, 'http://app').searchParams
    const offset = Number(query.get('offset'))
    const limit = Number(query.get('limit'))
    const size = Math.max(0, Math.min(limit, total - offset))
    return json(Array.from({ length: size }, (_, i) => ({ id: `a${offset + i}` })))
  })
  const found = await allActions<{ id: string }>('acme')
  assert.equal(found.length, total)
  assert.equal(new Set(found.map((a) => a.id)).size, total)
  assert.deepEqual(
    calls.map((c) => c.url),
    [0, 500, 1000].map((o) => `/api/catalogs/acme/actions?limit=500&offset=${o}`),
  )
})

test('allActions stops after one extra call when the total is a full page', async () => {
  const calls = serve((url) => json(url.includes('offset=0') ? Array.from({ length: 2 }, (_, i) => ({ id: i })) : []))
  assert.equal((await allActions('acme', 2)).length, 2)
  assert.equal(calls.length, 2)
})

test('spec URLs: one per line, or with spaces or commas', () => {
  assert.deepEqual(splitUrls(' https://a/1.json\nhttps://b/2.yml , https://c/3.json \n'), ['https://a/1.json', 'https://b/2.yml', 'https://c/3.json'])
  assert.deepEqual(splitUrls('   '), [])
})

test('formatting helpers', () => {
  assert.equal(duration(65_000), '1m 05s')
  assert.equal(duration(-5), '0s')
  assert.equal(routeLabel('private'), 'web app session')
  assert.equal(routeLabel('public'), 'public API')
})

test('allPages keeps the query of the path', async () => {
  const calls = serve(() => json([]))
  await allPages('/api/replays/acme?action_id=x', 200)
  assert.equal(calls[0].url, '/api/replays/acme?action_id=x&limit=200&offset=0')
})

test('inlineMarkdown shows bold and code, not the marks', () => {
  assert.deepEqual(inlineMarkdown('I checked **ID 999999** with `contacts_get_contact`.'), [
    { text: 'I checked ' },
    { text: 'ID 999999', bold: true },
    { text: ' with ' },
    { text: 'contacts_get_contact', code: true },
    { text: '.' },
  ])
  assert.deepEqual(inlineMarkdown('**Get `x`** done'), [
    { text: 'Get ', bold: true },
    { text: 'x', code: true, bold: true },
    { text: ' done' },
  ])
})

test('inlineMarkdown keeps text it does not read as typed', () => {
  assert.deepEqual(inlineMarkdown('plain text'), [{ text: 'plain text' }])
  assert.deepEqual(inlineMarkdown('2 ** 3 and a ` tick'), [{ text: '2 ** 3 and a ` tick' }])
  // a mark is closed on the same line only; line breaks stay (the bubble keeps them)
  assert.deepEqual(inlineMarkdown('**not\nbold**'), [{ text: '**not\nbold**' }])
  // never markup: React gets plain strings
  assert.deepEqual(inlineMarkdown('**<img src=x>**'), [{ text: '<img src=x>', bold: true }])
})
