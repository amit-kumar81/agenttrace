// Small pieces used on several pages.

const STATUS = {
  failed: 'Failed',
  warning: 'Warning',
  passed: 'Passed',
  not_checked: 'Not checked',
}

export function Status({ value }) {
  return <span className={`status ${value}`}>{STATUS[value]}</span>
}

export function Message({ error, children }) {
  return (
    <p className={error ? 'message error' : 'message'} role={error ? 'alert' : undefined}>
      {error ? error.message : children}
    </p>
  )
}

// A chat agent may record the whole conversation as the question.
const isConversation = (value) =>
  Array.isArray(value) && value.length > 0 && value.every((m) => typeof m?.content === 'string')

// Questions and answers are usually text, but an agent may use any JSON value.
export function asText(value) {
  if (value === null || value === undefined) return 'No answer'
  if (isConversation(value)) return value.at(-1).content // the newest question
  return typeof value === 'string' ? value : JSON.stringify(value)
}

export function Question({ value }) {
  if (!isConversation(value)) return <p>{asText(value)}</p>
  return value.map((message, index) => (
    <p key={index}>
      <strong>{message.role}:</strong> {message.content}
    </p>
  ))
}

export function Json({ value }) {
  return <pre>{JSON.stringify(value, null, 2)}</pre>
}

const WORDS = { pass: 'passed', warn: 'warning', fail: 'failed' }

export function Checks({ checks }) {
  return (
    <ul className="checks">
      {checks.map((check, index) => (
        <li key={index}>
          <Status value={WORDS[check.result]} />
          <div>
            <strong>{check.name}</strong>
            <p>{check.message}</p>
          </div>
        </li>
      ))}
    </ul>
  )
}
