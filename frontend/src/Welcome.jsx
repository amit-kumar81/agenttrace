import { useState } from 'react'
import { api } from './api.js'
import { Message } from './parts.jsx'

export default function Welcome({ onOpen }) {
  const [created, setCreated] = useState(null)
  return (
    <main className="welcome">
      <h1>
        <img src="/icon.svg" alt="" /> AgentTrace
      </h1>
      <p className="lead">
        See what your AI agent did, catch answers that don't match its own data, and turn each
        mistake into a test.
      </p>
      {created ? (
        <NewKey project={created} onOpen={onOpen} />
      ) : (
        <div className="two-columns">
          <CreateForm onCreated={setCreated} />
          <OpenForm onOpen={onOpen} />
        </div>
      )}
    </main>
  )
}

function CreateForm({ onCreated }) {
  const [name, setName] = useState('')
  const [error, setError] = useState(null)

  async function submit(event) {
    event.preventDefault()
    try {
      onCreated(await api('POST', '/projects', { name }))
    } catch (problem) {
      setError(problem)
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>Start a new project</h2>
      <label>
        Project name
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={200} required />
      </label>
      <button>Create project</button>
      {error && <Message error={error} />}
    </form>
  )
}

function OpenForm({ onOpen }) {
  const [key, setKey] = useState('')
  const [error, setError] = useState(null)

  async function submit(event) {
    event.preventDefault()
    try {
      await api('GET', '/project', undefined, key.trim()) // check the key before keeping it
      onOpen(key.trim())
    } catch (problem) {
      setError(problem.status === 401 ? new Error("That key doesn't match a project.") : problem)
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>Open your project</h2>
      <label>
        Project key
        <input
          type="password"
          autoComplete="off"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          required
        />
      </label>
      <button className="secondary">Open project</button>
      {error && <Message error={error} />}
    </form>
  )
}

function NewKey({ project, onOpen }) {
  const [copied, setCopied] = useState(false)

  async function copy() {
    try {
      await navigator.clipboard.writeText(project.key)
      setCopied(true)
    } catch {
      // Copying can be blocked by the browser. The key can still be selected by hand.
    }
  }
  return (
    <section className="card">
      <h2>{project.name} is ready</h2>
      <p>Copy this key now and keep it private. It can't be shown again.</p>
      <div className="key-row">
        <code>{project.key}</code>
        <button className="secondary" onClick={copy}>
          {copied ? 'Copied' : 'Copy key'}
        </button>
      </div>
      <button onClick={() => onOpen(project.key)}>Open project</button>
    </section>
  )
}
