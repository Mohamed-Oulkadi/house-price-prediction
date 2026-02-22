import { useState, useEffect, useCallback } from "react";

const API = "/api";

// ── Shared field definitions ──────────────────────────────────────────────────
const BINARY_FIELDS = [
  "mainroad", "guestroom", "basement",
  "hotwaterheating", "airconditioning", "prefarea",
];

const EMPTY_HOUSE = {
  area: "", bedrooms: "", bathrooms: "", stories: "", parking: "",
  mainroad: "no", guestroom: "no", basement: "no",
  hotwaterheating: "no", airconditioning: "no", prefarea: "no",
  furnishingstatus: "unfurnished",
};

// ── Styles ────────────────────────────────────────────────────────────────────
const css = `
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:ital,wght@0,400;0,700;1,400&family=DM+Sans:wght@300;400;500&display=swap');

  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg:      #f0f4fa;
    --surface: #ffffff;
    --panel:   #f7f9fd;
    --border:  #dae2f0;
    --amber:   #1a6ef5;
    --amber2:  #0050d8;
    --teal:    #0284c7;
    --red:     #dc2626;
    --text:    #0f1c3a;
    --muted:   #6b7fa8;
    --mono:    'Space Mono', monospace;
    --sans:    'DM Sans', sans-serif;
  }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: var(--sans);
    min-height: 100vh;
  }

  /* ── Layout ── */
  .app {
    display: grid;
    grid-template-rows: auto 1fr;
    min-height: 100vh;
  }

  .header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 18px 32px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: sticky;
    top: 0;
    z-index: 100;
    box-shadow: 0 1px 12px rgba(26,110,245,.07);
  }

  .logo {
    font-family: var(--mono);
    font-size: 13px;
    letter-spacing: 3px;
    text-transform: uppercase;
    color: var(--amber);
  }
  .logo span { color: var(--muted); }

  .tabs {
    display: flex;
    gap: 2px;
    background: var(--bg);
    padding: 3px;
    border-radius: 6px;
    border: 1px solid var(--border);
  }
  .tab {
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    padding: 7px 16px;
    border-radius: 4px;
    border: none;
    cursor: pointer;
    background: transparent;
    color: var(--muted);
    transition: all .18s ease;
  }
  .tab:hover { color: var(--text); background: var(--border); }
  .tab.active { background: var(--amber); color: #fff; font-weight: 700; }

  .status-dot {
    width: 8px; height: 8px; border-radius: 50%;
    background: #16a34a;
    box-shadow: 0 0 8px #16a34a;
    animation: pulse 2s infinite;
    display: inline-block;
  }
  .status-dot.off { background: var(--muted); box-shadow: none; animation: none; }
  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50%       { opacity: .4; }
  }

  .content {
    max-width: 1100px;
    margin: 0 auto;
    padding: 32px 24px;
    width: 100%;
  }

  /* ── Cards ── */
  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 24px;
    margin-bottom: 20px;
    box-shadow: 0 2px 16px rgba(26,110,245,.06);
  }

  .card-title {
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 2.5px;
    text-transform: uppercase;
    color: var(--amber);
    margin-bottom: 20px;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .card-title::after {
    content: '';
    flex: 1;
    height: 1px;
    background: linear-gradient(to right, var(--border), transparent);
  }

  /* ── Stats grid ── */
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 16px;
  }
  .stat {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 14px;
    position: relative;
    overflow: hidden;
  }
  .stat::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg, var(--amber), var(--amber2));
    opacity: 0;
    transition: opacity .2s;
  }
  .stat:hover::before { opacity: 1; }

  .stat-label {
    font-family: var(--mono);
    font-size: 9px;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 8px;
  }
  .stat-value {
    font-family: var(--mono);
    font-size: 22px;
    font-weight: 700;
    color: var(--text);
    line-height: 1;
  }
  .stat-value.amber { color: var(--amber); }
  .stat-value.teal  { color: var(--teal); }

  /* ── Forms ── */
  .form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 14px;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .field label {
    font-family: var(--mono);
    font-size: 9px;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: var(--muted);
  }
  .field input, .field select {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font-family: var(--mono);
    font-size: 13px;
    padding: 9px 12px;
    outline: none;
    transition: border-color .15s;
    width: 100%;
    appearance: none;
  }
  .field input:focus, .field select:focus { border-color: var(--amber); }
  .field input::placeholder { color: var(--muted); }
  .field select option { background: var(--panel); }

  /* toggle buttons for yes/no */
  .toggle-group {
    display: flex;
    border: 1px solid var(--border);
    border-radius: 6px;
    overflow: hidden;
  }
  .toggle-btn {
    flex: 1;
    background: var(--surface);
    border: none;
    color: var(--muted);
    font-family: var(--mono);
    font-size: 11px;
    padding: 9px 0;
    cursor: pointer;
    transition: all .15s;
    letter-spacing: 1px;
  }
  .toggle-btn.active { background: var(--amber); color: #fff; font-weight: 700; }
  .toggle-btn:first-child { border-right: 1px solid var(--border); }

  /* ── Buttons ── */
  .btn {
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 2px;
    text-transform: uppercase;
    padding: 11px 24px;
    border-radius: 6px;
    border: none;
    cursor: pointer;
    transition: all .18s;
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .btn-primary {
    background: var(--amber);
    color: #fff;
    font-weight: 700;
  }
  .btn-primary:hover { background: var(--amber2); transform: translateY(-1px); }
  .btn-primary:active { transform: translateY(0); }
  .btn-primary:disabled { opacity: .45; cursor: not-allowed; transform: none; }

  .btn-ghost {
    background: transparent;
    color: var(--teal);
    border: 1px solid var(--teal);
  }
  .btn-ghost:hover { background: color-mix(in srgb, var(--teal) 12%, transparent); }
  .btn-ghost:disabled { opacity: .45; cursor: not-allowed; }

  .btn-danger {
    background: transparent;
    color: var(--red);
    border: 1px solid var(--red);
  }
  .btn-danger:hover { background: color-mix(in srgb, var(--red) 12%, transparent); }

  .form-actions {
    margin-top: 20px;
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
  }

  /* ── Result box ── */
  .result-box {
    margin-top: 16px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 3px solid var(--teal);
    border-radius: 0 8px 8px 0;
    padding: 16px 20px;
    font-family: var(--mono);
    font-size: 13px;
    animation: fadeIn .3s ease;
  }
  .result-box.error { border-left-color: var(--red); color: var(--red); }
  .result-box.success { border-left-color: var(--teal); }

  .price-display {
    font-size: 36px;
    font-weight: 700;
    color: var(--amber);
    letter-spacing: -1px;
    margin-top: 4px;
  }
  .price-label {
    font-size: 9px;
    letter-spacing: 3px;
    text-transform: uppercase;
    color: var(--muted);
  }

  /* ── Houses table ── */
  .table-wrap { overflow-x: auto; }
  table {
    width: 100%;
    border-collapse: collapse;
    font-family: var(--mono);
    font-size: 12px;
  }
  th {
    text-align: left;
    padding: 10px 12px;
    font-size: 9px;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: var(--muted);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }
  td {
    padding: 11px 12px;
    border-bottom: 1px solid color-mix(in srgb, var(--border) 50%, transparent);
    color: var(--text);
    white-space: nowrap;
  }
  tr:hover td { background: color-mix(in srgb, var(--amber) 4%, transparent); }
  td.price { color: var(--amber); font-weight: 700; }
  td.yes   { color: var(--teal); }
  td.no    { color: var(--muted); }

  .pagination {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 16px;
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
  }

  /* ── Empty / loading states ── */
  .empty {
    text-align: center;
    padding: 48px 0;
    font-family: var(--mono);
    font-size: 12px;
    color: var(--muted);
    letter-spacing: 1px;
  }
  .spinner {
    display: inline-block;
    width: 18px; height: 18px;
    border: 2px solid var(--border);
    border-top-color: var(--amber);
    border-radius: 50%;
    animation: spin .7s linear infinite;
    vertical-align: middle;
    margin-right: 8px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }

  /* ── Toast ── */
  .toasts {
    position: fixed;
    bottom: 24px;
    right: 24px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    z-index: 999;
  }
  .toast {
    background: var(--panel);
    border: 1px solid var(--border);
    border-left: 3px solid var(--teal);
    border-radius: 0 8px 8px 0;
    padding: 12px 18px;
    font-family: var(--mono);
    font-size: 12px;
    max-width: 320px;
    animation: slideIn .25s ease;
    box-shadow: 0 8px 32px rgba(26,110,245,.12);
  }
  .toast.error { border-left-color: var(--red); color: var(--red); }
  @keyframes slideIn {
    from { opacity: 0; transform: translateX(20px); }
    to   { opacity: 1; transform: none; }
  }
`;

// ── Tiny hook helpers ─────────────────────────────────────────────────────────
function useToasts() {
  const [toasts, setToasts] = useState([]);
  const add = useCallback((msg, type = "success") => {
    const id = Date.now();
    setToasts(t => [...t, { id, msg, type }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 3500);
  }, []);
  return { toasts, add };
}

// ── Field components ──────────────────────────────────────────────────────────
function NumField({ label, name, value, onChange }) {
  return (
    <div className="field">
      <label>{label}</label>
      <input
        type="number" min="0" name={name} value={value}
        placeholder="0"
        onChange={e => onChange(name, e.target.value)}
      />
    </div>
  );
}

function ToggleField({ label, name, value, onChange }) {
  return (
    <div className="field">
      <label>{label}</label>
      <div className="toggle-group">
        {["yes", "no"].map(opt => (
          <button
            key={opt}
            className={`toggle-btn ${value === opt ? "active" : ""}`}
            onClick={() => onChange(name, opt)}
            type="button"
          >{opt}</button>
        ))}
      </div>
    </div>
  );
}

function HouseForm({ onSubmit, loading, showPrice = false, submitLabel = "Submit" }) {
  const [form, setForm] = useState({ ...EMPTY_HOUSE, price: "" });

  const set = (name, val) => setForm(f => ({ ...f, [name]: val }));

  const handleSubmit = () => {
    const parsed = {
      ...form,
      area: Number(form.area), bedrooms: Number(form.bedrooms),
      bathrooms: Number(form.bathrooms), stories: Number(form.stories),
      parking: Number(form.parking),
      ...(showPrice ? { price: Number(form.price) } : {}),
    };
    onSubmit(parsed);
  };

  return (
    <>
      <div className="form-grid">
        <NumField label="Area (sq ft)" name="area" value={form.area} onChange={set} />
        <NumField label="Bedrooms" name="bedrooms" value={form.bedrooms} onChange={set} />
        <NumField label="Bathrooms" name="bathrooms" value={form.bathrooms} onChange={set} />
        <NumField label="Stories" name="stories" value={form.stories} onChange={set} />
        <NumField label="Parking Spots" name="parking" value={form.parking} onChange={set} />

        {BINARY_FIELDS.map(f => (
          <ToggleField key={f} label={f.replace(/([A-Z])/g, ' $1')} name={f} value={form[f]} onChange={set} />
        ))}

        <div className="field">
          <label>Furnishing</label>
          <select value={form.furnishingstatus} onChange={e => set("furnishingstatus", e.target.value)}>
            <option value="furnished">Furnished</option>
            <option value="semi-furnished">Semi-furnished</option>
            <option value="unfurnished">Unfurnished</option>
          </select>
        </div>

        {showPrice && (
          <NumField label="Price" name="price" value={form.price} onChange={set} />
        )}
      </div>

      <div className="form-actions">
        <button className="btn btn-primary" onClick={handleSubmit} disabled={loading}>
          {loading && <span className="spinner" />}
          {submitLabel}
        </button>
        <button className="btn btn-ghost" onClick={() => setForm({ ...EMPTY_HOUSE, price: "" })} type="button">
          Reset
        </button>
      </div>
    </>
  );
}

// ── Tab: Predict ──────────────────────────────────────────────────────────────
function PredictTab({ toast }) {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const submit = async (doc) => {
    setLoading(true); setResult(null);
    try {
      const res = await fetch(`${API}/predict/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(doc),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(JSON.stringify(data));
      setResult({ ok: true, price: data.predicted_price });
    } catch (e) {
      setResult({ ok: false, msg: e.message });
      toast(e.message, "error");
    } finally { setLoading(false); }
  };

  return (
    <div className="card">
      <div className="card-title">Predict Price</div>
      <HouseForm onSubmit={submit} loading={loading} showPrice={false} submitLabel="→ Get Estimate" />
      {result && (
        <div className={`result-box ${result.ok ? "success" : "error"}`}>
          {result.ok ? (
            <>
              <div className="price-label">Estimated Market Value</div>
              <div className="price-display">
                {result.price.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 })}
              </div>
            </>
          ) : result.msg}
        </div>
      )}
    </div>
  );
}

// ── Tab: Insert ───────────────────────────────────────────────────────────────
function InsertTab({ toast, onInserted }) {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const submit = async (doc) => {
    setLoading(true); setResult(null);
    try {
      const res = await fetch(`${API}/houses/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(doc),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(JSON.stringify(data));
      setResult({ ok: true, data });
      toast("House inserted & buffered ✓");
      onInserted?.();
    } catch (e) {
      setResult({ ok: false, msg: e.message });
      toast(e.message, "error");
    } finally { setLoading(false); }
  };

  return (
    <div className="card">
      <div className="card-title">Insert House</div>
      <HouseForm onSubmit={submit} loading={loading} showPrice submitLabel="→ Insert" />
      {result && (
        <div className={`result-box ${result.ok ? "success" : "error"}`}>
          {result.ok
            ? `Inserted ✓  |  Retrained: ${result.data.retrained ? "yes" : "not yet"}  |  Buffer: ${JSON.stringify(result.data)}`
            : result.msg}
        </div>
      )}
    </div>
  );
}

// ── Tab: Houses ───────────────────────────────────────────────────────────────
function HousesTab() {
  const [data, setData] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const limit = 15;

  const load = useCallback(async (p = 1) => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/houses/?page=${p}&limit=${limit}`);
      const json = await res.json();
      setData(json); setPage(p);
    } catch { }
    setLoading(false);
  }, []);

  useEffect(() => { load(1); }, [load]);

  const yesNo = v => <td className={v === "yes" ? "yes" : "no"}>{v}</td>;

  return (
    <div className="card">
      <div className="card-title">
        All Houses
        {data && <span style={{ fontFamily: "var(--mono)", fontSize: 11, color: "var(--muted)", fontWeight: 400 }}>
          &nbsp;{data.total} total
        </span>}
      </div>

      {loading && <div className="empty"><span className="spinner" />Loading…</div>}

      {!loading && data?.results?.length === 0 && (
        <div className="empty">No documents in the collection.</div>
      )}

      {!loading && data?.results?.length > 0 && (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {["Area", "Beds", "Baths", "Stories", "Parking", "Road", "Guest", "Basement", "HotWater", "A/C", "PrefArea", "Furnish", "Price"].map(h =>
                    <th key={h}>{h}</th>
                  )}
                </tr>
              </thead>
              <tbody>
                {data.results.map((h, i) => (
                  <tr key={i}>
                    <td>{Number(h.area).toLocaleString()}</td>
                    <td>{h.bedrooms}</td>
                    <td>{h.bathrooms}</td>
                    <td>{h.stories}</td>
                    <td>{h.parking}</td>
                    {yesNo(h.mainroad)}
                    {yesNo(h.guestroom)}
                    {yesNo(h.basement)}
                    {yesNo(h.hotwaterheating)}
                    {yesNo(h.airconditioning)}
                    {yesNo(h.prefarea)}
                    <td>{h.furnishingstatus}</td>
                    <td className="price">{Number(h.price).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pagination">
            <button className="btn btn-ghost" onClick={() => load(page - 1)} disabled={page <= 1} style={{ padding: "6px 14px" }}>← Prev</button>
            <span>Page {page} / {Math.ceil(data.total / limit) || 1}</span>
            <button className="btn btn-ghost" onClick={() => load(page + 1)} disabled={page >= Math.ceil(data.total / limit)} style={{ padding: "6px 14px" }}>Next →</button>
          </div>
        </>
      )}
    </div>
  );
}

// ── Model status panel (always visible in header area) ───────────────────────
function StatusBar({ refresh, toast }) {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);

  const fetchStatus = useCallback(async () => {
    try {
      const res = await fetch(`${API}/model/status/`);
      setStatus(await res.json());
    } catch { }
  }, []);

  useEffect(() => {
    fetchStatus();
    const id = setInterval(fetchStatus, 8000);
    return () => clearInterval(id);
  }, [fetchStatus, refresh]);

  const retrain = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/model/retrain/`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.reason || "Failed");
      toast(`Retrained ✓ — Val MAE: ${data.val_mae?.toLocaleString() ?? "N/A"}`);
      fetchStatus();
    } catch (e) { toast(e.message, "error"); }
    setLoading(false);
  };

  if (!status) return (
    <div className="card">
      <div className="card-title">Model Status</div>
      <div className="empty"><span className="spinner" />Connecting…</div>
    </div>
  );

  return (
    <div className="card">
      <div className="card-title">
        Model Status
        <span className={`status-dot ${status.trained ? "" : "off"}`} />
        <span style={{ fontSize: 10, color: status.trained ? "#16a34a" : "var(--muted)", fontFamily: "var(--mono)" }}>
          {status.trained ? "TRAINED" : "UNTRAINED"}
        </span>
      </div>
      <div className="stats-grid">
        <div className="stat">
          <div className="stat-label">Val MAE</div>
          <div className="stat-value amber">{status.val_mae != null ? Number(status.val_mae).toLocaleString() : "—"}</div>
        </div>
        <div className="stat">
          <div className="stat-label">Retrain Count</div>
          <div className="stat-value">{status.retrain_count}</div>
        </div>
        <div className="stat">
          <div className="stat-label">Train Samples</div>
          <div className="stat-value">{status.train_samples}</div>
        </div>
        <div className="stat">
          <div className="stat-label">Val Samples</div>
          <div className="stat-value">{status.val_samples}</div>
        </div>
        <div className="stat">
          <div className="stat-label">Buffer</div>
          <div className="stat-value teal">{status.buffer_size}</div>
        </div>
        <div className="stat">
          <div className="stat-label">Docs Ingested</div>
          <div className="stat-value">{status.docs_ingested}</div>
        </div>
      </div>
      <div className="form-actions">
        <button className="btn btn-danger" onClick={retrain} disabled={loading}>
          {loading && <span className="spinner" />}
          Force Retrain
        </button>
        <button className="btn btn-ghost" onClick={fetchStatus}>↻ Refresh</button>
      </div>
    </div>
  );
}

// ── App ───────────────────────────────────────────────────────────────────────
export default function App() {
  const [tab, setTab] = useState("predict");
  const [refresh, setRefresh] = useState(0);
  const { toasts, add } = useToasts();

  const TABS = [
    { key: "predict", label: "Predict" },
    { key: "insert", label: "Insert" },
    { key: "houses", label: "Houses" },
    { key: "status", label: "Status" },
  ];

  return (
    <>
      <style>{css}</style>
      <div className="app">
        <header className="header">
          <div className="logo">House<span>.</span>ML</div>
          <nav className="tabs">
            {TABS.map(t => (
              <button
                key={t.key}
                className={`tab ${tab === t.key ? "active" : ""}`}
                onClick={() => setTab(t.key)}
              >{t.label}</button>
            ))}
          </nav>
          <div style={{ fontFamily: "var(--mono)", fontSize: 10, color: "var(--muted)", letterSpacing: 1 }}>
            SGDRegressor · Online Learning
          </div>
        </header>

        <main className="content">
          {tab === "predict" && <PredictTab toast={add} />}
          {tab === "insert" && <InsertTab toast={add} onInserted={() => setRefresh(r => r + 1)} />}
          {tab === "houses" && <HousesTab />}
          {tab === "status" && <StatusBar toast={add} refresh={refresh} />}

          {/* Status bar always shown on predict/insert tabs */}
          {(tab === "predict" || tab === "insert") && (
            <StatusBar toast={add} refresh={refresh} />
          )}
        </main>
      </div>

      <div className="toasts">
        {toasts.map(t => (
          <div key={t.id} className={`toast ${t.type === "error" ? "error" : ""}`}>
            {t.msg}
          </div>
        ))}
      </div>
    </>
  );
}