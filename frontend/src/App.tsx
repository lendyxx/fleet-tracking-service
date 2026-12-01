import { useEffect, useState } from 'react'
import MapView from './MapView'
import { currentEmail, exportCsv, isAuthenticated, login, logout, request } from './api'

type Row = Record<string, unknown>

const SECTIONS = [
  { id: 'dashboard', label: 'Дашборд', path: '/reports/summary' },
  { id: 'vehicles', label: 'Транспорт', path: '/vehicles' },
  { id: 'map', label: 'Карта автопарка', path: '' },
  { id: 'geozones', label: 'Геозоны', path: '/geozones' },
  { id: 'points', label: 'GPS-история', path: '/gps/points' },
  { id: 'trips', label: 'Поездки', path: '/reports/trips' },
  { id: 'violations', label: 'Нарушения скорости', path: '/reports/speed-violations' },
  { id: 'idle', label: 'Простои', path: '/reports/idle' },
  { id: 'reports', label: 'Отчёты', path: '' },
  { id: 'simulator', label: 'Симулятор', path: '' },
]

const REPORTS = ['mileage', 'idle', 'speed-violations', 'geozone-events', 'trips', 'paid-waiting', 'summary']

function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p className="empty">Нет данных</p>
  const columns = Object.keys(rows[0])
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{columns.map((c) => <td key={c}>{String(row[c] ?? '—')}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function App() {
  const [section, setSection] = useState('dashboard')
  const [authed, setAuthed] = useState(isAuthenticated())
  const [email, setEmail] = useState(currentEmail())
  const [loginEmail, setLoginEmail] = useState('')
  const [password, setPassword] = useState('')
  const [rows, setRows] = useState<Row[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [report, setReport] = useState('mileage')
  const [reportRows, setReportRows] = useState<Row[]>([])

  const active = SECTIONS.find((s) => s.id === section)!

  useEffect(() => {
    if (!authed || !active.path) return
    setLoading(true)
    setError('')
    request<Row[]>(active.path)
      .then((data) => setRows(Array.isArray(data) ? data : [data]))
      .catch((e: Error) => { setError(e.message); setRows([]) })
      .finally(() => setLoading(false))
  }, [section, authed, active.path])

  async function doLogin() {
    try {
      setEmail(await login(loginEmail, password))
      setPassword('')
      setAuthed(true)
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  function doLogout() {
    logout()
    setAuthed(false)
    setEmail('')
    setRows([])
  }

  async function loadReport() {
    try {
      setReportRows(await request<Row[]>(`/reports/${report}`))
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand"><span className="dot" /> Fleet<span>Tracking</span></div>
        <nav>
          {SECTIONS.map((s) => (
            <button key={s.id} className={s.id === section ? 'active' : ''}
                    onClick={() => setSection(s.id)}>{s.label}</button>
          ))}
        </nav>
        <div className="side-footer">МДК 02.02 · учебный проект</div>
      </aside>

      <main>
        <header>
          <h1>{active.label}</h1>
          <div className="role">
            <span>{email}</span>
            <button className="secondary" onClick={doLogout}>Выйти</button>
          </div>
        </header>

        {error && <div className="error">{error}</div>}
        {loading && <div className="loading">Загрузка…</div>}

        {!authed && (
          <div className="panel login">
            <h2>Вход в систему</h2>
            <input placeholder="Email" value={loginEmail}
                   onChange={(e) => setLoginEmail(e.target.value)} />
            <input type="password" placeholder="Пароль" value={password}
                   onChange={(e) => setPassword(e.target.value)} />
            <button onClick={doLogin}>Войти</button>
          </div>
        )}

        {section === 'dashboard' && rows[0] && (
          <div className="cards">
            {Object.entries(rows[0]).map(([key, value]) => (
              <div className="card" key={key}>
                <span>{key.replace(/_/g, ' ')}</span>
                <strong>{String(value)}</strong>
              </div>
            ))}
          </div>
        )}

        {section === 'map' && <MapView />}

        {section === 'reports' && (
          <div className="panel">
            <div className="toolbar">
              <select value={report} onChange={(e) => setReport(e.target.value)}>
                {REPORTS.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
              <button onClick={loadReport}>Загрузить</button>
              <button className="secondary" onClick={() => exportCsv(report).catch((e) => setError(e.message))}>
                Скачать CSV
              </button>
            </div>
            <Table rows={reportRows} />
          </div>
        )}

        {section === 'simulator' && (
          <div className="panel">
            <p>Симулятор отправляет точки через тот же REST API и помечает их <code>source="simulator"</code>.</p>
            <pre>{'python -m app.simulator --api http://localhost:8000 --count 50 --seed 42'}</pre>
            <p>В наборе есть заведомо некорректные точки — API вернёт причину отказа и сохранит их отдельно.</p>
          </div>
        )}

        {!['dashboard', 'map', 'reports', 'simulator'].includes(section) && (
          <div className="panel"><Table rows={rows} /></div>
        )}
      </main>
    </div>
  )
}
