import { useState } from 'react'
import { api, useLoad } from './api.js'
import { asText, Checks, Json, Message, Question, Status } from './parts.jsx'

export default function RunPage({ id }) {
  const { data: run, error, reload } = useLoad(`/runs/${encodeURIComponent(id)}`)
  if (error) return <Message error={error} />
  if (!run) return <Message>Loading…</Message>

  return (
    <>
      <a href="#/runs">← All runs</a>
      <div className="title-row">
        <h1>{asText(run.question)}</h1>
        <Status value={run.status} />
      </div>
      <p className="facts">
        {run.agent} · {new Date(run.started_at).toLocaleString()} · {run.duration_ms} ms
      </p>

      <h2>What happened</h2>
      <ol className="timeline">
        <li>
          <h3>Question</h3>
          <Question value={run.question} />
        </li>
        {run.steps.map((step, index) => (
          <li key={index} className={step.error ? 'bad' : undefined}>
            <h3>
              Called <code>{step.tool}</code>
              <small>{step.duration_ms} ms</small>
            </h3>
            <div className="two-columns">
              <div>
                <h4>Inputs</h4>
                <Json value={step.inputs} />
              </div>
              <div>
                <h4>{step.error ? 'Error' : 'Data returned'}</h4>
                {step.error ? <pre>{step.error}</pre> : <Json value={step.result} />}
              </div>
            </div>
          </li>
        ))}
        <li className={run.status === 'failed' ? 'bad' : undefined}>
          <h3>{run.error ? 'Stopped with an error' : 'Answer'}</h3>
          <p>{run.error ?? asText(run.answer)}</p>
        </li>
      </ol>

      <h2>Checks</h2>
      {run.checks.length > 0 ? (
        <Checks checks={run.checks} />
      ) : (
        <Message>
          Nothing suspicious, but no rule says what a right answer looks like.{' '}
          <a href="#/rules">Add a rule</a> to check answers like this one.
        </Message>
      )}

      <SaveTest run={run} onSaved={reload} />
    </>
  )
}

function SaveTest({ run, onSaved }) {
  const [text, setText] = useState((run.expected ?? []).join('\n'))
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState(null)

  async function submit(event) {
    event.preventDefault()
    const expected = text.split('\n').filter((line) => line.trim())
    try {
      await api('PUT', `/tests/${run.id}`, { expected })
      setSaved(true)
      setError(null)
      onSaved()
    } catch (problem) {
      setSaved(false)
      setError(problem)
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>{run.expected ? 'This run is a test' : 'Save as a test'}</h2>
      <p>
        AgentTrace will ask your agent this question again with the same saved data, and check that
        the new answer is right.
      </p>
      <label>
        A right answer must include (one per line)
        <textarea
          rows={3}
          value={text}
          placeholder="Delayed"
          onChange={(e) => {
            setText(e.target.value)
            setSaved(false)
          }}
          required
        />
      </label>
      <button disabled={!text.trim()}>{run.expected ? 'Update test' : 'Save test'}</button>
      {saved && (
        <Message>
          Saved. <a href="#/tests">See your tests</a>
        </Message>
      )}
      {error && <Message error={error} />}
    </form>
  )
}
