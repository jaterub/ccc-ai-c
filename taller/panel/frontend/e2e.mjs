// Optional check of the built app in a real browser: PANEL_PLAYWRIGHT=<folder of the playwright module> node e2e.mjs
// PANEL_NAVEGADOR=chrome uses the installed Chrome. PANEL_ESTADO keeps your real runs and orders out of it.
// panel.py serves the page; every /api route is simulated, so no GitHub request or agent runs.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdtempSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const { chromium } = createRequire(import.meta.url)(process.env.PANEL_PLAYWRIGHT)
const shots = process.env.PANEL_CAPTURAS
const PORT = '8799'
const folder = mkdtempSync(join(tmpdir(), 'panel-e2e-'))
const server = spawn(process.platform === 'win32' ? 'python' : 'python3', [join(import.meta.dirname, '../panel.py')],
  { env: { ...process.env, GITHUB_TOKEN: 'fake', PANEL_PUERTO: PORT, CCC_PROYECTOS: folder, PANEL_ESTADO: folder }, stdio: 'ignore' })
const base = `http://127.0.0.1:${PORT}/`

const ago = (minutes) => new Date(Date.now() - minutes * 60000).toISOString()
const project = (id, nombre, hechas, total, prs, sigue) => ({ id, nombre, carpeta: id, repo: `demo/${id}`, cupula: id === 'ccc', kanban: true, piezas: [], hechas, total, prs, sigue, aviso: null, tocado: ago(90) })
const order = (id, que, para = 'codex') => ({ id, que, de: 'coordinador', para, puede_tocar: ['src/list.py'], leer: ['README.md'], comprobacion: 'python -m unittest', presupuesto_tokens: 60000, entrega: 'Cambio con su prueba' })
const run = (id, agente, estado, titulo, extra = {}) => ({ id, proyecto: 'Meteo', proyecto_id: 'meteo', agente, estado, inicio: ago(6), fin: null, tokens: 1200, tokens_cache: null, coste_usd: null, mision: id, modelo: 'demo',
  total_mision: { titulo, intentos: 1, reintentos: 0, agentes: 1, tokens: 1200, sin_dato: 0, coste_usd: null, segundos: 60, segundos_agente: 60, aprobaciones: 0, denegaciones: 0, correctivas: 0, presupuesto: null, evaluacion: null },
  prompt: 'Pedido', salida: JSON.stringify({ result: 'Pedido preparado.' }), salida_recortada: false, sesion: null, pedido: null, pedido_error: null, pedido_rechazado: null, presupuesto_tokens: null, workspace: null, descartada: null, timbre: null, sala: null, pr_url: null, abrir: null, ...extra })
const room = (id, que, estado, extra = {}) => ({ id, estado, proyecto: { nombre: 'Meteo' }, pedido: order(id, que), vueltas: 0, gasto: { tokens: 1200 }, ejecuciones: { A: ['done'], B: [] }, mensajes: [], pendiente: null, parado: false, error: null, ...extra })
const permission = (id, command) => ({ id, proyecto: 'Biblioteca', agente: 'claude', herramienta: 'Bash', detalle: [{ campo: 'command', texto: command, lineas: 1, caracteres: command.length, raro: false }] })
const pr = (numero, titulo, checks, borrador = false) => ({ numero, titulo, url: 'https://example.test/pr', borrador, checks })

function world() {
  const runs = [run('prepared', 'coordinador', 'terminado', 'Filtro', { pedido: order('S9', 'Añadir el filtro'), pedido_por_decidir: true }), run('solo', 'claude', 'en curso', 'Resumir indicadores'), run('worker', 'codex', 'en curso', 'Arreglar el inicio de sesión'), run('done', 'coordinador', 'terminado', 'Preparación')]
  return {
    calls: [], prs: [pr(1, 'Panel de una pieza', '✅'), pr(2, 'A medias', '❌')], failing: new Set(['p/reservas/prs']), runs, permissions: [permission('p1', 'npm install demo')],
    rooms: [room('S1', 'Arreglar el inicio de sesión', 'en_ejecucion', { pendiente: 'B', ejecuciones: { A: ['done'], B: ['worker'] } }), room('S2', 'Mejorar el listado', 'preparado')],
    projects: [project('ccc', 'CCC-AI', 4, 30, 2, 'Piloto de `Producto`'), project('meteo', 'Previsión meteorológica por estaciones', 9, 22, 0, 'Filtro'), project('reservas', 'Reservas', 6, 18, 1, 'Listado'), project('agentes', 'Agentes RAG', 1, 2, 0, 'Inicio')],
  }
}
function answer(w, method, path) {
  w.calls.push(`${method} ${path}`)
  if (w.failing.has(path)) return { status: 500, json: { error: 'GitHub 403' } }
  const [a, b, c] = path.split('/')
  const lists = { proyectos: w.projects, ejecuciones: w.runs, pedidos: w.rooms, permisos: w.permissions, ocultos: [], piezas: [{ id: 'agentes/demo', dueno: '04', usada_por: [] }], departamentos: [{ id: '01', nombre: 'Producto', estado: 'apagado' }], agentes: { coordinador: true, claude: true, codex: false } }
  if (method === 'POST') {
    if (a === 'permisos') { w.permissions = w.permissions.filter((p) => p.id !== b); return { json: { estado: c === 'permitir' ? 'permitido' : 'denegado' } } }
    if (c === 'rechazar') Object.assign(w.runs.find((r) => r.id === b), { pedido_rechazado: true, pedido_por_decidir: false })
    return { json: { id: 'solo' } }
  }
  if (!b) return { json: lists[a] }
  if (a === 'ejecuciones') return { json: w.runs.find((r) => r.id === b) }
  if (a === 'pedidos') return { json: w.rooms.find((r) => r.id === b) }
  return { json: { check: { padres: [{ id: 'P0', title: 'Inicio', status: '☐', groups: [], children: [{ id: 'P0.1', title: 'Tarea', status: '☐' }] }] }, prs: b === 'ccc' ? w.prs : [], tablero: { repo: 'demo/ccc', titulo: 'Tablero', columnas: ['Todo'], tarjetas: [] }, actions: [] }[c] }
}

async function open(browser, width, colorScheme = 'light') {
  const page = await (await browser.newContext({ viewport: { width, height: 800 }, colorScheme })).newPage()
  const w = world()
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  let accept = false
  const questions = []
  page.on('dialog', (d) => { questions.push(d.message()); return accept ? d.accept() : d.dismiss() })
  await page.route('**/api/**', (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname.slice(5))
    const { status = 200, json } = answer(w, route.request().method(), path)
    return route.fulfill({ status, json })
  })
  const go = async (hash) => { await page.goto(`${base}#${hash}`); await page.waitForTimeout(250) }
  return { page, w, errors, questions, go, accept: (x) => { accept = x }, posts: () => w.calls.filter((c) => c.startsWith('POST')) }
}

async function journey(browser, width) {
  const { page, w, errors, questions, go, accept, posts } = await open(browser, width)
  await go('')
  // Order prepared, room to approve and one PR ready, plus one permission. A failing project does not hide the rest.
  await page.getByRole('heading', { name: '4 cosas esperan tu decisión' }).waitFor()
  await page.getByText('PR de Reservas: GitHub 403').waitFor()
  await page.getByText('Codex ejecuta y el coordinador revisa').waitFor()
  await page.getByText('Claude Code trabaja solo, sin loop').waitFor()
  assert.equal(await page.locator('.steps li[aria-current]').innerText(), 'Ejecuta\nCodex')
  if (shots) await page.screenshot({ path: join(shots, `hoy-${width}.png`), fullPage: true })

  // Fusionar asks first.
  await page.getByRole('button', { name: 'Fusionar' }).click()
  assert.deepEqual(posts(), [])
  assert.equal(questions.at(-1), '¿Fusionar en main de CCC-AI el PR #1, «Panel de una pieza»?')

  // Parar names the task and does nothing until you accept.
  for (const [i, title] of ['Arreglar el inicio de sesión', 'Resumir indicadores'].entries()) {
    await page.getByRole('button', { name: 'Parar' }).nth(i).click()
    assert.equal(questions.at(-1), `¿Parar «${title}» en Meteo?`)
  }
  assert.deepEqual(posts(), [])
  accept(true)
  await page.getByRole('button', { name: 'Fusionar' }).click()
  await page.waitForTimeout(150)
  assert.deepEqual(posts(), ['POST p/ccc/fusionar/1'])

  // A refused action is visible wherever you are on the page.
  w.failing.add('pedidos/S1/parar')
  await page.getByRole('button', { name: 'Parar' }).first().click()
  const toast = await page.locator('.toast').boundingBox()
  assert.ok(toast.y >= 0 && toast.y + toast.height <= 800)
  await page.getByRole('button', { name: 'Cerrar' }).click()

  w.failing.clear()
  // Every view opens, old links included, and nothing overflows sideways.
  for (const view of ['proyectos', 'agentes', 'empresa', 'ajustes', 'encargar', 'mapa', 'salas', 'prs', 'piezas', 'ocultos', 'ccc', 'p:ccc/tablero', 'ccc/prs', 'ccc/actions', 'ccc/encargar', 'ej:prepared', 'ej:solo', 'sala:S1', 'sala:S2']) {
    await go(view)
    assert.equal(await page.locator('main .error').count(), 0, view)
    assert.ok(await page.locator('main h1').count(), view)
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${view}: overflow`)
    if (shots) await page.screenshot({ path: join(shots, `${view.replace(/[:/]/g, '-')}-${width}.png`), fullPage: true })
  }

  // A project named like a menu entry opens too.
  await go('p:agentes')
  await page.getByRole('heading', { name: 'Agentes RAG' }).waitFor()

  // Actualizar reloads what is on screen, not only the project list.
  await go('ccc/actions')
  w.calls.length = 0
  await page.getByRole('button', { name: 'Actualizar' }).click()
  await page.waitForTimeout(250)
  assert.ok(w.calls.includes('GET p/ccc/actions') && w.calls.includes('GET proyectos'))

  // Rejecting an order shows it at once.
  await go('ej:prepared')
  await page.getByRole('button', { name: 'Rechazar' }).click()
  await page.getByText('Pedido rechazado').waitFor()
  assert.deepEqual(errors, [])
}

// A double tap approves only the request that was read, even when the next one is already waiting.
async function doubleTap(browser, delay) {
  const { page, w, go, posts } = await open(browser, 390)
  w.permissions = [permission('p1', 'first'), permission('p2', 'second')]
  await go('')
  // The buttons unlock after a pause; on a slow machine it can end later than a fixed wait.
  const allow = page.getByRole('button', { name: 'Permitir' }).first()
  await page.waitForFunction((b) => !b.disabled, await allow.elementHandle())
  const box = await allow.boundingBox()
  const at = [box.x + box.width / 2, box.y + box.height / 2]
  await page.mouse.click(...at)
  await page.waitForTimeout(delay)
  await page.mouse.click(...at)
  await page.waitForTimeout(300)
  assert.deepEqual(posts(), ['POST permisos/p1/permitir'], `double tap at ${delay} ms`)
  assert.equal(await page.getByText('Permitida').count(), 1, 'the pause also protects Cerrar')
}

// Slow projects must not move the permission buttons under the finger.
async function steady(browser) {
  const { page, w, go } = await open(browser, 390)
  await page.route('**/api/proyectos', async (route) => { await new Promise((r) => setTimeout(r, 900)); await route.fulfill({ json: w.projects }) })
  await go('')
  const button = page.getByRole('button', { name: 'Permitir' })
  const before = await button.boundingBox()
  await page.getByText('Tus proyectos').waitFor()
  assert.deepEqual(await button.boundingBox(), before)
}

const browser = await chromium.launch({ channel: process.env.PANEL_NAVEGADOR })
try {
  for (let i = 0; i < 50; i++) { try { await fetch(base); break } catch { await new Promise((r) => setTimeout(r, 100)) } }
  await Promise.all([journey(browser, 1280), journey(browser, 390), steady(browser), ...[0, 150, 300, 1000].map((d) => doubleTap(browser, d))])
  if (shots) { const { page, go } = await open(browser, 1280, 'dark'); await go(''); await page.screenshot({ path: join(shots, 'oscuro.png'), fullPage: true }) }
  console.log('[OK] recorridos en escritorio y móvil')
} finally {
  await browser.close()
  server.kill()
}
