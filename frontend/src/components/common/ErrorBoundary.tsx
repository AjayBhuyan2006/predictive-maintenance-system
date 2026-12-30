import { Component, type ReactNode } from 'react'

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="card m-4 space-y-3 text-sm">
        <p>Something went wrong while showing this page.</p>
        <button className="btn-primary" onClick={() => window.location.reload()}>Reload</button>
      </div>
    )
  }
}
