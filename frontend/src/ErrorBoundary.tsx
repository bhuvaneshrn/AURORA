import { Component, type ReactNode } from "react";

interface Props { children: ReactNode; }
interface State { hasError: boolean; error: string; }

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: "" };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error: error.message + "\n" + error.stack };
  }

  componentDidCatch(error: Error, info: { componentStack: string }) {
    console.error("AURORA React crash:", error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          background: "#0a0f1e", color: "#ef4444",
          padding: "40px", fontFamily: "monospace",
          minHeight: "100vh", whiteSpace: "pre-wrap"
        }}>
          <h1 style={{color:"#ef4444"}}>⚠ AURORA React Error</h1>
          <p style={{color:"#94a3b8"}}>Copy this and send to Claude:</p>
          <pre style={{
            background:"#111827", padding:"20px",
            borderRadius:"8px", color:"#fca5a5",
            fontSize:"12px", overflow:"auto"
          }}>
            {this.state.error}
          </pre>
          <button
            onClick={() => window.location.reload()}
            style={{
              marginTop:"20px", padding:"10px 20px",
              background:"#1e3a5f", color:"white",
              border:"none", borderRadius:"6px", cursor:"pointer"
            }}
          >
            Reload Dashboard
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
