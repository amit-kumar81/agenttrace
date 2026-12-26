import { useState } from 'react'
import { api, useLoad } from './api.js'
import { Message } from './parts.jsx'

export default function RulesPage() {
  const { data: rules, error, reload } = useLoad('/rules')
  const [tool, setTool] = useState('')
  const [field, setField] = useState('')
  const [saveError, setSaveError] = useState(null)

  async function change(method, path, body) {
    try {
      await api(method, path, body)
      setSaveError(null)
      reload()
      return true
    } catch (problem) {
      setSaveError(problem)
      return false
    }
  }
  async function submit(event) {
    event.preventDefault()
    if (await change('POST', '/rules', { tool, field })) {
      setTool('')
      setField('')
    }
  }
  return (
    <>
      <h1>Rules</h1>
      <p className="lead">
        A rule says which part of the data the answer must mention. If the data says Delayed and the
        answer doesn't, the run is marked Failed.
      </p>
      <form className="card rule-form" onSubmit={submit}>
        <label>
          When the agent calls
          <input
            value={tool}
            placeholder="get_order"
            onChange={(e) => setTool(e.target.value)}
            maxLength={200}
            required
          />
        </label>
        <label>
          the answer must mention
          <input
            value={field}
            placeholder="status"
            onChange={(e) => setField(e.target.value)}
            maxLength={200}
            required
          />
        </label>
        <button>Add rule</button>
        <p className="hint">
          For data inside a list, give its position, starting at 0. For example,{' '}
          <code>workers.0.name</code> is the first worker's name.
        </p>
      </form>

      {(error || saveError) && <Message error={error || saveError} />}
      {!rules && !error && <Message>Loading…</Message>}
      {rules?.length === 0 && <Message>No rules yet.</Message>}
      {rules?.length > 0 && (
        <ul className="rows">
          {rules.map((rule) => (
            <li key={rule.id} className="rule">
              <span>
                After <code>{rule.tool}</code>, the answer must mention <code>{rule.field}</code>
              </span>
              <button
                className="quiet"
                aria-label={`Delete the rule for ${rule.tool} ${rule.field}`}
                onClick={() => change('DELETE', `/rules/${rule.id}`)}
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
