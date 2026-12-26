
import "./AnswerReliability.css";

function AnswerReliability({ loading = false, reliability = null }) {
  const status = loading
    ? "ANALYZING"
    : reliability?.abstained
      ? "REFUSED"
      : reliability
        ? "ANALYSIS COMPLETE"
        : "STANDBY";

  return (
    <aside className="reliability-panel">
      <div className="reliability-header">
        <div>
          <h2>ANSWER RELIABILITY</h2>
          <span className="reliability-subtitle">
            RAG PERFORMANCE MONITOR
          </span>
        </div>

        <span
          className={`reliability-status ${
            loading ? "is-live" : ""
          }`}
        >
          <span className="status-dot"></span>
          {status}
        </span>
      </div>

      <div className="reliability-score">
        <span className="score-value">
          {reliability?.score != null
            ? `${reliability.score}%`
            : "--"}
        </span>
        <span className="score-label">
          {reliability?.abstained
            ? "ALL CANDIDATES UNRELIABLE"
            : reliability
              ? "ESTIMATED RELIABILITY"
              : "AWAITING ASSESSMENT"}
        </span>
      </div>

      <div className={`ecg-monitor ${loading ? "active" : ""}`}>
        <div className="ecg-grid"></div>

        <svg
          className="ecg-svg"
          viewBox="0 0 600 120"
          preserveAspectRatio="none"
          aria-label="Heartbeat waveform animation"
          role="img"
        >
          <path
            className="ecg-line ecg-line-glow"
            d="M0 60 H100 L125 60 L145 52 L160 70 L180 60 H240 L260 60 L280 12 L300 108 L320 38 L340 60 H420 L440 60 L460 52 L475 70 L495 60 H600"
          />
          <path
            className="ecg-line"
            d="M0 60 H100 L125 60 L145 52 L160 70 L180 60 H240 L260 60 L280 12 L300 108 L320 38 L340 60 H420 L440 60 L460 52 L475 70 L495 60 H600"
          />
        </svg>

        <div className="ecg-scanline"></div>
      </div>

      <div className="ecg-caption">
        <span>{loading ? "SIGNAL ACTIVE" : "SIGNAL MONITOR"}</span>
        <span>{loading ? "PROCESSING..." : "RAG SYSTEM"}</span>
      </div>

      <div className="reliability-divider"></div>

      <h3 className="reliability-section-title">
        PERFORMANCE INDICATORS
      </h3>

      {[
        ["Retrieval relevance", reliability?.retrieval ?? null],
        ["Context support", reliability?.support ?? null],
        ["Answer consistency", reliability?.consistency ?? null],
      ].map(([label, value]) => (
        <div className="reliability-indicator" key={label}>
          <span>{label}</span>
          <strong>{value ?? "--"}</strong>
        </div>
      ))}

      <p className="reliability-note">
        {loading
          ? "Analyzing retrieved context and generating an answer."
          : reliability?.explanation ??
            "Reliability information will appear after an answer is generated."}
      </p>
    </aside>
  );
}

export default AnswerReliability;
