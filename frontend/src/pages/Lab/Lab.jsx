
import { useEffect, useState } from "react";
import "./Lab.css";

import Navbar from "../../components/Navbar/Navbar";
import { authenticatedFetch } from "../../utils/api";

const labTabs = [
  { id: "overview", label: "Overview" },
  { id: "test", label: "Test Lab" },
  { id: "dataset", label: "Dataset Evaluation" },
  { id: "experiments", label: "Experiments" },
  { id: "insights", label: "AI Insights" },
];

function Lab() {
  const [activeTab, setActiveTab] = useState("overview");
  const [runs, setRuns] = useState([]);
  const [datasets, setDatasets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [testQuestion, setTestQuestion] = useState("");
  const [topK, setTopK] = useState(5);
  const [testResults, setTestResults] = useState(null);
  const [testLoading, setTestLoading] = useState(false);
  const [testError, setTestError] = useState("");
  const [expandedMethods, setExpandedMethods] = useState([]);
  const [selectedDataset, setSelectedDataset] = useState("");
  const [datasetStrategy, setDatasetStrategy] = useState("semantic");
  const [datasetTopK, setDatasetTopK] = useState(5);
  const [datasetRerank, setDatasetRerank] = useState(false);
  const [datasetLoading, setDatasetLoading] = useState(false);
  const [datasetError, setDatasetError] = useState("");
  const [datasetRun, setDatasetRun] = useState(null);
  const [selectedRuns, setSelectedRuns] = useState([]);
  const [comparisonResults, setComparisonResults] = useState(null);
  const [comparisonLoading, setComparisonLoading] = useState(false);
  const [comparisonError, setComparisonError] = useState("");
  const [experimentSearch, setExperimentSearch] = useState("");
  const [selectedInsightRuns, setSelectedInsightRuns] = useState([]);
  const [insights, setInsights] = useState(null);
  const [insightsLoading, setInsightsLoading] = useState(false);
  const [insightsError, setInsightsError] = useState("");
  const [datasetLexicalEngine, setDatasetLexicalEngine] = useState("bm25");
  const [calibrationResults, setCalibrationResults] = useState(null);
  const [calibrationLoading, setCalibrationLoading] = useState(false);
  const [calibrationError, setCalibrationError] = useState("");

  useEffect(() => {
    const fetchLabData = async () => {
      try {
        setLoading(true);
        setError("");

        const [runsResponse, datasetsResponse] = await Promise.all([
          authenticatedFetch("/evaluation-runs/"),
          authenticatedFetch("/datasets/"),
        ]);

        if (!runsResponse.ok) {
          throw new Error("Unable to load evaluation runs.");
        }

        if (!datasetsResponse.ok) {
          throw new Error("Unable to load datasets.");
        }

        const [runsData, datasetsData] = await Promise.all([
          runsResponse.json(),
          datasetsResponse.json(),
        ]);

        setRuns(Array.isArray(runsData) ? runsData : []);
        setDatasets(Array.isArray(datasetsData) ? datasetsData : []);
      } catch (err) {
        setError(err.message || "Something went wrong.");
      } finally {
        setLoading(false);
      }
    };

    fetchLabData();
  }, []);

  useEffect(() => {
    const hasActiveRun = runs.some(
      (run) => run.status === "pending" || run.status === "running"
    );
    if (!hasActiveRun) return;

    const interval = setInterval(async () => {
      const runsResponse = await authenticatedFetch("/evaluation-runs/");
      if (runsResponse.ok) {
        const runsData = await runsResponse.json();
        setRuns(Array.isArray(runsData) ? runsData : []);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [runs]);

  const completedRuns = runs.filter(
    (run) => run.status === "completed"
  );

  const failedRuns = runs.filter(
    (run) => run.status === "failed"
  );

  const latestRun = runs.length > 0 ? runs[0] : null;

  const getStatusClass = (status) => {
    switch (status) {
      case "completed":
        return "lab-status-completed";
      case "failed":
        return "lab-status-failed";
      case "running":
        return "lab-status-running";
      default:
        return "lab-status-pending";
    }
  };


  const handleRunTest = async () => {
    if (!testQuestion.trim()) {
      setTestError("Please enter a question.");
      return;
    }

    try {
      setTestLoading(true);
      setTestError("");
      setTestResults(null);
      setExpandedMethods([]);

      const response = await authenticatedFetch("/test-lab/", {
        method: "POST",
        body: JSON.stringify({
          question: testQuestion.trim(),
          top_k: topK,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to execute Test Lab."
        );
      }

      setTestResults(data);
    } catch (err) {
      setTestError(err.message || "Test execution failed.");
    } finally {
      setTestLoading(false);
    }
  };


  const handleRunDatasetEvaluation = async () => {
    if (!selectedDataset) {
      setDatasetError("Please select a dataset.");
      return;
    }

    try {
      setDatasetLoading(true);
      setDatasetError("");
      setDatasetRun(null);

      const runResponse = await authenticatedFetch("/evaluation-runs/", {
        method: "POST",
        body: JSON.stringify({
          dataset_id: Number(selectedDataset),
          configuration: {
            strategy: datasetStrategy,
            top_k: Number(datasetTopK),
            chunk_size: 500,
            chunk_overlap: 50,
            retrieval_params: {
              rerank: datasetRerank,
              lexical_engine: datasetLexicalEngine,
            },
          },
        }),
      });

      const runData = await runResponse.json();

      if (!runResponse.ok) {
        throw new Error(runData.detail || JSON.stringify(runData));
      }

      setDatasetRun(runData);
      setRuns((prev) => [runData, ...prev]);
    } catch (err) {
      setDatasetError(err.message || "Dataset evaluation failed.");
    } finally {
      setDatasetLoading(false);
    }
  };

  const handleRunCalibration = async () => {
    if (!selectedDataset) {
      setCalibrationError("Please select a dataset.");
      return;
    }

    try {
      setCalibrationLoading(true);
      setCalibrationError("");
      setCalibrationResults(null);

      const response = await authenticatedFetch("/calibration/", {
        method: "POST",
        body: JSON.stringify({
          dataset_id: Number(selectedDataset),
          top_k: Number(datasetTopK),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Calibration failed.");
      }

      setCalibrationResults(data);
    } catch (err) {
      setCalibrationError(
        err.message || "Unable to run calibration."
      );
    } finally {
      setCalibrationLoading(false);
    }
  };


  const toggleMethod = (method) => {
    setExpandedMethods((previous) =>
      previous.includes(method)
        ? previous.filter((item) => item !== method)
        : [...previous, method]
    );
  };

  const formatMetric = (value) => {
    if (value === null || value === undefined) return "N/A";
    return `${(value * 100).toFixed(1)}%`;
  };
  const toggleRunSelection = (runId) => {
    setSelectedRuns((previous) => {
      const updated = previous.includes(runId)
        ? previous.filter((id) => id !== runId)
        : [...previous, runId];

      return updated;
    });

    setComparisonResults(null);
    setComparisonError("");
  };
  const handleCompareRuns = async () => {
    if (selectedRuns.length < 2) {
      setComparisonError("Select at least two completed runs.");
      return;
    }

    try {
      setComparisonLoading(true);
      setComparisonError("");
      setComparisonResults(null);

      const response = await authenticatedFetch(
        "/evaluation-runs/compare/",
        {
          method: "POST",
          body: JSON.stringify({
            run_ids: selectedRuns,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to compare evaluation runs."
        );
      }

      setComparisonResults(data);
    } catch (err) {
      setComparisonError(
        err.message || "Comparison failed."
      );
    } finally {
      setComparisonLoading(false);
    }
  };


  const renderOverview = () => (
    <>
      {/* Welcome */}
      <section className="lab-welcome">
        <div>
          <p className="lab-eyebrow">RAG ENGINEERING WORKSPACE</p>
          <h1>RAG Performance Lab</h1>
          <p>
            Experiment, evaluate and understand how your RAG system performs.
          </p>
        </div>

        <div className="lab-engine-status">
          <span className="lab-status-dot" />
          {loading ? "Loading data" : error ? "Connection issue" : "Engine ready"}
        </div>
      </section>

      {/* Summary cards */}
      <section className="lab-summary-grid">
        <div className="lab-summary-card">
          <div className="lab-card-top">
            <span>TOTAL EVALUATIONS</span>
            <span className="lab-card-icon">↗</span>
          </div>
          <h2>{loading ? "—" : runs.length}</h2>
          <p>All evaluation runs</p>
        </div>

        <div className="lab-summary-card lab-summary-highlight">
          <div className="lab-card-top">
            <span>COMPLETED RUNS</span>
            <span className="lab-card-icon">↗</span>
          </div>
          <h2>{loading ? "—" : completedRuns.length}</h2>
          <p>Successfully evaluated</p>
        </div>

        <div className="lab-summary-card">
          <div className="lab-card-top">
            <span>DATASETS</span>
            <span className="lab-card-icon">↗</span>
          </div>
          <h2>{loading ? "—" : datasets.length}</h2>
          <p>Available evaluation datasets</p>
        </div>

        <div className="lab-summary-card">
          <div className="lab-card-top">
            <span>FAILED RUNS</span>
            <span className="lab-card-icon">↗</span>
          </div>
          <h2>{loading ? "—" : failedRuns.length}</h2>
          <p>Require investigation</p>
        </div>
      </section>

      {error && (
        <div className="lab-error">
          <span>!</span>
          {error}
        </div>
      )}

      {/* Main dashboard */}
      <section className="lab-overview-grid">
        {/* Recent runs */}
        <div className="lab-panel lab-recent-panel">
          <div className="lab-panel-header">
            <div>
              <span className="lab-section-label">ACTIVITY</span>
              <h2>Recent Experiments</h2>
            </div>

            <button
              className="lab-text-button"
              onClick={() => setActiveTab("experiments")}
            >
              View all ↗
            </button>
          </div>

          {loading ? (
            <div className="lab-empty-state">Loading experiments...</div>
          ) : runs.length === 0 ? (
            <div className="lab-empty-state">
              <span className="lab-empty-icon">+</span>
              <h3>No experiments yet</h3>
              <p>Create your first evaluation to see results here.</p>
              <button
                className="lab-primary-button"
                onClick={() => setActiveTab("test")}
              >
                Start testing
              </button>
            </div>
          ) : (
            <div className="lab-run-list">
              {runs.slice(0, 5).map((run) => (
                <div className="lab-run-row" key={run.id}>
                  <div className="lab-run-info">
                    <span className="lab-run-symbol">R</span>
                    <div>
                      <h3>Evaluation #{run.id}</h3>
                      <p>
                        {run.configuration?.strategy || "Unknown strategy"}
                        {" · "}
                        {run.dataset?.name ||
                          `Dataset #${run.dataset?.id ?? "—"}`}
                      </p>
                    </div>
                  </div>

                  <span className={`lab-run-status ${getStatusClass(run.status)}`}>
                    {run.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Latest run */}
        <div className="lab-panel lab-latest-panel">
          <div className="lab-panel-header">
            <div>
              <span className="lab-section-label">LATEST ACTIVITY</span>
              <h2>Latest Evaluation</h2>
            </div>
            <span className="lab-card-icon">↗</span>
          </div>

          {loading ? (
            <div className="lab-empty-state">Loading...</div>
          ) : latestRun ? (
            <div className="lab-latest-content">
              <span className="lab-latest-number">
                #{latestRun.id}
              </span>

              <span className={`lab-run-status ${getStatusClass(latestRun.status)}`}>
                {latestRun.status}
              </span>

              <div className="lab-latest-divider" />

              <div className="lab-detail-line">
                <span>Strategy</span>
                <strong>
                  {latestRun.configuration?.strategy || "—"}
                </strong>
              </div>

              <div className="lab-detail-line">
                <span>Dataset</span>
                <strong>{latestRun.dataset?.name || "—"}</strong>
              </div>

              <div className="lab-detail-line">
                <span>Metrics generated</span>
                <strong>{latestRun.metric_results?.length ?? 0}</strong>
              </div>

              <button
                className="lab-secondary-button"
                onClick={() => setActiveTab("experiments")}
              >
                Explore experiments ↗
              </button>
            </div>
          ) : (
            <div className="lab-empty-state">
              No evaluation has been executed yet.
            </div>
          )}
        </div>

        {/* Datasets */}
        <div className="lab-panel lab-dataset-panel">
          <div className="lab-panel-header">
            <div>
              <span className="lab-section-label">BENCHMARKS</span>
              <h2>Evaluation Datasets</h2>
            </div>
            <span className="lab-card-icon">↗</span>
          </div>

          {loading ? (
            <div className="lab-empty-state">Loading datasets...</div>
          ) : datasets.length === 0 ? (
            <div className="lab-empty-state">No datasets available.</div>
          ) : (
            <div className="lab-dataset-list">
              {datasets.slice(0, 4).map((dataset) => (
                <div className="lab-dataset-row" key={dataset.id}>
                  <div>
                    <h3>{dataset.name}</h3>
                    <p>Version {dataset.version}</p>
                  </div>
                  <span>↗</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Quick actions */}
        <div className="lab-panel lab-actions-panel">
          <div className="lab-panel-header">
            <div>
              <span className="lab-section-label">WORKSPACE</span>
              <h2>Quick Actions</h2>
            </div>
          </div>

          <button
            className="lab-action-button"
            onClick={() => setActiveTab("test")}
          >
            <span className="lab-action-icon">+</span>
            <span>
              <strong>Test a question</strong>
              <small>Compare answers across RAG methods</small>
            </span>
            <span className="lab-action-arrow">↗</span>
          </button>

          <button
            className="lab-action-button"
            onClick={() => setActiveTab("dataset")}
          >
            <span className="lab-action-icon">▤</span>
            <span>
              <strong>Evaluate a dataset</strong>
              <small>Measure performance across test cases</small>
            </span>
            <span className="lab-action-arrow">↗</span>
          </button>

          <button
            className="lab-action-button"
            onClick={() => setActiveTab("experiments")}
          >
            <span className="lab-action-icon">⇄</span>
            <span>
              <strong>Explore experiments</strong>
              <small>Inspect previous evaluation results</small>
            </span>
            <span className="lab-action-arrow">↗</span>
          </button>
        </div>
      </section>
    </>
  );


  const renderTestLab = () => {
    const metricLabels = {
      answer_relevance: "Answer Relevance",
      answer_correctness: "Answer Correctness",
      exact_match: "Exact Match",
      token_f1: "Token F1",
      context_support: "Context Support",
      retrieval: "Retrieval Metrics",
    };

    return (
      <section className="lab-test-workspace">

        <div className="lab-welcome">
          <div>
            <p className="lab-eyebrow">RAG ENGINEERING WORKSPACE</p>
            <h1>Test Lab</h1>
            <p>
              Compare retrieval strategies and evaluate
              their generated answers.
            </p>
          </div>

          <div className="lab-engine-status">
            <span className="lab-status-dot" />
            {testLoading ? "Running experiments" : "Engine ready"}
          </div>
        </div>

        {/* Question input */}
        <div className="lab-panel lab-test-input-panel">

          <div className="lab-panel-header">
            <div>
              <span className="lab-section-label">TEST QUERY</span>
              <h2>Ask a question</h2>
            </div>
          </div>

          <textarea
            className="lab-test-textarea"
            placeholder="Enter your question here..."
            value={testQuestion}
            onChange={(e) => setTestQuestion(e.target.value)}
            disabled={testLoading}
          />

          <div className="lab-test-controls">

            <div className="lab-test-topk">
              <label htmlFor="lab-top-k">Top K</label>

              <select
                id="lab-top-k"
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                disabled={testLoading}
              >
                {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>

            <button
              className="lab-primary-button"
              onClick={handleRunTest}
              disabled={testLoading || !testQuestion.trim()}
            >
              {testLoading ? "Running tests..." : "Run comparison"}
              {!testLoading && <span> ↗</span>}
            </button>

          </div>

          {testError && (
            <div className="lab-error">
              <span>!</span>
              {testError}
            </div>
          )}

        </div>

        {/* Loading state */}
        {testLoading && (
          <div className="lab-test-loading">
            <div className="lab-test-loader" />
            <h3>Testing retrieval methods</h3>
            <p>
              Running four retrieval pipelines and generating
              their answers. This may take a little while.
            </p>
          </div>
        )}

        {/* Results */}
        {testResults && !testLoading && (
          <>
            <div className="lab-test-results-heading">
              <div>
                <span className="lab-section-label">COMPARISON RESULTS</span>
                <h2>Method performance</h2>
                <p>{testResults.question}</p>
              </div>

              <span className="lab-test-count">
                {testResults.results.length} methods tested
              </span>
            </div>

            <div className="lab-test-results-grid">

              {testResults.results.map((result, index) => {
                const isExpanded = expandedMethods.includes(result.method);

                return (
                  <article
                    className="lab-panel lab-method-card"
                    key={result.method}
                  >

                    <div className="lab-method-header">
                      <div className="lab-method-number">
                        0{index + 1}
                      </div>

                      <div>
                        <span className="lab-section-label">
                          RETRIEVAL METHOD
                        </span>
                        <h3>{result.method}</h3>
                      </div>
                    </div>

                    <div className="lab-method-answer">
                      <span className="lab-section-label">
                        GENERATED ANSWER
                      </span>

                      <p>{result.answer || "No answer generated."}</p>
                    </div>

                    <div className="lab-method-timings">

                      <div>
                        <span>Retrieval</span>
                        <strong>
                          {result.retrieval_latency_ms} ms
                        </strong>
                      </div>

                      <div>
                        <span>Generation</span>
                        <strong>
                          {(result.generation_latency_ms / 1000).toFixed(2)} s
                        </strong>
                      </div>

                      <div>
                        <span>Retrieved chunks</span>
                        <strong>{result.retrieved_count}</strong>
                      </div>

                    </div>

                    <div className="lab-method-metrics">
                      <span className="lab-section-label">
                        ANSWER METRICS
                      </span>

                      <div className="lab-metric-grid">
                        {Object.entries(result.metrics || {}).map(
                          ([key, value]) => {
                            if (key === "retrieval") return null;

                            return (
                              <div className="lab-metric-item" key={key}>
                                <span>
                                  {metricLabels[key] || key}
                                </span>

                                <strong>{formatMetric(value)}</strong>
                              </div>
                            );
                          }
                        )}
                      </div>

                      {result.metrics?.retrieval && (
                        <div className="lab-retrieval-metrics">
                          <span className="lab-section-label">
                            RETRIEVAL METRICS
                          </span>

                          <div className="lab-metric-grid">
                            {Object.entries(result.metrics.retrieval).map(
                              ([key, value]) => (
                                <div className="lab-metric-item" key={key}>
                                  <span>{key.replaceAll("_", " ")}</span>
                                  <strong>{formatMetric(value)}</strong>
                                </div>
                              )
                            )}
                          </div>
                        </div>
                      )}
                    </div>

                    <button
                      className="lab-text-button lab-passage-toggle"
                      onClick={() => toggleMethod(result.method)}
                    >
                      {isExpanded
                        ? "Hide retrieved passages ↑"
                        : `View ${result.passages.length} retrieved passages ↓`}
                    </button>

                    {isExpanded && (
                      <div className="lab-passages-list">
                        {result.passages.map((passage) => (
                          <div
                            className="lab-passage-card"
                            key={passage.chunk_id}
                          >
                            <div className="lab-passage-header">
                              <strong>Passage #{passage.rank}</strong>
                              <span>Score: {passage.score}</span>
                            </div>

                            <p>{passage.document}</p>
                            <div>{passage.text}</div>
                          </div>
                        ))}
                      </div>
                    )}

                  </article>
                );
              })}

            </div>

            <div className="lab-test-disclaimer">
              <strong>Metric interpretation</strong>
              <p>
                Embedding similarity and token overlap are evaluation
                proxies, not proof of factual correctness. Custom
                questions without reference answers cannot produce
                reference-based accuracy metrics.
              </p>
            </div>
          </>
        )}

      </section>
    );
  };

  const renderDatasetEvaluation = () => {
    const selectedDatasetInfo = datasets.find(
      (dataset) => String(dataset.id) === String(selectedDataset)
    );

    const metrics = datasetRun?.metric_results || [];
    const queryResults = datasetRun?.query_results || [];

    return (
      <section className="lab-test-workspace">
        <div className="lab-welcome">
          <span className="lab-eyebrow">EVALUATION ENGINE</span>
          <h1>Dataset Evaluation</h1>
          <p>
            Evaluate a retrieval configuration across an entire
            dataset and inspect the results.
          </p>
        </div>

        <div className="lab-test-input-panel">
          <div className="lab-panel-header">
            <h3>Evaluation Configuration</h3>
            <span className="lab-section-label">
              Configure your experiment
            </span>
          </div>

          <div className="lab-form-group">
            <label htmlFor="evaluation-dataset">
              Select Dataset
            </label>

            <select
              id="evaluation-dataset"
              className="lab-select"
              value={selectedDataset}
              onChange={(e) => {
                setSelectedDataset(e.target.value);
                setDatasetRun(null);
              }}
            >
              <option value="">Choose a dataset</option>

              {datasets.map((dataset) => (
                <option key={dataset.id} value={dataset.id}>
                  {dataset.name}
                </option>
              ))}
            </select>

            {selectedDatasetInfo && (
              <p className="lab-field-hint">
                Selected: {selectedDatasetInfo.name}
              </p>
            )}
          </div>

          <div className="lab-form-group">
            <label htmlFor="evaluation-strategy">
              Retrieval Strategy
            </label>

            <select
              id="evaluation-strategy"
              className="lab-select"
              value={datasetStrategy}
              onChange={(e) => {
                setDatasetStrategy(e.target.value);
                setDatasetRun(null);
              }}
            >
              <option value="semantic">Semantic Retrieval</option>
              <option value="lexical">Lexical Retrieval</option>
              <option value="hybrid">Hybrid Retrieval</option>
            </select>
          </div>

          <div className="lab-test-controls">
            <div className="lab-test-topk">
              <label htmlFor="evaluation-topk">Top K</label>
              <select
                id="evaluation-topk"
                className="lab-select"
                value={datasetTopK}
                onChange={(e) => {
                  setDatasetTopK(Number(e.target.value));
                  setDatasetRun(null);
                }}
              >
                {[3, 5, 8, 10, 15, 20].map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>
            {(datasetStrategy === "lexical" ||
              datasetStrategy === "hybrid") && (
              <div className="lab-test-topk">
                <label htmlFor="evaluation-lexical-engine">
                  Lexical Engine
                </label>
                <select
                  id="evaluation-lexical-engine"
                  className="lab-select"
                  value={datasetLexicalEngine}
                  onChange={(e) => {
                    setDatasetLexicalEngine(e.target.value);
                    setDatasetRun(null);
                  }}
                >
                  <option value="bm25">BM25</option>
                  <option value="postgres_fts">Postgres FTS</option>
                </select>
              </div>
            )}

            <label className="lab-checkbox-label">
              <input
                type="checkbox"
                checked={datasetRerank}
                onChange={(e) => {
                  setDatasetRerank(e.target.checked);
                  setDatasetRun(null);
                }}
              />
              Enable reranking
            </label>
          </div>

          {datasetError && (
            <div className="lab-error">{datasetError}</div>
          )}

          <button
            className="lab-primary-button"
            onClick={handleRunDatasetEvaluation}
            disabled={datasetLoading || !selectedDataset}
          >
            {datasetLoading
              ? "Running Evaluation..."
              : "Run Dataset Evaluation"}
          </button>
          <div className="lab-calibration-action">
  <div>
    <span className="lab-section-label">
      RELIABILITY ENGINE
    </span>
    <h3>Multi-Strategy Calibration</h3>
    <p>
      Evaluate all four retrieval methods against labelled
      evaluation cases to study answer and abstention reliability.
    </p>
  </div>

  <button
    className="lab-primary-button"
    onClick={handleRunCalibration}
    disabled={!selectedDataset || calibrationLoading}
  >
    {calibrationLoading
      ? "Running Calibration..."
      : "Run Reliability Calibration"}
  </button>
</div>

{calibrationError && (
  <div className="lab-error">
    {calibrationError}
  </div>
)}
{calibrationLoading && (
  <div className="lab-test-loading">
    <div className="lab-test-loader" />
    <h3>Calibrating reliability indicators</h3>
    <p>
      Running four retrieval strategies across the selected
      evaluation dataset. This may take some time.
    </p>
  </div>
)}

{calibrationResults && !calibrationLoading && (
  <section className="lab-panel lab-calibration-results">
    <div className="lab-panel-header">
      <div>
        <span className="lab-section-label">
          RELIABILITY CALIBRATION
        </span>
        <h2>{calibrationResults.dataset_name}</h2>
        <p>
          {calibrationResults.total_evaluation_cases} cases evaluated
        </p>
      </div>
    </div>

    <div className="lab-test-results-grid">
      {Object.entries(calibrationResults.methods || {}).map(
        ([method, result]) => {
          const performance = result.decision_performance;
          const metrics = result.average_metrics;

          return (
            <article className="lab-panel lab-method-card" key={method}>
              <h3>{method}</h3>

              <div className="lab-metric-grid">
                <div className="lab-metric-item">
                  <span>Decision Accuracy</span>
                  <strong>
                    {formatMetric(performance.decision_accuracy)}
                  </strong>
                </div>

                <div className="lab-metric-item">
                  <span>False Answers</span>
                  <strong>{performance.false_answers}</strong>
                </div>

                <div className="lab-metric-item">
                  <span>False Abstentions</span>
                  <strong>{performance.false_abstentions}</strong>
                </div>

                <div className="lab-metric-item">
                  <span>Correct Abstentions</span>
                  <strong>{performance.correct_abstentions}</strong>
                </div>

                <div className="lab-metric-item">
                  <span>Abstention Precision</span>
                  <strong>
                    {formatMetric(performance.abstention_precision)}
                  </strong>
                </div>

                <div className="lab-metric-item">
                  <span>Abstention Recall</span>
                  <strong>
                    {formatMetric(performance.abstention_recall)}
                  </strong>
                </div>

                {Object.entries(metrics || {}).map(([key, value]) => (
                  <div className="lab-metric-item" key={key}>
                    <span>{formatComparisonLabel(key)}</span>
                    <strong>{formatMetric(value)}</strong>
                  </div>
                ))}
              </div>
            </article>
          );
        }
      )}
    </div>

    <div className="lab-test-disclaimer">
      <strong>Calibration interpretation</strong>
      <p>
        These measurements evaluate behaviour against labelled
        examples. Similarity and token overlap are proxies, not
        proof of factual correctness. No reliability threshold
        or answer-selection decision has been established yet.
      </p>
    </div>
  </section>
)}
        </div>

        {datasetLoading && (
          <div className="lab-test-loading">
            <div className="lab-test-loader" />
            <p>Evaluating dataset. This may take a while.</p>
          </div>
        )}

        {datasetRun && (
          <div className="lab-test-results">
            <div className="lab-test-results-heading">
              <div>
                <span className="lab-eyebrow">EXECUTION RESULTS</span>
                <h2>Evaluation Summary</h2>
              </div>

              <span className={`lab-status ${getStatusClass(datasetRun.status)}`}>
                {datasetRun.status}
              </span>
            </div>

            <div className="lab-summary-grid">
              <div className="lab-panel">
                <span className="lab-section-label">Run ID</span>
                <h2>#{datasetRun.id}</h2>
              </div>

              <div className="lab-panel">
                <span className="lab-section-label">Questions Evaluated</span>
                <h2>{queryResults.length}</h2>
              </div>

              <div className="lab-panel">
                <span className="lab-section-label">Metrics Recorded</span>
                <h2>{metrics.length}</h2>
              </div>
            </div>

            {metrics.length > 0 && (
              <div className="lab-panel">
                <div className="lab-panel-header">
                  <h3>Evaluation Metrics</h3>
                </div>

                <div className="lab-metric-grid">
                  {metrics.map((metric, index) => (
                    <div className="lab-metric-item" key={metric.id || index}>
                      <span>
                        {metric.metric_name || metric.name || "Metric"}
                      </span>
                      <strong>
                        {metric.value ?? metric.score ?? "N/A"}
                      </strong>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {queryResults.length > 0 && (
              <div className="lab-panel">
                <div className="lab-panel-header">
                  <h3>Question Results</h3>
                  <span className="lab-section-label">
                    {queryResults.length} results
                  </span>
                </div>

                <div className="lab-query-results">
                  {queryResults.map((result, index) => (
                    <div className="lab-query-result" key={result.id || index}>
                      <h4>
                        Question {index + 1}
                      </h4>

                      <p>
                        {result.question ||
                          result.evaluation_case?.question ||
                          `Evaluation case ${result.evaluation_case}`}
                      </p>

                      <span>
                        Retrieved passages: {result.retrieved_count ?? 0}
                      </span>

                      {result.error && (
                        <p className="lab-error">{result.error}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    );
  };

  const formatComparisonLabel = (key) => {
    if (key === null || key === undefined || key === "") {
      return "—";
    }

    return String(key)
      .replaceAll("_", " ")
      .replace(/\b\w/g, (char) => char.toUpperCase());
  };
  const renderComparisonValue = (value) => {
    if (value === null || value === undefined) {
      return <span className="lab-comparison-na">N/A</span>;
    }

    if (typeof value === "boolean") {
      return value ? "Enabled" : "Disabled";
    }

    if (Array.isArray(value)) {
      if (value.length === 0) return "No data available";

      return (
        <div className="lab-comparison-nested-list">
          {value.map((item, index) => (
            <div className="lab-comparison-nested-item" key={index}>
              {renderComparisonValue(item)}
            </div>
          ))}
        </div>
      );
    }

    if (typeof value === "object") {
      return (
        <div className="lab-comparison-detail-grid">
          {Object.entries(value).map(([key, nestedValue]) => (
            <div className="lab-comparison-detail" key={key}>
              <span>{formatComparisonLabel(key)}</span>
              <strong>{renderComparisonValue(nestedValue)}</strong>
            </div>
          ))}
        </div>
      );
    }

    return String(value);
  };
  const getComparisonMetrics = (analysis) => {
    if (Array.isArray(analysis)) {
      return analysis;
    }

    if (Array.isArray(analysis?.metrics)) {
      return analysis.metrics;
    }

    if (analysis && typeof analysis === "object") {
      return Object.values(analysis).filter(
        (item) =>
          item &&
          typeof item === "object" &&
          !Array.isArray(item) &&
          ("metric_name" in item || "values" in item)
      );
    }

    return [];
  };

  const formatComparisonNumber = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
      return String(value);
    }

    return Number.isInteger(number)
      ? String(number)
      : number.toFixed(3);
  };

  const formatMetricName = (name) => {
    const labels = {
      recall_at_k: "Recall@K",
      precision_at_k: "Precision@K",
      hit_rate_at_k: "Hit Rate@K",
      mrr: "Mean Reciprocal Rank",
      ndcg_at_k: "nDCG@K",
    };

    return labels[name] || formatComparisonLabel(name);
  };

  const renderExperiments = () => (
    <section className="lab-experiments-workspace">
      <div className="lab-welcome">
        <div>
          <p className="lab-eyebrow">RAG ENGINEERING WORKSPACE</p>
          <h1>Experiments</h1>
          <p>
            Compare evaluation runs and understand how different
            retrieval configurations affect RAG performance.
          </p>
        </div>

        <div className="lab-engine-status">
          <span className="lab-status-dot" />
          Experiment analysis
        </div>
      </div>

      <div className="lab-panel lab-experiment-selection">
        <div className="lab-panel-header">
          <div>
            <span className="lab-section-label">COMPARISON WORKSPACE</span>
            <h2>Select Evaluation Runs</h2>
          </div>

          <span className="lab-test-count">
            {selectedRuns.length} selected
          </span>
        </div>

        <p className="lab-experiment-description">
          Select at least two completed evaluation runs to compare
          their retrieval configurations and performance.
        </p>


        <div className="lab-experiment-toolbar">
          <div className="lab-experiment-search">
            <span className="lab-search-icon">⌕</span>
            <input
              type="text"
              placeholder="Search by run ID, dataset or strategy..."
              value={experimentSearch}
              onChange={(e) => setExperimentSearch(e.target.value)}
            />
            {experimentSearch && (
              <button
                type="button"
                onClick={() => setExperimentSearch("")}
              >
                Clear
              </button>
            )}
          </div>

          <span className="lab-experiment-total">
            {completedRuns.length} completed runs
          </span>
        </div>

        {loading ? (
          <div className="lab-empty-state">
            Loading evaluation runs...
          </div>
        ) : (
          <div className="lab-experiment-run-list">
            {completedRuns
              .filter((run) => {
                const searchText = [
                  run.id,
                  run.configuration?.strategy,
                  run.dataset?.name,
                  run.status,
                ]
                  .join(" ")
                  .toLowerCase();

                return searchText.includes(
                  experimentSearch.trim().toLowerCase()
                );
              })
              .map((run) => {
                const isSelected = selectedRuns.includes(run.id);

                return (
                  <label
                    className={`lab-experiment-run ${isSelected ? "selected" : ""
                      }`}
                    key={run.id}
                  >
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => toggleRunSelection(run.id)}
                    />

                    <div className="lab-experiment-run-info">
                      <div className="lab-experiment-run-title">
                        <h3>Run #{run.id}</h3>

                        <span className="lab-run-status lab-status-completed">
                          Completed
                        </span>
                      </div>

                      <p>
                        {run.configuration?.strategy || "Unknown strategy"}
                        <span className="lab-run-separator">·</span>
                        {run.dataset?.name ||
                          `Dataset #${run.dataset?.id ?? "—"}`}
                      </p>
                    </div>
                  </label>
                );
              })}

            {completedRuns.filter((run) => {
              return [
                run.id,
                run.configuration?.strategy,
                run.dataset?.name,
                run.status,
              ]
                .join(" ")
                .toLowerCase()
                .includes(experimentSearch.trim().toLowerCase());
            }).length === 0 && (
                <div className="lab-empty-state">
                  <h3>No matching evaluation runs</h3>
                  <p>Try another run ID, dataset or retrieval strategy.</p>
                </div>
              )}
          </div>
        )}


        <div className="lab-experiment-selection-footer">
          <span>
            {selectedRuns.length < 2
              ? "Select at least 2 runs to compare."
              : `${selectedRuns.length} evaluation runs selected.`}
          </span>

          <div className="lab-experiment-actions">
            <button
              type="button"
              className="lab-text-button"
              onClick={() => {
                setSelectedRuns([]);
                setComparisonResults(null);
                setComparisonError("");
              }}
              disabled={selectedRuns.length === 0 || comparisonLoading}
            >
              Clear selection
            </button>

            <button
              type="button"
              className="lab-primary-button"
              onClick={handleCompareRuns}
              disabled={selectedRuns.length < 2 || comparisonLoading}
            >
              {comparisonLoading ? "Comparing..." : "Compare Experiments"}
            </button>
          </div>
        </div>

        {comparisonError && (
          <div className="lab-error">
            <span>!</span>
            {comparisonError}
          </div>
        )}
        {comparisonLoading && (
          <div className="lab-panel lab-comparison-loading">
            Comparing evaluation runs...
          </div>
        )}

        {comparisonResults && (
          <section className="lab-comparison-dashboard">

            {/* Comparison heading */}
            <div className="lab-comparison-heading">
              <div>
                <span className="lab-section-label">
                  EXPERIMENT ANALYSIS
                </span>
                <h2>Comparison Overview</h2>
                <p>
                  Review the configurations and evaluation analysis
                  of your selected runs.
                </p>
              </div>

              <span className="lab-comparison-run-count">
                {comparisonResults.runs?.length || 0} runs compared
              </span>
            </div>

            {/* Summary */}
            <div className="lab-comparison-summary">
              <div className="lab-comparison-summary-card">
                <span>RUNS COMPARED</span>
                <h3>{comparisonResults.runs?.length || 0}</h3>
              </div>

              <div className="lab-comparison-summary-card">
                <span>DATASET</span>
                <h3>
                  {comparisonResults.runs?.[0]?.dataset?.name || "—"}
                </h3>
              </div>

              <div className="lab-comparison-summary-card">
                <span>COMPARISON STATUS</span>
                <h3>Completed</h3>
              </div>
            </div>

            {/* Configuration comparison */}
            <div className="lab-panel lab-comparison-config">
              <div className="lab-panel-header">
                <div>
                  <span className="lab-section-label">
                    CONFIGURATION
                  </span>
                  <h2>Side-by-side comparison</h2>
                </div>
              </div>

              <div
                className="lab-comparison-config-grid"
                style={{
                  gridTemplateColumns:
                    `repeat(${Math.max(comparisonResults.runs?.length || 1, 1)}, minmax(0, 1fr))`,
                }}
              >
                {comparisonResults.runs?.map((run) => (
                  <article className="lab-comparison-run-card" key={run.run_id}>
                    <div className="lab-comparison-run-card-header">
                      <div>
                        <span className="lab-section-label">EVALUATION RUN</span>
                        <h3>#{run.run_id}</h3>
                      </div>

                      <span className={`lab-run-status ${getStatusClass(run.status)}`}>
                        {run.status}
                      </span>
                    </div>

                    <div className="lab-comparison-config-details">
                      <div>
                        <span>Dataset</span>
                        <strong>{run.dataset?.name || "—"}</strong>
                      </div>

                      <div>
                        <span>Strategy</span>
                        <strong>{run.configuration?.strategy || "—"}</strong>
                      </div>

                      <div>
                        <span>Top K</span>
                        <strong>{run.configuration?.top_k ?? "—"}</strong>
                      </div>

                      <div>
                        <span>Chunk Size</span>
                        <strong>{run.configuration?.chunk_size ?? "—"}</strong>
                      </div>

                      <div>
                        <span>Chunk Overlap</span>
                        <strong>{run.configuration?.chunk_overlap ?? "—"}</strong>
                      </div>

                      <div>
                        <span>Embedding Model</span>
                        <strong>{run.configuration?.embedding_model || "—"}</strong>
                      </div>

                      <div>
                        <span>Reranking</span>
                        <strong>
                          {run.configuration?.retrieval_params?.rerank
                            ? "Enabled"
                            : "Disabled"}
                        </strong>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            </div>

            {/* Analysis */}
            <div className="lab-panel lab-comparison-analysis">
              <div className="lab-panel-header">
                <div>
                  <span className="lab-section-label">
                    PERFORMANCE INSIGHTS
                  </span>
                  <h2>Performance Comparison</h2>
                </div>

                <span className="lab-test-count">
                  {getComparisonMetrics(comparisonResults.analysis).length} metrics
                </span>
              </div>

              {getComparisonMetrics(comparisonResults.analysis).length > 0 ? (
                <div className="lab-comparison-table-wrapper">
                  <table className="lab-comparison-table">
                    <thead>
                      <tr>
                        <th>Metric</th>
                        <th>K</th>

                        {comparisonResults.runs?.map((run) => (
                          <th key={run.run_id}>
                            Run #{run.run_id}
                          </th>
                        ))}

                        <th>Difference</th>
                        <th>Change (%)</th>
                        <th>Winner</th>
                      </tr>
                    </thead>

                    <tbody>
                      {getComparisonMetrics(comparisonResults.analysis).map(
                        (metric, index) => (
                          <tr key={metric.metric_name || index}>
                            <td className="lab-comparison-metric-name">
                              {formatMetricName(metric.metric_name || "Metric")}
                              {metric.direction && (
                                <span>{metric.direction} is better</span>
                              )}
                            </td>

                            <td>{metric.k ?? "—"}</td>

                            {comparisonResults.runs?.map((run) => {
                              const value =
                                metric.values?.[String(run.run_id)];

                              return (
                                <td
                                  key={run.run_id}
                                  className="lab-comparison-value"
                                >
                                  {formatComparisonNumber(value)}
                                </td>
                              );
                            })}

                            <td>
                              <div className="lab-delta-cell">
                                <strong className="lab-delta-value">
                                  {formatComparisonNumber(metric.difference)}
                                </strong>

                                <div className="lab-delta-track">
                                  <div
                                    className="lab-delta-pattern"
                                    style={{
                                      width: `${metric.percentage_difference == null
                                        ? 0
                                        : Math.min(
                                          Math.abs(Number(metric.percentage_difference)),
                                          100
                                        )
                                        }%`,
                                    }}
                                  />
                                </div>
                              </div>
                            </td>

                            <td>
                              <span className="lab-delta-percentage">
                                {metric.percentage_difference == null
                                  ? "—"
                                  : `${formatComparisonNumber(
                                    metric.percentage_difference
                                  )}%`}
                              </span>
                            </td>

                            <td>
                              <span className="lab-comparison-winner">
                                {metric.winner === null || metric.winner === undefined
                                  ? "—"
                                  : String(metric.winner).toLowerCase() === "tie"
                                    ? "Tie"
                                    : formatComparisonLabel(metric.winner)}
                              </span>
                            </td>
                          </tr>
                        )
                      )}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="lab-empty-state">
                  <h3>No comparison metrics available</h3>
                  <p>
                    The comparison API did not return metric records
                    for these evaluation runs.
                  </p>
                </div>
              )}
            </div>

          </section>
        )}
      </div>
    </section>
  );
  const handleGenerateInsights = async () => {
    if (selectedInsightRuns.length === 0) {
      setInsightsError("Select at least one completed evaluation run.");
      return;
    }

    try {
      setInsightsLoading(true);
      setInsightsError("");
      setInsights(null);

      const response = await authenticatedFetch("/ai-insights/", {
        method: "POST",
        body: JSON.stringify({
          run_ids: selectedInsightRuns,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        console.error("AI Insights API Error:", data);
        throw new Error(data.error || data.detail || "Unable to generate AI insights.");
      }

      setInsights(data.insights);
    } catch (err) {
      setInsightsError(
        err.message || "AI Insights generation failed."
      );
    } finally {
      setInsightsLoading(false);
    }
  };


  const renderAIInsights = () => (
    <section className="ai-insights-workspace">
      <div className="ai-insights-heading">
        <div>
          <p className="lab-eyebrow">INTELLIGENCE & ANALYSIS</p>
          <h1>AI Insights</h1>
          <p>
            Understand evaluation performance, identify weaknesses,
            and discover opportunities to improve your RAG pipeline.
          </p>
        </div>

        <div className="ai-insights-indicator">
          <span className="lab-status-dot" />
          AI Analysis Engine
        </div>
      </div>

      <div className="ai-insights-layout">
        <div className="ai-insights-input">
          <div className="ai-insights-section-heading">
            <span className="lab-section-label">01 / INPUT</span>
            <h2>Choose evaluation runs</h2>
            <p>
              Select one run for performance analysis or multiple
              runs for comparative insights.
            </p>
          </div>

          <div className="ai-insights-run-list">
            {loading ? (
              <div className="lab-empty-state">
                Loading evaluation runs...
              </div>
            ) : completedRuns.length === 0 ? (
              <div className="lab-empty-state">
                No completed evaluation runs available.
              </div>
            ) : (
              completedRuns.map((run) => {
                const selected = selectedInsightRuns.includes(run.id);

                return (
                  <label
                    key={run.id}
                    className={`ai-insights-run ${selected ? "selected" : ""
                      }`}
                  >
                    <input
                      type="checkbox"
                      checked={selected}
                      onChange={() => {
                        setSelectedInsightRuns((previous) =>
                          previous.includes(run.id)
                            ? previous.filter((id) => id !== run.id)
                            : [...previous, run.id]
                        );

                        setInsights(null);
                        setInsightsError("");
                      }}
                    />

                    <span className="ai-insights-run-check">
                      {selected ? "✓" : ""}
                    </span>

                    <div className="ai-insights-run-details">
                      <strong>Run #{run.id}</strong>
                      <span>
                        {run.configuration?.strategy || "Unknown strategy"}
                        {" · "}
                        {run.dataset?.name ||
                          `Dataset #${run.dataset?.id ?? "—"}`}
                      </span>
                    </div>

                    <span className="ai-insights-run-status">
                      Completed
                    </span>
                  </label>
                );
              })
            )}
          </div>

          <div className="ai-insights-selection-footer">
            <span>{selectedInsightRuns.length} runs selected</span>

            <button
              type="button"
              className="lab-text-button"
              onClick={() => {
                setSelectedInsightRuns([]);
                setInsights(null);
                setInsightsError("");
              }}
              disabled={selectedInsightRuns.length === 0 || insightsLoading}
            >
              Clear selection
            </button>
          </div>

          {insightsError && (
            <div className="lab-error">
              <span>!</span>
              {insightsError}
            </div>
          )}

          <button
            className="lab-primary-button ai-insights-generate"
            onClick={handleGenerateInsights}
            disabled={
              selectedInsightRuns.length === 0 ||
              insightsLoading ||
              loading
            }
          >
            {insightsLoading
              ? "Analyzing evaluation data..."
              : "Generate AI Insights ↗"}
          </button>
        </div>

        <aside className="ai-insights-overview">
          <span className="lab-section-label">02 / ANALYSIS SCOPE</span>
          <h2>What AI will analyze</h2>
          <p>
            The report is generated from your saved evaluation
            results and diagnosis records.
          </p>

          <div className="ai-insights-scope-item">
            <span>01</span>
            <div>
              <strong>Performance Analysis</strong>
              <p>Interpretation of recorded evaluation metrics.</p>
            </div>
          </div>

          <div className="ai-insights-scope-item">
            <span>02</span>
            <div>
              <strong>Failure Analysis</strong>
              <p>Patterns and impact of diagnosed failures.</p>
            </div>
          </div>

          <div className="ai-insights-scope-item">
            <span>03</span>
            <div>
              <strong>Experiment Insights</strong>
              <p>Comparisons between selected evaluation runs.</p>
            </div>
          </div>

          <div className="ai-insights-scope-item">
            <span>04</span>
            <div>
              <strong>Recommendations</strong>
              <p>Evidence-based suggestions for improvement.</p>
            </div>
          </div>
        </aside>
      </div>

      {insightsLoading && (
        <div className="lab-panel ai-insights-loading">
          <div className="lab-test-loader" />
          <h3>Analyzing your RAG evaluation data</h3>
          <p>
            AI is interpreting metrics, identifying failure patterns
            and preparing recommendations.
          </p>
        </div>
      )}


      {insights && (
        <div className="ai-insights-report">
          <div className="ai-insights-report-header">
            <div>
              <span className="lab-section-label">GENERATED REPORT</span>
              <h2>Evaluation Insights</h2>
              <p>{insights.summary}</p>
            </div>
            <span className="ai-insights-report-status">Analysis complete</span>
          </div>

          <div className="ai-insights-report-grid">
            <section className="ai-insights-report-card">
              <span className="lab-section-label">01 / PERFORMANCE</span>
              <h3>Performance Analysis</h3>

              {insights.performance_analysis?.length ? (
                insights.performance_analysis.map((item, index) => (
                  <article key={index} className="ai-insights-report-item">
                    <h4>{item.title}</h4>
                    <p>{item.observation}</p>
                    <div className="ai-insights-interpretation">
                      <strong>Interpretation</strong>
                      <p>{item.interpretation}</p>
                    </div>
                  </article>
                ))
              ) : (
                <p className="ai-insights-empty">No performance analysis available.</p>
              )}
            </section>

            <section className="ai-insights-report-card">
              <span className="lab-section-label">02 / DIAGNOSIS</span>
              <h3>Failure Analysis</h3>

              {insights.failure_analysis?.length ? (
                insights.failure_analysis.map((item, index) => (
                  <article key={index} className="ai-insights-report-item">
                    <h4>{item.failure_type?.replaceAll("_", " ")}</h4>
                    <p>{item.observation}</p>
                    <div className="ai-insights-interpretation">
                      <strong>Impact</strong>
                      <p>{item.impact}</p>
                    </div>
                  </article>
                ))
              ) : (
                <p className="ai-insights-empty">No failure analysis available.</p>
              )}
            </section>

            <section className="ai-insights-report-card">
              <span className="lab-section-label">03 / COMPARISON</span>
              <h3>Experiment Insights</h3>

              {insights.experiment_insights?.length ? (
                insights.experiment_insights.map((item, index) => (
                  <article key={index} className="ai-insights-report-item">
                    <h4>{item.title}</h4>
                    <p>{item.observation}</p>
                    <div className="ai-insights-interpretation">
                      <strong>Interpretation</strong>
                      <p>{item.interpretation}</p>
                    </div>
                  </article>
                ))
              ) : (
                <p className="ai-insights-empty">
                  No experiment comparison insights available.
                </p>
              )}
            </section>

            <section className="ai-insights-report-card">
              <span className="lab-section-label">04 / NEXT STEPS</span>
              <h3>Recommendations</h3>

              {insights.recommendations?.length ? (
                insights.recommendations.map((item, index) => (
                  <article key={index} className="ai-insights-recommendation">
                    <div className="ai-insights-recommendation-heading">
                      <h4>{item.title}</h4>
                      <span className={`ai-insights-priority ${item.priority}`}>
                        {item.priority}
                      </span>
                    </div>
                    <p>{item.reason}</p>
                  </article>
                ))
              ) : (
                <p className="ai-insights-empty">No recommendations available.</p>
              )}
            </section>
          </div>
        </div>
      )}

    </section>
  );


  return (
    <div className="lab-container">
      <Navbar />

      <main className="lab-page">
        {/* Lab navigation */}
        <div className="lab-navigation">



          <div className="lab-navigation-pills">
            {labTabs.map((tab) => (
              <button
                key={tab.id}
                className={`lab-nav-pill ${activeTab === tab.id ? "active" : ""
                  }`}
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {activeTab === "overview" && renderOverview()}

        {activeTab === "test" && renderTestLab()}
        {activeTab === "dataset" && renderDatasetEvaluation()}
        {activeTab === "experiments" && renderExperiments()}
        {activeTab === "insights" && renderAIInsights()}


      </main>
    </div>
  );
}

export default Lab;