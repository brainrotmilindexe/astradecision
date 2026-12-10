import { Component, ErrorInfo, ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

/**
 * Catches a render error in one page so the navigation shell stays usable.
 * Without this, a single failing component blanked the whole application.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    // Keep the technical detail in the browser console for debugging.
    console.error("Page render failed", error, info.componentStack);
  }

  render(): ReactNode {
    if (!this.state.error) return this.props.children;
    return (
      <div className="panel p-6">
        <div className="label mb-2" style={{ color: "var(--error)" }}>Page error</div>
        <h2 className="font-display text-lg">This page could not be displayed</h2>
        <p className="mt-2 text-xs" style={{ color: "var(--muted)" }}>
          The rest of the application still works. Use the navigation to continue, or reload the page.
        </p>
        <pre className="mt-3 max-h-40 overflow-auto scroll-thin rounded-lg p-2 text-[10px]"
             style={{ background: "var(--surface-3)" }}>
          {this.state.error.message}
        </pre>
        <button className="btn btn-primary mt-4" onClick={() => this.setState({ error: null })}>
          Try again
        </button>
      </div>
    );
  }
}
