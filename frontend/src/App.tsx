import { useEffect, useState } from 'react'
import MapView from './MapView'
import { currentEmail, currentRole, demoLogin, exportCsv, isAuthenticated, login, logout, request } from './api'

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
  { id: 'forbidden', label: 'Запрещённые зоны', icon: '⛔', path: '/reports/forbidden-visits', hint: 'Фиксация въезда на запрещённую территорию' },
  { id: 'idle', label: 'Простои', icon: '⏸', path: '/reports/idle', hint: 'Остановки дольше настроенного порога' },
  { id: 'reports', label: 'Отчёты', icon: '▦', path: '', hint: 'Агрегаты и экспорт в CSV' },
  { id: 'simulator', label: 'Симулятор', icon: '⚙', path: '', hint: 'Генерация тестовых GPS-точек' },
  { id: 'users', label: 'Пользователи', icon: '☻', path: '', hint: 'Учётные записи и роли' },
  { id: 'settings', label: 'Настройки', icon: '⌘', path: '', hint: 'Лимиты, пороги и тарифы системы' },
]

const REPORTS = ['mileage', 'idle', 'speed-violations', 'geozone-events', 'forbidden-visits', 'trips', 'paid-waiting', 'summary']

const REPORT_LABELS: Record<string, string> = {
  mileage: 'Пробег', idle: 'Простои', 'speed-violations': 'Нарушения скорости',
  'geozone-events': 'События геозон', 'forbidden-visits': 'Запрещённые зоны', trips: 'Поездки',
  'paid-waiting': 'Платное ожидание', summary: 'Сводка',
}

const LABELS: Record<string, string> = {
  vehicle_id: 'ID автомобиля', code: 'Код 1С', name: 'Наименование',
  plate: 'Госномер', ГосНомер: 'Госномер', VIN: 'VIN', Марка: 'Марка',
  Модель: 'Модель', model: 'Модель', ГодВыпуска: 'Год выпуска',
  ТипТС: 'Тип ТС', ТипТоплива: 'Тип топлива',
  ОбъемДвигателя: 'Объём двигателя, л', Статус: 'Статус',
  Водитель: 'Водитель', Пробег: 'Пробег, км', mileage_km: 'Пробег, км',
  speed_kmh: 'Скорость, км/ч', actual_kmh: 'Фактическая скорость',
  allowed_kmh: 'Разрешённая скорость', latitude: 'Широта', longitude: 'Долгота',
  timestamp: 'Время', source: 'Источник', geozone_id: 'Геозона',
  event: 'Событие', duration_minutes: 'Длительность, мин',
  start_time: 'Начало', end_time: 'Конец', arrival_time: 'Прибытие',
  paid_waiting_minutes: 'Ожидание, мин', paid_waiting_cost_rub: 'Стоимость, ₽',
  vehicles: 'Автомобилей', gps_points: 'GPS-точек',
  rejected_points: 'Отклонено точек', trips: 'Поездок',
  idle_events: 'Простоев', speed_violations: 'Нарушений скорости',
  geozone_events: 'Событий геозон', email: 'Email', role: 'Роль', uid: 'UID',
  reason: 'Причина', received_at: 'Получено',
  speed_limit_kmh: 'Лимит скорости, км/ч',
  max_plausible_speed_kmh: 'Макс. достоверная скорость, км/ч',
  max_future_timestamp_minutes: 'Допуск будущего времени, мин',
  idle_threshold_minutes: 'Порог простоя, мин',
  idle_speed_kmh: 'Скорость простоя, км/ч',
  idle_radius_meters: 'Радиус простоя, м',
  paid_waiting_tariff_rub_per_minute: 'Тариф ожидания, ₽/мин',
  paid_waiting_rounding: 'Округление ожидания',
  simulator_interval_seconds: 'Интервал симулятора, с',
  forbidden: 'Запрещённая', forbidden_visit: 'Запрещённая зона',
}

function label(key: string): string {
  if (LABELS[key]) return LABELS[key]
  return key.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())
}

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
        <thead><tr>{columns.map((c) => <th key={c}>{label(c)}</th>)}</tr></thead>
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

function VehicleGrid({ rows }: { rows: Row[] }) {
  return (
    <div className="vehicle-grid">
      {rows.map((v, i) => {
        const status = String(v['Статус'] || '—')
        return (
          <article className="vehicle-card" key={i}>
            <div className="vc-head">
              <span className="vc-icon">▤</span>
              <div><h4>{String(v['Наименование'] || v.name || v.code || 'Автомобиль')}</h4>
                <small>{String(v.code || v.vehicle_id || '')}</small></div>
              <span className={`pill ${/эксплуат|active/i.test(status) ? 'good' : 'neutral'}`}>{status}</span>
            </div>
            <div className="vc-plate">{String(v.plate || v.ГосНомер || '—')}</div>
            <dl>
              <div><dt>Марка / модель</dt><dd>{[v['Марка'], v['Модель'] || v.model].filter(Boolean).join(' ')}</dd></div>
              <div><dt>Год выпуска</dt><dd>{String(v['ГодВыпуска'] || '—')}</dd></div>
              <div><dt>VIN</dt><dd>{String(v.VIN || '—')}</dd></div>
              <div><dt>Водитель</dt><dd>{String(v['Водитель'] || '—')}</dd></div>
            </dl>
            <div className="vc-foot"><span>Пробег</span>
              <strong>{String(v['Пробег'] || v.mileage_km || '—')} км</strong></div>
          </article>
        )
      })}
    </div>
  )
}

function UsersPanel({ canEdit, onError }: { canEdit: boolean; onError: (m: string) => void }) {
  const [rows, setRows] = useState<Row[]>([])
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('operator')
  const [msg, setMsg] = useState('')

  function load() {
    request<Row[]>('/users').then(setRows).catch((e: Error) => onError(e.message))
  }
  useEffect(load, [])

  async function create() {
    try {
      await request('/users', { method: 'POST', body: JSON.stringify({ email, password, role }) })
      setEmail(''); setPassword(''); setMsg('Пользователь создан'); load()
    } catch (e) { onError((e as Error).message) }
  }
  async function change(row: Row, next: string) {
    try {
      await request(`/users/${row.uid}`, { method: 'PUT', body: JSON.stringify({ role: next }) })
      load()
    } catch (e) { onError((e as Error).message) }
  }
  async function remove(row: Row) {
    try {
      await request(`/users/${row.uid}`, { method: 'DELETE' })
      load()
    } catch (e) { onError((e as Error).message) }
  }

  return (
    <div className="panel">
      <div className="panel-head"><h3>Пользователи</h3><span className="badge">Firebase Auth</span></div>
      {canEdit && (
        <div className="toolbar">
          <input placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} />
          <input type="password" placeholder="Пароль" value={password} onChange={(e) => setPassword(e.target.value)} />
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="operator">Оператор</option><option value="admin">Администратор</option>
          </select>
          <button className="primary" onClick={create}>Добавить</button>
        </div>
      )}
      {msg && <div className="notice">{msg}</div>}
      <Table rows={rows.map((u) => ({
        ...u,
        role: canEdit ? String(u.role) : String(u.role),
      }))} />
      {canEdit && rows.length > 0 && (
        <div className="user-actions">
          {rows.map((u) => (
            <div key={String(u.uid)}>
              <span>{String(u.email)}</span>
              <select value={String(u.role)} onChange={(e) => change(u, e.target.value)}>
                <option value="operator">Оператор</option><option value="admin">Администратор</option>
              </select>
              <button className="ghost" onClick={() => remove(u)}>Удалить</button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function SettingsPanel({ canEdit, onError }: { canEdit: boolean; onError: (m: string) => void }) {
  const [values, setValues] = useState<Row>({})
  const [msg, setMsg] = useState('')

  useEffect(() => {
    request<Row>('/settings').then(setValues).catch((e: Error) => onError(e.message))
  }, [])

  async function save() {
    try {
      const payload: Row = {}
      Object.keys(values).forEach((k) => {
        const v = values[k]
        payload[k] = typeof v === 'number' ? v : Number(v)
      })
      const result = await request<Row>('/settings', { method: 'PUT', body: JSON.stringify(payload) })
      setValues(result)
      setMsg('Настройки сохранены')
    } catch (e) { onError((e as Error).message) }
  }

  return (
    <div className="panel">
      <div className="panel-head"><h3>Настройки системы</h3><span className="badge">settings/runtime</span></div>
      <div className="settings-grid">
        {Object.entries(values).map(([key, value]) => (
          <label key={key}>{label(key)}
            <input value={String(value)} disabled={!canEdit}
                   onChange={(e) => setValues({ ...values, [key]: e.target.value })} />
          </label>
        ))}
      </div>
      {msg && <div className="notice">{msg}</div>}
      {canEdit && <div className="toolbar"><button className="primary" onClick={save}>Сохранить</button></div>}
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
  onDemo: (role: 'admin' | 'operator') => void
}

function LoginScreen({ email, password, error, busy, onEmail, onPassword, onSubmit, onDemo }: LoginProps) {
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
          <div className="demo-login">
            <span>Нет Firebase? Демо-режим:</span>
            <button type="button" className="ghost" onClick={() => onDemo('admin')}>Администратор</button>
            <button type="button" className="ghost" onClick={() => onDemo('operator')}>Оператор</button>
          </div>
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
  const [notice, setNotice] = useState('')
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

  useEffect(() => {
    const onLogout = () => { setAuthed(false); setRows([]); setEmail('') }
    window.addEventListener('fleet-logout', onLogout)
    return () => window.removeEventListener('fleet-logout', onLogout)
  }, [])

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

  async function importFrom1c() {
    try {
      const result = await request<{ created: number; updated: number }>('/integration/import1c', {
        method: 'POST', body: JSON.stringify({}),
      })
      setNotice(`Импорт из 1С: добавлено ${result.created}, обновлено ${result.updated}`)
      setError('')
      setRefresh((n) => n + 1)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  if (!authed) {
    return <LoginScreen email={loginEmail} password={password} error={error} busy={busy}
                        onEmail={setLoginEmail} onPassword={setPassword} onSubmit={doLogin}
                        onDemo={(r) => { demoLogin(r); setEmail(`demo-${r}@local`); setAuthed(true) }} />
  }

  const initials = email.slice(0, 2).toUpperCase()
  const role = currentRole()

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
        {notice && <div className="notice">{notice}</div>}
        {loading && <div className="loading"><span className="spinner" /> Загрузка данных…</div>}

        {section === 'dashboard' && (
          rows[0] ? (
            <div className="cards">
              {Object.entries(rows[0]).map(([key, value]) => {
                const meta = CARD_STYLE[key] || { icon: '•', tone: 'blue' }
                return (
                  <div className={`card tone-${meta.tone}`} key={key}>
                    <div className="card-top"><span className="card-icon">{meta.icon}</span>
                      <span className="card-label">{label(key)}</span></div>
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
                  <button key={r} className={r === report ? 'selected' : ''} onClick={() => setReport(r)}>{REPORT_LABELS[r]}</button>
                ))}
              </div>
              <button className="primary" onClick={async () => {
                try {
                  const data = await request<Row[] | Row>(`/reports/${report}`)
                  setReportRows(Array.isArray(data) ? data : [data])
                  setError('')
                } catch (e) { setError((e as Error).message) }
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

        {section === 'users' && <UsersPanel canEdit={role === 'admin'} onError={setError} />}

        {section === 'settings' && <SettingsPanel canEdit={role === 'admin'} onError={setError} />}

        {section === 'vehicles' ? (
          <div>
            {role === 'admin' && (
              <div className="toolbar">
                <button className="primary" onClick={importFrom1c}>⇩ Импорт из 1С</button>
                <span className="muted">Загрузить справочник автомобилей из CSV</span>
              </div>
            )}
            {rows.length ? <VehicleGrid rows={rows} /> : !loading &&
              <div className="empty-state"><span>▤</span><p>Автомобилей пока нет</p></div>}
          </div>
        ) : !['dashboard', 'map', 'reports', 'simulator', 'vehicles', 'users', 'settings'].includes(section) && (
          <div className="panel"><Table rows={rows} /></div>
        )}
      </main>
    </div>
  )
}
