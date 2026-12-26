import { useState } from 'react'
import { useLoad } from './api.js'
import { asText, Message, Status } from './parts.jsx'

const FILTERS = {
  '': 'All',
  failed: 'Failed',
  warning: 'Warning',
  passed: 'Passed',
  not_checked: 'Not checked',
}
const PAGE_SIZE = 50

export default function RunsPage() {
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(0)
  const { data: runs, error, reload } = useLoad(
    `/runs?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}` + (filter && `&status=${filter}`),
  )

  return (
    <>
      <div className="title-row">
        <h1>Runs</h1>
        <button className="secondary" onClick={reload}>
          Refresh
        </button>
      </div>
      <div className="filters" role="group" aria-label="Show runs that are">
        {Object.entries(FILTERS).map(([value, title]) => (
          <button
            key={value}
            aria-pressed={filter === value}
            onClick={() => {
              setFilter(value)
              setPage(0)
            }}
          >
            {title}
          </button>
        ))}
      </div>

      {error && <Message error={error} />}
      {!runs && !error && <Message>Loading…</Message>}
      {runs?.length === 0 && (filter || page > 0 ? <Message>No runs here.</Message> : <FirstRun />)}
      {runs?.length > 0 && (
        <ul className="rows">
          {runs.map((run) => (
            <li key={run.id}>
              <a href={`#/runs/${run.id}`}>
                <Status value={run.status} />
                <span className="row-text">
                  <strong>{asText(run.question)}</strong>
                  <span>{asText(run.answer)}</span>
                </span>
                <span className="row-facts">
                  <span>{run.agent}</span>
                  <time dateTime={run.started_at}>{new Date(run.started_at).toLocaleString()}</time>
                </span>
              </a>
            </li>
          ))}
        </ul>
      )}
      {(page > 0 || runs?.length === PAGE_SIZE) && (
        <div className="pager">
          <button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>
            Newer
          </button>
          <button
            className="secondary"
            disabled={runs?.length !== PAGE_SIZE}
            onClick={() => setPage(page + 1)}
          >
            Older
          </button>
        </div>
      )}
    </>
  )
}

const EXAMPLE = `import agenttrace

agenttrace.init(api_key="your project key", url="${window.location.origin}")

@agenttrace.tool
def get_order(order_id):
    return db.find_order(order_id)

with agenttrace.trace("order-bot", question) as run:
    run.answer = my_agent(question)`

function FirstRun() {
  return (
    <section className="card">
      <h2>No runs yet</h2>
      <p>Add AgentTrace to your agent, ask it a question, then press Refresh.</p>
      <pre>{EXAMPLE}</pre>
    </section>
  )
}
