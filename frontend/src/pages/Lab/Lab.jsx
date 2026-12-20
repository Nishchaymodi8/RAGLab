import { useEffect, useState, useCallback, useMemo } from "react";
import ReactMarkdown from "react-markdown";
import "./Lab.css";
import Navbar from "../../components/Navbar/Navbar";
import { authenticatedFetch } from "../../utils/api";

function Lab() {
  const [documents, setDocuments] = useState([]);
  const [datasets, setDatasets] = useState([]);
  const [runs, setRuns] = useState([]);

  const [selectedRunId, setSelectedRunId] = useState(null);
  const [selectedRunDetail, setSelectedRunDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [compareIds, setCompareIds] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [comparing, setComparing] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Run Evaluation Form State
  const [formDatasetId, setFormDatasetId] = useState("");
  const [strategy, setStrategy] = useState("hybrid");
  const [topK, setTopK] = useState(5);
  const [lexicalEngine, setLexicalEngine] = useState("bm25");
  const [rerank, setRerank] = useState(false);
  const [startingRun, setStartingRun] = useState(false);

  const [insights, setInsights] = useState("");
  const [insightsLoading, setInsightsLoading] = useState(false);

  const fetchOverviewData = useCallback(async (showSpinner = false) => {
    if (showSpinner) setLoading(true);
    try {
      const [docsRes, datasetsRes, runsRes] = await Promise.all([
        authenticatedFetch("/documents/"),
        authenticatedFetch("/datasets/"),
        authenticatedFetch("/evaluation-runs/"),
      ]);

      if (docsRes.ok) {
        const docsData = await docsRes.json();
        setDocuments(docsData);
      }

      if (datasetsRes.ok) {
        const datasetsData = await datasetsRes.json();
        setDatasets(datasetsData);
        if (datasetsData.length > 0 && !formDatasetId) {
          setFormDatasetId(String(datasetsData[0].id));
        }
      }

      if (runsRes.ok) {
        const runsData = await runsRes.json();
        setRuns(runsData);
      }
    } catch (err) {
      setError(err.message || "Failed to load lab data.");
    } finally {
      if (showSpinner) setLoading(false);
    }
  }, [formDatasetId]);

  useEffect(() => {
    fetchOverviewData(true);
  }, [fetchOverviewData]);

  // Auto-poll every 2 seconds while any run is pending or running
  useEffect(() => {
    const hasActiveRun = runs.some(
      (run) => run.status === "pending" || run.status === "running"
    );
    if (!hasActiveRun) return;

    const interval = setInterval(() => {
      fetchOverviewData(false);
    }, 2000);

    return () => clearInterval(interval);
  }, [runs, fetchOverviewData]);
  // Refresh selected run details automatically when its status changes to completed
  useEffect(() => {
    if (!selectedRunId || !selectedRunDetail) return;
    const updatedRun = runs.find((r) => r.id === selectedRunId);
    if (
      updatedRun &&
      updatedRun.status === "completed" &&
      selectedRunDetail.status !== "completed"
    ) {
      handleSelectRun(selectedRunId);
    }
  }, [runs, selectedRunId, selectedRunDetail]);
  const handleSelectRun = async (runId) => {
    setSelectedRunId(runId);
    setDetailLoading(true);
    setInsights("");
    setError("");

    try {
      const res = await authenticatedFetch(`/evaluation-runs/${runId}/`);
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Failed to load run details.");
      }
      setSelectedRunDetail(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setDetailLoading(false);
    }
  };
  const handleGenerateInsights = async () => {
    if (!selectedRunId) return;
    setInsightsLoading(true);
    setError("");

    try {
      const res = await authenticatedFetch(
        `/evaluation-runs/${selectedRunId}/insights/`,
        { method: "POST" }
      );
      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || "Failed to generate AI insights.");
      }

      setInsights(data.insights);
    } catch (err) {
      setError(err.message);
    } finally {
      setInsightsLoading(false);
    }
  };

  const handleStartRun = async (event) => {
    event.preventDefault();
    if (!formDatasetId) {
      setError("Please select a dataset first.");
      return;
    }

    setStartingRun(true);
    setError("");

    try {
      const res = await authenticatedFetch("/evaluation-runs/", {
        method: "POST",
        body: JSON.stringify({
          dataset_id: Number(formDatasetId),
          configuration: {
            strategy,
            top_k: Number(topK),
            chunk_size: 500,
            chunk_overlap: 50,
            retrieval_params: {
              rerank,
              lexical_engine: lexicalEngine,
            },
          },
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(
          data.detail ||
          data.dataset_id?.[0] ||
          data.configuration?.strategy?.[0] ||
          "Failed to start evaluation run."
        );
      }

      setRuns((prev) => [data, ...prev]);
      handleSelectRun(data.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setStartingRun(false);
    }
  };

  const toggleCompareId = (runId) => {
    setCompareIds((prev) => {
      if (prev.includes(runId)) return prev.filter((id) => id !== runId);
      if (prev.length >= 2) return [prev[1], runId];
      return [...prev, runId];
    });
  };

  const handleCompare = async () => {
    if (compareIds.length !== 2) return;
    setComparing(true);
    setError("");

    try {
      const res = await authenticatedFetch("/evaluation-runs/compare/", {
        method: "POST",
        body: JSON.stringify({ run_ids: compareIds }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Could not compare these runs.");
      }

      setComparison(data);
    } catch (err) {
      setError(err.message);
      setComparison(null);
    } finally {
      setComparing(false);
    }
  };

  // Derived metrics for Overview Cards
  const totalChunks = useMemo(
    () => documents.reduce((sum, doc) => sum + (doc.chunks || 0), 0),
    [documents]
  );

  const latestRun = runs[0] || null;

  const avgLatencyMs = useMemo(() => {
    if (!selectedRunDetail?.query_results?.length) return null;
    const valid = selectedRunDetail.query_results
      .map((q) => q.retrieval_latency_ms)
      .filter((v) => typeof v === "number");
    if (!valid.length) return null;
    return valid.reduce((a, b) => a + b, 0) / valid.length;
  }, [selectedRunDetail]);

  const bestMethod = useMemo(() => {
    const completed = runs.filter((r) => r.status === "completed");
    if (!completed.length) return null;

    let best = null;
    let bestScore = -1;

    for (const run of completed) {
      const metric =
        run.metric_results?.find((m) => m.metric_name === "recall_at_k") ||
        run.metric_results?.find((m) => m.metric_name === "mrr") ||
        run.metric_results?.find((m) => m.metric_name === "token_f1");

      if (metric && metric.value > bestScore) {
        bestScore = metric.value;
        best = {
          strategy: run.configuration?.strategy || "unknown",
          metricName: metric.metric_name,
          value: metric.value,
        };
      }
    }
    return best;
  }, [runs]);

  const hasActiveRun = runs.some(
    (r) => r.status === "pending" || r.status === "running"
  );

  return (
    <div className="lab-container">
      <Navbar />
      <main className="lab-page">
        <div className="lab-header">
          <div>
            <p className="lab-eyebrow">RAG ENGINEERING LAB</p>
            <h1>Lab</h1>
            <p className="lab-description">
              Inspect retrieval, ranking, context selection, and answer generation.
            </p>
          </div>

          <div className="lab-status">
            <span
              className={`status-dot ${hasActiveRun ? "active" : "ready"}`}
            ></span>
            {loading ? "Loading..." : hasActiveRun ? "Running evaluation..." : "Ready"}
          </div>
        </div>

        {error && <div className="lab-error">{error}</div>}

        {/* OVERVIEW CARDS */}
        <section className="lab-dashboard">
          <div className="section-heading">
            <div>
              <div className="section-label">OVERVIEW</div>
              <h2>Run Overview</h2>
            </div>

            <span className="dashboard-status">
              {selectedRunId ? `Selected Run #${selectedRunId}` : "No run selected"}
            </span>
          </div>

          <div className="dashboard-grid">
            <div className="dashboard-card">
              <span className="dashboard-card-label">LATEST RUN</span>
              <div className="dashboard-value">
                {latestRun ? `#${latestRun.id}` : "—"}
              </div>
              <p>{latestRun ? latestRun.status : "No evaluation run yet"}</p>
            </div>

            <div className="dashboard-card">
              <span className="dashboard-card-label">DOCUMENTS</span>
              <div className="dashboard-value">{documents.length}</div>
              <p>Indexed documents</p>
            </div>

            <div className="dashboard-card">
              <span className="dashboard-card-label">CHUNKS</span>
              <div className="dashboard-value">{totalChunks}</div>
              <p>Available chunks</p>
            </div>

            <div className="dashboard-card">
              <span className="dashboard-card-label">RETRIEVAL LATENCY</span>
              <div className="dashboard-value">
                {avgLatencyMs !== null ? `${avgLatencyMs.toFixed(1)} ms` : "—"}
              </div>
              <p>
                {selectedRunId ? `Avg for Run #${selectedRunId}` : "Select a run"}
              </p>
            </div>

            <div className="dashboard-card dashboard-card-highlight">
              <span className="dashboard-card-label">BEST METHOD</span>
              <div className="dashboard-value" style={{ textTransform: "capitalize" }}>
                {bestMethod ? bestMethod.strategy : "—"}
              </div>
              <p>
                {bestMethod
                  ? `${bestMethod.metricName}: ${bestMethod.value.toFixed(3)}`
                  : "Based on evaluation results"}
              </p>
            </div>
          </div>
        </section>

        {/* START EVALUATION FORM */}
        <section className="lab-section lab-run-form-card">
          <div className="section-label">NEW EXPERIMENT</div>
          <h2 className="lab-form-title">Run Evaluation</h2>

          <form className="lab-run-form" onSubmit={handleStartRun}>
            <div className="lab-field">
              <label>Dataset</label>
              <select
                value={formDatasetId}
                onChange={(e) => setFormDatasetId(e.target.value)}
                required
              >
                {datasets.length === 0 ? (
                  <option value="">No datasets available</option>
                ) : (
                  datasets.map((ds) => (
                    <option key={ds.id} value={ds.id}>
                      {ds.name} (v{ds.version})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="lab-field">
              <label>Strategy</label>
              <select
                value={strategy}
                onChange={(e) => setStrategy(e.target.value)}
              >
                <option value="semantic">Semantic</option>
                <option value="lexical">Lexical</option>
                <option value="hybrid">Hybrid</option>
              </select>
            </div>

            <div className="lab-field">
              <label>Lexical Engine</label>
              <select
                value={lexicalEngine}
                onChange={(e) => setLexicalEngine(e.target.value)}
              >
                <option value="bm25">BM25</option>
                <option value="postgres_fts">Postgres FTS</option>
              </select>
            </div>

            <div className="lab-field lab-field-small">
              <label>Top K</label>
              <input
                type="number"
                min="1"
                max="50"
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
              />
            </div>

            <label className="lab-checkbox">
              <input
                type="checkbox"
                checked={rerank}
                onChange={(e) => setRerank(e.target.checked)}
              />
              Rerank
            </label>

            <button
              type="submit"
              className="lab-primary-btn"
              disabled={startingRun || datasets.length === 0}
            >
              {startingRun ? "Starting..." : "Run Evaluation"}
            </button>
          </form>
        </section>

        {/* EVALUATION RUNS LIST */}
        <section className="lab-section">
          <div className="section-heading">
            <div>
              <div className="section-label">HISTORY</div>
              <h2>Evaluation Runs</h2>
            </div>

            <button
              className="lab-secondary-btn"
              onClick={handleCompare}
              disabled={compareIds.length !== 2 || comparing}
            >
              {comparing
                ? "Comparing..."
                : `Compare Selected (${compareIds.length}/2)`}
            </button>
          </div>

          {runs.length === 0 ? (
            <div className="context-empty">
              <h3>No evaluation runs yet</h3>
              <p>Use the form above to queue your first RAG evaluation run.</p>
            </div>
          ) : (
            <div className="lab-runs-table">
              <div className="lab-runs-header">
                <span>Compare</span>
                <span>Run</span>
                <span>Dataset</span>
                <span>Strategy</span>
                <span>Top K</span>
                <span>Status</span>
                <span>Key Metric</span>
              </div>

              {runs.map((run) => {
                const isSelected = run.id === selectedRunId;
                const isChecked = compareIds.includes(run.id);
                const recall = run.metric_results?.find(
                  (m) => m.metric_name === "recall_at_k"
                );
                const f1 = run.metric_results?.find(
                  (m) => m.metric_name === "token_f1"
                );

                return (
                  <div
                    key={run.id}
                    className={`lab-run-row ${isSelected ? "selected" : ""}`}
                    onClick={() => handleSelectRun(run.id)}
                  >
                    <span onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={isChecked}
                        disabled={run.status !== "completed"}
                        onChange={() => toggleCompareId(run.id)}
                        title={
                          run.status === "completed"
                            ? "Select to compare"
                            : "Only completed runs can be compared"
                        }
                      />
                    </span>
                    <span className="lab-run-id">#{run.id}</span>
                    <span>
                      {run.dataset?.name} v{run.dataset?.version}
                    </span>
                    <span style={{ textTransform: "capitalize" }}>
                      {run.configuration?.strategy}
                    </span>
                    <span>{run.configuration?.top_k}</span>
                    <span>
                      <span className={`run-badge badge-${run.status}`}>
                        {run.status}
                      </span>
                    </span>
                    <span className="lab-metric-pill">
                      {recall
                        ? `Recall@5: ${recall.value.toFixed(3)}`
                        : f1
                          ? `F1: ${f1.value.toFixed(3)}`
                          : "—"}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        {/* RUN COMPARISON TABLE */}
        {comparison && (
          <section className="lab-section">
            <div className="section-heading">
              <div>
                <div className="section-label">COMPARISON</div>
                <h2>
                  Run #{comparison.runs[0].run_id} vs Run #{comparison.runs[1].run_id}
                </h2>
              </div>
              <button
                className="lab-secondary-btn"
                onClick={() => setComparison(null)}
              >
                Clear
              </button>
            </div>

            <div className="lab-compare-table">
              <div className="lab-compare-header">
                <span>Metric</span>
                <span>Run #{comparison.runs[0].run_id}</span>
                <span>Run #{comparison.runs[1].run_id}</span>
                <span>Difference</span>
                <span>% Change</span>
                <span>Winner</span>
              </div>

              {comparison.analysis.map((row) => {
                const idA = comparison.runs[0].run_id;
                const idB = comparison.runs[1].run_id;
                const valA = row.values?.[idA];
                const valB = row.values?.[idB];

                return (
                  <div
                    key={`${row.metric_name}-${row.k ?? "none"}`}
                    className="lab-compare-row"
                  >
                    <span className="lab-metric-name">
                      {row.metric_name}
                      {row.k ? `@${row.k}` : ""}
                    </span>
                    <span>{valA !== undefined ? valA.toFixed(4) : "—"}</span>
                    <span>{valB !== undefined ? valB.toFixed(4) : "—"}</span>
                    <span>
                      {row.difference !== null && row.difference !== undefined
                        ? `${row.difference >= 0 ? "+" : ""}${row.difference.toFixed(4)}`
                        : "—"}
                    </span>
                    <span>
                      {row.percentage_difference !== null &&
                        row.percentage_difference !== undefined
                        ? `${row.percentage_difference >= 0 ? "+" : ""}${row.percentage_difference.toFixed(1)}%`
                        : "—"}
                    </span>
                    <span className="lab-winner-cell">
                      {row.winner === "tie"
                        ? "Tie"
                        : row.winner
                          ? `Run #${row.winner}`
                          : "—"}
                    </span>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {/* SELECTED RUN DETAILS & FAILURE DIAGNOSIS */}
        <section className="lab-section">
          <div className="section-heading">
            <div>
              <div className="section-label">INSPECTOR</div>
              <h2>Selected Run Details</h2>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
              {selectedRunDetail?.status === "completed" && (
                <button
                  className="lab-primary-btn"
                  onClick={handleGenerateInsights}
                  disabled={insightsLoading}
                >
                  {insightsLoading ? "Analyzing..." : "Generate AI Insights"}
                </button>
              )}
              <span className="context-count">
                {selectedRunDetail?.query_results?.length || 0} cases
              </span>
            </div>
          </div>

          {insights && (
            <div className="lab-insights-card">
              <span className="section-label">AI INSIGHTS</span>
              <div className="lab-insights-content">
                <ReactMarkdown>{insights}</ReactMarkdown>
              </div>
            </div>
          )}

          {detailLoading ? (
            <div className="context-empty">
              <p>Loading run details...</p>
            </div>
          ) : !selectedRunDetail ? (
            <div className="context-empty">
              <div className="context-icon">+</div>
              <h3>No run selected</h3>
              <p>
                Click any run in the Evaluation Runs list above to inspect
                retrieved passages, generated answers, and failure diagnoses.
              </p>
            </div>
          ) : (
            <div className="lab-cases-list">
              {selectedRunDetail.query_results.map((qr) => (
                <div key={qr.id} className="lab-case-card">
                  <div className="lab-case-header">
                    <div>
                      <span className="section-label">
                        CASE #{qr.evaluation_case} •{" "}
                        {qr.retrieval_latency_ms
                          ? `${qr.retrieval_latency_ms.toFixed(1)} ms`
                          : "—"}
                      </span>
                      <h3>{qr.question}</h3>
                    </div>

                    {qr.failure_diagnosis && (
                      <span
                        className={`diagnosis-badge diag-${qr.failure_diagnosis.failure_type}`}
                      >
                        {qr.failure_diagnosis.failure_type.replaceAll("_", " ")}
                      </span>
                    )}
                  </div>

                  {qr.failure_diagnosis && (
                    <p className="lab-diagnosis-reason">
                      <strong>Diagnosis ({qr.failure_diagnosis.severity}):</strong>{" "}
                      {qr.failure_diagnosis.reason}
                    </p>
                  )}

                  {qr.generated_answer && (
                    <div className="lab-answer-box">
                      <span className="section-label">GENERATED ANSWER</span>
                      <p>{qr.generated_answer}</p>
                    </div>
                  )}

                  {qr.retrieved_passages?.length > 0 && (
                    <div className="lab-passages-list">
                      <span className="section-label">
                        RETRIEVED PASSAGES ({qr.retrieved_passages.length})
                      </span>
                      {qr.retrieved_passages.map((p) => (
                        <div key={`${qr.id}-${p.rank}`} className="lab-passage-item">
                          <div className="lab-passage-meta">
                            <span>Rank #{p.rank}</span>
                            <span>
                              Score:{" "}
                              {typeof p.score === "number"
                                ? p.score.toFixed(4)
                                : "—"}
                            </span>
                          </div>
                          <p>{p.chunk_text}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default Lab;