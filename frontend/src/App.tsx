
import { useCallback, useEffect, useState } from 'react'
import './App.css'

type Vehicle = {
  id: string
  position: [number, number]
  speed: number
  road_id: string
  lane_id: string
  lane_position: number
  route: string[]
}

type SimulationStatus = {
  running: boolean
  time: number | null
  vehicles: Vehicle[]
}

type Alert = {
  type: string
  vehicle_id: string
  distance: number
  message: string
}

type YieldingStatus = {
  enabled: boolean
  target_speed: number
  yielding_vehicle_ids: string[]
}

const emptyStatus: SimulationStatus = {
  running: false,
  time: null,
  vehicles: [],
}

async function api<T>(path: string, method = 'GET'): Promise<T> {
  const response = await fetch(`/api${path}`, { method })
  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : `Request failed (${response.status})`,
    )
  }

  return data as T
}

function App() {
  const [entering, setEntering] = useState(false)
  const [entered, setEntered] = useState(false)
  const [status, setStatus] = useState<SimulationStatus>(emptyStatus)
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [yielding, setYielding] = useState<YieldingStatus>({
    enabled: false,
    target_speed: 2,
    yielding_vehicle_ids: [],
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)

  const refreshData = useCallback(async () => {
    const [nextStatus, nextAlerts, nextYielding] = await Promise.all([
      api<SimulationStatus>('/simulation/status'),
      api<{ alerts: Alert[] }>('/alerts'),
      api<YieldingStatus>('/yielding/status'),
    ])

    setStatus(nextStatus)
    setAlerts(nextAlerts.alerts)
    setYielding(nextYielding)
    setLastUpdated(new Date().toLocaleTimeString())
    setError('')
  }, [])

  useEffect(() => {
    if (!entered) return

    let active = true

    const refresh = async () => {
      try {
        const [nextStatus, nextAlerts, nextYielding] = await Promise.all([
          api<SimulationStatus>('/simulation/status'),
          api<{ alerts: Alert[] }>('/alerts'),
          api<YieldingStatus>('/yielding/status'),
        ])

        if (!active) return
        setStatus(nextStatus)
        setAlerts(nextAlerts.alerts)
        setYielding(nextYielding)
        setLastUpdated(new Date().toLocaleTimeString())
        setError('')
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Could not reach SafeSiren API')
        }
      }
    }

    void refresh()
    const timer = window.setInterval(() => void refresh(), 2000)

    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [entered])

  const enterOperations = () => {
    if (entering || entered) return
    setEntering(true)
    window.setTimeout(() => {
      setEntered(true)
      setEntering(false)
    }, 900)
  }

  const runAction = async (action: () => Promise<unknown>) => {
    if (busy) return
    setBusy(true)
    setError('')

    try {
      await action()
      await refreshData()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The action failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className={`experience ${entering ? 'is-entering' : ''} ${entered ? 'has-entered' : ''}`}>
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      <header className="topbar">
        <a className="brand" href="#home" aria-label="SafeSiren home">
          <span className="brand-mark"><span /><span /><span /></span>
          <span>SAFESIREN</span>
        </a>
        <div className="system-status">
          <span className="status-dot" />
          <span>EMERGENCY RESPONSE SYSTEM</span>
        </div>
        <span className="version">PROTOTYPE / 01</span>
      </header>

      {!entered ? (
        <section className="landing" id="home">
          <div className="scene">
            <div className="scene-grid" />
            <div className="horizon" />
            <div className="route route-left" />
            <div className="route route-right" />
            <div className="city city-back">
              <span /><span /><span /><span /><span /><span /><span />
            </div>
            <div className="city city-front">
              <span /><span /><span /><span /><span /><span /><span /><span />
            </div>
            <div className="road">
              <div className="road-line" />
              <div className="road-glow" />
              <div className="ambulance">
                <div className="ambulance-light" />
                <div className="ambulance-cross">+</div>
              </div>
            </div>
            <div className="scene-label label-left">
              <span>01 / RESPONSE</span><span>INTELLIGENT MOBILITY</span>
            </div>
            <div className="scene-label label-right">
              <span>LIVE SYSTEM</span><span>ROUTE CLEARANCE</span>
            </div>
            <div className="coordinates">13°04' N&nbsp; 80°12' E</div>
          </div>

          <div className="hero-copy">
            <p className="eyebrow"><span className="eyebrow-line" />EVERY SECOND MATTERS</p>
            <h1>Make way.<br /><span>Save lives.</span></h1>
            <p className="hero-description">
              An intelligent ambulance route-clearance system designed
              to help emergency vehicles move through traffic with less delay.
            </p>
            <button className="enter-button" type="button" onClick={enterOperations} disabled={entering}>
              <span>{entering ? 'ENTERING OPERATIONS' : 'ENTER OPERATIONS'}</span>
              <span className="button-arrow">↗</span>
            </button>
            <div className="hero-footnote">
              <span>01</span><span className="footnote-line" /><span>THE RESPONSE BEGINS HERE</span>
            </div>
          </div>

          <footer className="landing-footer">
            <span>SAFESIREN / INTELLIGENT EMERGENCY MOBILITY</span>
            <span>BUILT FOR THE SECONDS THAT MATTER</span>
          </footer>
        </section>
      ) : (
        <section className="operations">
          <div className="operations-heading">
            <p className="eyebrow"><span className="eyebrow-line" />SAFESIREN CONTROL</p>
            <h1>Operations <span>centre.</span></h1>
            <p>Live controls and status from the SafeSiren simulation backend.</p>
          </div>

          <div className="connection-line">
            <span className={`status-dot ${error ? 'offline-dot' : ''}`} />
            {error ? 'API CONNECTION / ERROR' : 'API CONNECTION / CONNECTED'}
            <span className="updated-time">
              {lastUpdated ? `UPDATED ${lastUpdated}` : 'SYNCING…'}
            </span>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <strong>Request failed</strong>
              <span>{error}</span>
              <button type="button" onClick={() => void runAction(refreshData)} disabled={busy}>
                RETRY
              </button>
            </div>
          )}

          <div className="metrics-grid">
            <article className="metric">
              <span className="metric-label">SIMULATION</span>
              <strong className="metric-value">{status.running ? 'RUNNING' : 'STOPPED'}</strong>
              <span className="metric-note">Reported by SUMO</span>
            </article>
            <article className="metric">
              <span className="metric-label">SIMULATION TIME</span>
              <strong className="metric-value">
                {status.time === null ? '—' : `${status.time.toFixed(1)} s`}
              </strong>
              <span className="metric-note">Simulation clock</span>
            </article>
            <article className="metric">
              <span className="metric-label">ACTIVE VEHICLES</span>
              <strong className="metric-value">{status.vehicles.length}</strong>
              <span className="metric-note">Currently in the network</span>
            </article>
            <article className="metric">
              <span className="metric-label">TRAFFIC ALERTS</span>
              <strong className="metric-value">{alerts.length}</strong>
              <span className="metric-note">Current detected alerts</span>
            </article>
          </div>

          <div className="control-panel">
            <div className="panel-topline">
              <span>SIMULATION CONTROL</span>
              <span className="panel-indicator">
                <span className={`status-dot ${status.running ? '' : 'idle-dot'}`} />
                {status.running ? 'RUNNING' : 'NOT RUNNING'}
              </span>
            </div>
            <div className="control-actions">
              <button
                className="action-button primary-action"
                disabled={busy || status.running}
                onClick={() => void runAction(() => api('/simulation/start', 'POST'))}
              >
                {busy ? 'PROCESSING…' : 'START SIMULATION'}
              </button>
              <button
                className="action-button"
                disabled={busy || !status.running}
                onClick={() => void runAction(() => api('/simulation/step', 'POST'))}
              >
                ADVANCE ONE STEP →
              </button>
              <button
                className="action-button"
                disabled={busy}
                onClick={() => void runAction(refreshData)}
              >
                REFRESH DATA
              </button>
            </div>
            <p className="control-hint">
              The simulation advances only when you request a step. Status and alerts refresh automatically.
            </p>
          </div>

          <div className="dashboard-columns">
            <section className="data-panel">
              <div className="data-panel-heading">
                <h2>Traffic alerts</h2>
                <span>{alerts.length} DETECTED</span>
              </div>
              {alerts.length === 0 ? (
                <p className="empty-message">No current alerts reported by the alert engine.</p>
              ) : (
                <div className="alert-list">
                  {alerts.map((alert, index) => (
                    <article className="alert-item" key={`${alert.type}-${alert.vehicle_id}-${index}`}>
                      <span className="alert-marker">!</span>
                      <div className="alert-content">
                        <strong>{alert.type.replaceAll('_', ' ')}</strong>
                        <span>{alert.message}</span>
                        <small>VEHICLE {alert.vehicle_id} · {alert.distance.toFixed(1)} M</small>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="data-panel">
              <div className="data-panel-heading">
                <h2>Yielding control</h2>
                <span className={yielding.enabled ? 'enabled-label' : ''}>
                  {yielding.enabled ? 'ENABLED' : 'DISABLED'}
                </span>
              </div>
              <p className="yield-description">
                Automatically apply the existing yielding policy when advancing simulation steps.
              </p>
              <div className="yield-setting">
                <span>Target speed</span>
                <strong>{yielding.target_speed.toFixed(1)} m/s</strong>
              </div>
              <div className="control-actions yielding-actions">
                <button
                  className="action-button primary-action"
                  disabled={busy || yielding.enabled}
                  onClick={() => void runAction(() => api('/yielding/enable', 'POST'))}
                >
                  ENABLE YIELDING
                </button>
                <button
                  className="action-button"
                  disabled={busy || !yielding.enabled}
                  onClick={() => void runAction(() => api('/yielding/disable', 'POST'))}
                >
                  DISABLE
                </button>
              </div>
              <div className="yielding-vehicles">
                <span>VEHICLES CURRENTLY YIELDING</span>
                <strong>
                  {yielding.yielding_vehicle_ids.length
                    ? yielding.yielding_vehicle_ids.join(', ')
                    : 'None reported'}
                </strong>
              </div>
            </section>
          </div>

          <section className="data-panel vehicle-panel">
            <div className="data-panel-heading">
              <h2>Vehicle telemetry</h2>
              <span>{status.vehicles.length} VEHICLES</span>
            </div>
            {status.vehicles.length === 0 ? (
              <p className="empty-message">No vehicles currently reported. Start the simulation to load telemetry.</p>
            ) : (
              <div className="table-scroll">
                <table className="vehicle-table">
                  <thead>
                    <tr>
                      <th>Vehicle</th><th>Speed</th><th>Road</th><th>Lane</th><th>Position</th>
                    </tr>
                  </thead>
                  <tbody>
                    {status.vehicles.map((vehicle) => (
                      <tr key={vehicle.id}>
                        <td>{vehicle.id}</td>
                        <td>{vehicle.speed.toFixed(2)} m/s</td>
                        <td>{vehicle.road_id}</td>
                        <td>{vehicle.lane_id}</td>
                        <td>{vehicle.lane_position.toFixed(1)} m</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <div className="panel-bottomline operations-footer">
            <span>SAFE RESPONSE / CONTROL LAYER</span>
            <button className="back-button" type="button" onClick={() => setEntered(false)}>
              ← RETURN TO INTRO
            </button>
          </div>
        </section>
      )}
    </main>
  )
}

export default App
