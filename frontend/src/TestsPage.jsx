import { useState } from 'react'
import { api, useLoad } from './api.js'
import { asText, Checks, Message, Status } from './parts.jsx'

export default function TestsPage() {
  const { data: tests, error, reload } = useLoad('/tests')
  const [deleteError, setDeleteError] = useState(null)

  async function remove(test) {
    if (!window.confirm(`Delete the test "${asText(test.question)}"? The run is kept.`)) return
    try {
      await api('DELETE', `/tests/${test.run_id}`)
      setDeleteError(null)
      reload()
    } catch (problem) {
      setDeleteError(problem)
    }
  }
  return (
    <>
      <div className="title-row">
        <h1>Tests</h1>
        <button className="secondary" onClick={reload}>
          Refresh
        </button>
      </div>
      <section className="card">
        <h2>Run your tests</h2>
        <p>
          Your agent lives in your own code, so the tests run there. Give AgentTrace the function
          that answers a question. Its tools return the saved data, so no real service is called.
        </p>
        <pre>agenttrace.run_tests(ask)</pre>
      </section>

      {(error || deleteError) && <Message error={error || deleteError} />}
      {!tests && !error && <Message>Loading…</Message>}
      {tests?.length === 0 && (
        <Message>
          No tests yet. Open a <a href="#/runs">run</a> and save it as a test.
        </Message>
      )}
      {tests?.map((test) => (
        <article className="card" key={test.run_id}>
          <div className="title-row">
            <h2>
              <a href={`#/runs/${test.run_id}`}>{asText(test.question)}</a>
            </h2>
            {test.last_status ? (
              <Status value={test.last_status} />
            ) : (
              <span className="status not_checked">Not run yet</span>
            )}
          </div>
          <dl>
            <dt>Must include</dt>
            <dd>{test.expected.join(', ')}</dd>
            <dt>First answer</dt>
            <dd>{asText(test.first_answer)}</dd>
            {test.last_status && (
              <>
                <dt>Latest answer</dt>
                <dd>{asText(test.last_answer)}</dd>
                <dt>Last run</dt>
                <dd>{new Date(test.last_run_at).toLocaleString()}</dd>
              </>
            )}
          </dl>
          {test.last_checks && <Checks checks={test.last_checks} />}
          <button className="quiet" onClick={() => remove(test)}>
            Delete test
          </button>
        </article>
      ))}
    </>
  )
}
