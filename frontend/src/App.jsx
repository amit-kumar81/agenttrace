import { useEffect, useState } from 'react'
import { forgetKey, getKey, saveKey, useLoad } from './api.js'
import { Message } from './parts.jsx'
import RulesPage from './RulesPage.jsx'
import RunPage from './RunPage.jsx'
import RunsPage from './RunsPage.jsx'
import TestsPage from './TestsPage.jsx'
import Welcome from './Welcome.jsx'

export default function App() {
  const [key, setKey] = useState(getKey)

  function open(newKey) {
    saveKey(newKey)
    window.location.hash = '#/runs'
    setKey(newKey)
  }
  function leave() {
    forgetKey()
    setKey(null)
  }
  return key ? <Project onLeave={leave} /> : <Welcome onOpen={open} />
}

// The part of the address after "#" says which page to show.
function useRoute() {
  const read = () => window.location.hash.slice(2) || 'runs'
  const [route, setRoute] = useState(read)
  useEffect(() => {
    const update = () => {
      setRoute(read())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return route
}

const PAGES = { runs: 'Runs', tests: 'Tests', rules: 'Rules' }

function Project({ onLeave }) {
  const [page, id] = useRoute().split('/')
  const project = useLoad('/project')

  // The saved key no longer works, so go back to the start.
  useEffect(() => {
    if (project.error?.status === 401) onLeave()
  }, [project.error, onLeave])

  return (
    <>
      <header>
        <a className="brand" href="#/runs">
          <img src="/icon.svg" alt="" /> AgentTrace
        </a>
        <nav>
          {Object.entries(PAGES).map(([name, title]) => (
            <a key={name} href={`#/${name}`} aria-current={page === name ? 'page' : undefined}>
              {title}
            </a>
          ))}
        </nav>
        <span className="project-name">{project.data?.name}</span>
        <button className="quiet" onClick={onLeave}>
          Leave project
        </button>
      </header>
      <main>
        {project.error && <Message error={project.error} />}
        {page === 'runs' && !id && <RunsPage />}
        {page === 'runs' && id && <RunPage key={id} id={id} />}
        {page === 'tests' && <TestsPage />}
        {page === 'rules' && <RulesPage />}
        {!(page in PAGES) && <Message>This page doesn't exist.</Message>}
      </main>
    </>
  )
}
