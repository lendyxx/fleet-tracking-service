import { useEffect, useState } from 'react'
import MapView from './MapView'
import { currentEmail, exportCsv, isAuthenticated, login, logout, request } from './api'

type Row = Record<string, unknown>

type Section = {
  id: string
  label: string
  icon: string
  path: string
  hint: string
}

const SECTIONS: Section[] = [
  { id: 'dashboard', label: 'Обзор', icon: '◈', path: '/reports/summary', hint: 'Ключевые показатели автопарка за всё время' },
  { id: 'vehicles', label: 'Транспорт', icon: '▤', path: '/vehicles', hint: 'Справочник автомобилей' },
  { id: 'map', label: 'Карта', icon: '◎', path: '', hint: 'Позиции машин и геозоны на карте OSM' },
  { id: 'geozones', label: 'Геозоны', icon: '◇', path: '/geozones', hint: 'Круги и полигоны, лимиты скорости' },
  { id: 'points', label: 'GPS-история', icon: '⌁', path: '/gps/points', hint: 'Последние принятые координаты' },
  { id: 'trips', label: 'Поездки', icon: '⇄', path: '/reports/trips', hint: 'Начало, прибытие, завершение' },
  { id: 'violations', label: 'Нарушения', icon: '⚠', path: '/reports/speed-violations', hint: 'Превышения скорости по точкам' },
  { id: 'idle', label: 'Простои', icon: '⏸', path: '/reports/idle', hint: 'Остановки дольше настроенного порога' },
  { id: 'reports', label: 'Отчёты', icon: '▦', path: '', hint: 'Агрегаты и экспорт в CSV' },
  { id: 'simulator', label: 'Симулятор', icon: '⚙', path: '', hint: 'Генерация тестовых GPS-точек' },
]

const REPORTS = ['mileage', 'idle', 'speed-violations', 'geozone-events', 'trips', 'paid-waiting', 'summary']

const CARD_STYLE: Record<string, { icon: string; tone: string }> = {
  vehicles: { icon: '▤', tone: 'cyan' },
  gps_points: { icon: '⌁', tone: 'blue' },
  rejected_points: { icon: '⊘', tone: 'red' },
  trips: { icon: '⇄', tone: 'violet' },
  idle_events: { icon: '⏸', tone: 'amber' },
  speed_violations: { icon: '⚠', tone: 'red' },
  geozone_events: { icon: '◇', tone: 'cyan' },
  mileage_km: { icon: '↗', tone: 'green' },
}

function Status({ value }: { value: string }) {
  const tone = /active|finished|enter|ok|true|истина/i.test(value) ? 'good'
    : /rejected|violation|forbidden|false/i.test(value) ? 'bad' : 'neutral'
  return <span className={`pill ${tone}`}>{value}</span>
}

function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) {
    return <div className="empty-state"><span>∅</span><p>Нет данных</p></div>
  }
  const columns = Object.keys(rows[0])
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{columns.map((c) => <th key={c}>{c.replace(/_/g, ' ')}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((c) => {
                const value = row[c] == null || row[c] === '' ? '—' : String(row[c])
                return <td key={c}>{typeof row[c] === 'string' && /status|event|type/i.test(c)
                  ? <Status value={value} /> : value}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

type LoginProps = {
  email: string
  password: string
  error: string
  busy: boolean
  onEmail: (v: string) => void
  onPassword: (v: string) => void
  onSubmit: () => void
}

function LoginScreen({ email, password, error, busy, onEmail, onPassword, onSubmit }: LoginProps) {
  return (
    <div className="auth-page">
      <div className="auth-visual">
        <div className="auth-brand"><span className="brand-mark">◈</span> Fleet<span>Tracking</span></div>
        <h1>Контроль автопарка<br />в одном окне</h1>
        <p>Геозоны, скорость, пробег, простои и поездки — с проверкой данных и отчётами.</p>
        <ul>
          <li>◉ Живая карта транспорта</li>
          <li>◇ Вход и выход из геозон</li>
          <li>⚠ Фиксация нарушений скорости</li>
          <li>▦ Отчёты и экспорт CSV</li>
        </ul>
        <div className="auth-foot">МДК 02.02 · учебный проект</div>
      </div>
      <div className="auth-form-wrap">
        <form className="auth-form" onSubmit={(e) => { e.preventDefault(); onSubmit() }}>
          <div className="auth-kicker">Сервис мониторинга</div>
          <h2>Вход в систему</h2>
          <p className="muted">Используйте учётные данные администратора или оператора</p>
          <label>Email
            <input type="email" autoComplete="username" value={email}
                   onChange={(e) => onEmail(e.target.value)} placeholder="name@example.com" />
          </label>
          <label>Пароль
            <input type="password" autoComplete="current-password" value={password}
                   onChange={(e) => onPassword(e.target.value)} placeholder="••••••••" />
          </label>
          {error && <div className="error">{error}</div>}
          <button className="primary wide" type="submit" disabled={busy}>
            {busy ? 'Проверка…' : 'Войти'} <span>→</span>
          </button>
          <div className="auth-note">Доступ к разделам открывается после авторизации</div>
        </form>
      </div>
    </div>
  )
}

export default function App() {
  const [section, setSection] = useState('dashboard')
  const [authed, setAuthed] = useState(isAuthenticated())
  const [email, setEmail] = useState(currentEmail())
  const [loginEmail, setLoginEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [rows, setRows] = useState<Row[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [refresh, setRefresh] = useState(0)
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
  }, [section, authed, active.path, refresh])

  async function doLogin() {
    setBusy(true)
    setError('')
    try {
      setEmail(await login(loginEmail, password))
      setPassword('')
      setAuthed(true)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  function doLogout() {
    logout()
    setAuthed(false)
    setEmail('')
    setRows([])
    setSection('dashboard')
  }

  if (!authed) {
    return <LoginScreen email={loginEmail} password={password} error={error} busy={busy}
                        onEmail={setLoginEmail} onPassword={setPassword} onSubmit={doLogin} />
  }

  const initials = email.slice(0, 2).toUpperCase()

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">◈</span> Fleet<span>Tracking</span></div>
        <div className="nav-label">РАБОЧЕЕ ПРОСТРАНСТВО</div>
        <nav>
          {SECTIONS.map((s) => (
            <button key={s.id} className={s.id === section ? 'active' : ''}
                    onClick={() => setSection(s.id)}>
              <span className="nav-icon">{s.icon}</span>{s.label}
            </button>
          ))}
        </nav>
        <div className="side-footer">
          <span className="status-dot" /> Система активна
          <small>МДК 02.02 · учебный проект</small>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div>
            <div className="crumb">Автопарк / {active.label}</div>
            <h1>{active.label}</h1>
            <p className="subtitle">{active.hint}</p>
          </div>
          <div className="top-actions">
            <button className="ghost" onClick={() => setRefresh((n) => n + 1)} title="Обновить">↻</button>
            <div className="user-chip"><span className="avatar">{initials}</span>
              <span className="user-email">{email}</span></div>
            <button className="ghost" onClick={doLogout}>Выйти</button>
          </div>
        </header>

        {error && <div className="error">{error}</div>}
        {loading && <div className="loading"><span className="spinner" /> Загрузка данных…</div>}

        {section === 'dashboard' && (
          rows[0] ? (
            <div className="cards">
              {Object.entries(rows[0]).map(([key, value]) => {
                const meta = CARD_STYLE[key] || { icon: '•', tone: 'blue' }
                return (
                  <div className={`card tone-${meta.tone}`} key={key}>
                    <div className="card-top"><span className="card-icon">{meta.icon}</span>
                      <span className="card-label">{key.replace(/_/g, ' ')}</span></div>
                    <strong>{String(value)}</strong>
                    <div className="card-line" />
                  </div>
                )
              })}
            </div>
          ) : !loading && <div className="empty-state"><span>◈</span><p>Нет данных для отчёта</p></div>
        )}

        {section === 'map' && (
          <div className="panel map-panel">
            <div className="panel-head"><h3>Карта автопарка</h3><span className="badge">OpenStreetMap</span></div>
            <MapView />
          </div>
        )}

        {section === 'reports' && (
          <div className="panel">
            <div className="panel-head"><h3>Отчёты</h3><span className="badge">CSV · UTF-8</span></div>
            <div className="toolbar">
              <div className="segmented">
                {REPORTS.map((r) => (
                  <button key={r} className={r === report ? 'selected' : ''} onClick={() => setReport(r)}>{r}</button>
                ))}
              </div>
              <button className="primary" onClick={async () => {
                try { setReportRows(await request<Row[]>(`/reports/${report}`)); setError('') }
                catch (e) { setError((e as Error).message) }
              }}>Сформировать</button>
              <button className="ghost" onClick={() => exportCsv(report).catch((e) => setError(e.message))}>⇩ Скачать CSV</button>
            </div>
            <Table rows={reportRows} />
          </div>
        )}

        {section === 'simulator' && (
          <div className="panel">
            <div className="panel-head"><h3>GPS-симулятор</h3><span className="badge">demo</span></div>
            <p>Симулятор отправляет точки через тот же REST API и помечает их <code>source="simulator"</code>.</p>
            <pre>{'python -m app.simulator --api http://localhost:8000 --count 50 --seed 42'}</pre>
            <p className="muted">В наборе есть заведомо некорректные точки — API вернёт причину отказа и сохранит их отдельно.</p>
          </div>
        )}

        {!['dashboard', 'map', 'reports', 'simulator'].includes(section) && (
          <div className="panel"><Table rows={rows} /></div>
        )}
      </main>
    </div>
  )
}
