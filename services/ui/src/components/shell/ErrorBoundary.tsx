import { Component, type ErrorInfo, type ReactNode } from "react";
import { Button } from "@/components/ui/button";

/** A render error shows this instead of a blank page. It never shows the stack to the user. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("ui_render_error", error.message, info.componentStack);
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <section role="alert" className="panel mx-auto max-w-md space-y-3 p-6">
        <h1 className="text-xl font-semibold">This page failed to draw</h1>
        <p className="text-sm text-[var(--muted)]">Nothing was lost: your saved ideas and verdicts are stored on the server. Reload the page, or go back to the start.</p>
        <div className="flex gap-2">
          <Button onClick={() => window.location.reload()}>Reload</Button>
          <Button variant="outline" onClick={() => window.location.assign("/")}>
            Go to start
          </Button>
        </div>
      </section>
    );
  }
}
