import { useCallback, useEffect, useState } from 'react'
import './App.css'

const API = 'http://127.0.0.1:8000'

type RecordData = Record<string, unknown>

type DashboardData = {
  nodes: RecordData[]
  pods: RecordData[]
  deployments: RecordData[]
  incidents: RecordData[]
  events: RecordData[]
}

const emptyData: DashboardData = {
  nodes: [],
  pods: [],
  deployments: [],
  incidents: [],
  events: [],
}

function getValue(item: RecordData, ...keys: string[]): string {
  for (const key of keys) {
    const value = item[key]
    if (value !== undefined && value !== null) return String(value)
  }
  return '—'
}

function getList(data: unknown): RecordData[] {
  if (Array.isArray(data)) return data as RecordData[]

  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>

    for (const key of ['items', 'results', 'data', 'incidents', 'events', 'pods', 'nodes', 'deployments']) {
      if (Array.isArray(obj[key])) return obj[key] as RecordData[]
    }
  }

  return []
}

function StatCard({
  label,
  value,
  description,
  icon,
  status,
}: {
  label: string
  value: string | number
  description: string
  icon: string
  status?: string
}) {
  return (
    <article className="stat-card">
      <div className="stat-top">
        <span className="stat-label">{label}</span>
        <span className="stat-icon">{icon}</span>
      </div>
      <div className="stat-value">{value}</div>
      <div className="stat-bottom">
        <span>{description}</span>
        {status && <span className="status-dot">{status}</span>}
      </div>
    </article>
  )
}

function App() {
  const [data, setData] = useState<DashboardData>(emptyData)
  const [connected, setConnected] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState('Not yet updated')
  const [activeNav, setActiveNav] = useState('Overview')

  const refresh = useCallback(async () => {
    setLoading(true)
    setError('')

    const endpoints = [
      '/api/kubernetes/nodes',
      '/api/kubernetes/pods',
      '/api/kubernetes/deployments',
      '/api/troubleshooting/history',
      '/api/troubleshooting/events',
    ]

    try {
      const responses = await Promise.all(
        endpoints.map(async (endpoint) => {
          const response = await fetch(`${API}${endpoint}`)
          if (!response.ok) {
            throw new Error(`${endpoint}: HTTP ${response.status}`)
          }
          return response.json()
        }),
      )

      setData({
        nodes: getList(responses[0]),
        pods: getList(responses[1]),
        deployments: getList(responses[2]),
        incidents: getList(responses[3]),
        events: getList(responses[4]),
      })

      setConnected(true)
      setLastUpdated(new Date().toLocaleTimeString())
    } catch (err) {
      setConnected(false)
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to connect to the backend API.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
    const interval = window.setInterval(() => void refresh(), 30000)
    return () => window.clearInterval(interval)
  }, [refresh])

  const readyNodes = data.nodes.filter((node) => {
    const status = getValue(node, 'status', 'phase', 'condition').toLowerCase()
    return status === 'ready' || status === 'true'
  }).length

  const runningPods = data.pods.filter((pod) => {
    const status = getValue(pod, 'status', 'phase').toLowerCase()
    return status === 'running'
  }).length

  const failedPods = data.pods.filter((pod) => {
    const status = getValue(pod, 'status', 'phase').toLowerCase()
    return ['failed', 'error', 'crashloopbackoff', 'imagepullbackoff', 'pending'].includes(status)
  }).length

  const activeIncidents = data.incidents.filter((incident) => {
    const status = getValue(incident, 'status').toLowerCase()
    return status === 'active' || status === 'open' || status === 'investigating'
  })

  const criticalIncidents = activeIncidents.filter((incident) =>
    getValue(incident, 'severity').toLowerCase() === 'critical',
  ).length

  const navigation = [
    { label: 'Overview', icon: '◫' },
    { label: 'Kubernetes', icon: '⬡' },
    { label: 'Incidents', icon: '⚠' },
    { label: 'Analytics', icon: '▥' },
  ]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">K</div>
          <div>
            <h2>KubeOps</h2>
            <span>INTELLIGENCE</span>
          </div>
        </div>

        <div className="sidebar-section">PLATFORM</div>

        <nav className="navigation">
          {navigation.map((item) => (
            <button
              key={item.label}
              className={`nav-item ${activeNav === item.label ? 'active' : ''}`}
              onClick={() => setActiveNav(item.label)}
            >
              <span>{item.icon}</span>
              {item.label}
              {item.label === 'Incidents' && activeIncidents.length > 0 && (
                <span className="nav-count">{activeIncidents.length}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="cluster-indicator">
            <span className={`connection-light ${connected ? 'online' : ''}`} />
            <div>
              <strong>Local Cluster</strong>
              <small>{connected ? 'Connected' : 'Disconnected'}</small>
            </div>
          </div>
          <div className="sidebar-version">KubeOps Intelligence · v1.0</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <div className="breadcrumb">PLATFORM / {activeNav.toUpperCase()}</div>
            <h1>{activeNav}</h1>
          </div>

          <div className="topbar-actions">
            <div className={`api-badge ${connected ? 'connected' : 'disconnected'}`}>
              <span className="connection-light" />
              {connected ? 'API Connected' : 'API Disconnected'}
            </div>
            <button className="refresh-button" onClick={() => void refresh()} disabled={loading}>
              ↻ {loading ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>
        </header>

        <section className="welcome-section">
          <div>
            <div className="eyebrow">KUBERNETES OPERATIONS CENTER</div>
            <h2>Cluster Overview</h2>
            <p>Monitor infrastructure health, workload status and operational incidents.</p>
          </div>
          <div className="updated-time">Last updated: {lastUpdated}</div>
        </section>

        {error && (
          <div className="error-banner">
            <strong>Backend connection issue</strong>
            <span>{error}</span>
            <small>Check that FastAPI is running at {API} and that browser CORS access is configured.</small>
          </div>
        )}

        <section className="section-heading">
          <div>
            <h3>Infrastructure Health</h3>
            <p>Live cluster resource information</p>
          </div>
          <span className="live-label"><span /> LIVE MONITORING</span>
        </section>

        <section className="stats-grid">
          <StatCard
            label="Total Nodes"
            value={data.nodes.length}
            description={`${readyNodes} ready nodes`}
            icon="⬡"
          />
          <StatCard
            label="Total Pods"
            value={data.pods.length}
            description={`${runningPods} running`}
            icon="▣"
          />
          <StatCard
            label="Deployments"
            value={data.deployments.length}
            description="Detected workloads"
            icon="▤"
          />
          <StatCard
            label="Active Incidents"
            value={activeIncidents.length}
            description={`${criticalIncidents} critical incidents`}
            icon="⚠"
          />
        </section>

        <section className="content-grid">
          <article className="panel workload-panel">
            <div className="panel-heading">
              <div>
                <h3>Workload Health</h3>
                <p>Current pod distribution</p>
              </div>
              <span className="panel-icon">▣</span>
            </div>

            <div className="workload-total">
              <strong>{data.pods.length}</strong>
              <span>Total Pods</span>
            </div>

            <div className="progress-track">
              <div
                className="progress-running"
                style={{
                  width: `${data.pods.length ? (runningPods / data.pods.length) * 100 : 0}%`,
                }}
              />
            </div>

            <div className="legend-row">
              <span><i className="legend-dot running" /> Running</span>
              <strong>{runningPods}</strong>
            </div>
            <div className="legend-row">
              <span><i className="legend-dot failed" /> Failed / Unhealthy</span>
              <strong>{failedPods}</strong>
            </div>
            <div className="legend-row">
              <span><i className="legend-dot other" /> Other</span>
              <strong>{Math.max(0, data.pods.length - runningPods - failedPods)}</strong>
            </div>
          </article>

          <article className="panel incidents-panel">
            <div className="panel-heading">
              <div>
                <h3>Active Incidents</h3>
                <p>Detected cluster issues</p>
              </div>
              <span className="incident-count">{activeIncidents.length} ACTIVE</span>
            </div>

            {activeIncidents.length === 0 ? (
              <div className="empty-state">
                <span>✓</span>
                <strong>No active incidents detected</strong>
                <p>There are no active incidents in the returned API data.</p>
              </div>
            ) : (
              <div className="incident-list">
                {activeIncidents.slice(0, 6).map((incident, index) => {
                  const severity = getValue(incident, 'severity')
                  return (
                    <div className="incident-row" key={String(incident.id ?? index)}>
                      <span className={`severity ${severity.toLowerCase()}`}>
                        {severity}
                      </span>
                      <div className="incident-info">
                        <strong>{getValue(incident, 'resource_name', 'resource', 'pod_name')}</strong>
                        <small>
                          {getValue(incident, 'namespace')} · {getValue(incident, 'failure_type', 'reason')}
                        </small>
                      </div>
                      <span className="incident-status">{getValue(incident, 'status')}</span>
                    </div>
                  )
                })}
              </div>
            )}
          </article>
        </section>

        <section className="panel events-panel">
          <div className="panel-heading">
            <div>
              <h3>Recent Kubernetes Events</h3>
              <p>Latest events returned by the cluster API</p>
            </div>
            <span className="event-total">{data.events.length} EVENTS</span>
          </div>

          {data.events.length === 0 ? (
            <div className="table-empty">
              {loading ? 'Loading Kubernetes events...' : 'No event records returned.'}
            </div>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>TYPE</th>
                    <th>REASON</th>
                    <th>OBJECT</th>
                    <th>NAMESPACE</th>
                    <th>MESSAGE</th>
                  </tr>
                </thead>
                <tbody>
                  {data.events.slice(0, 8).map((event, index) => (
                    <tr key={String(event.id ?? index)}>
                      <td>
                        <span className={`event-type ${getValue(event, 'event_type', 'type').toLowerCase()}`}>
                          {getValue(event, 'event_type', 'type')}
                        </span>
                      </td>
                      <td>{getValue(event, 'reason')}</td>
                      <td>{getValue(event, 'object', 'involved_object', 'resource_name')}</td>
                      <td>{getValue(event, 'namespace')}</td>
                      <td className="message-cell">{getValue(event, 'message', 'note')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <footer className="footer">
          <span>KubeOps Intelligence</span>
          <span>Production Operations & Intelligent Troubleshooting</span>
          <span>Local Kubernetes Environment</span>
        </footer>
      </main>
    </div>
  )
}

export default App
