/* SafariJet flight search - React (loaded with Babel standalone, no build step needed). */
const { useState, useEffect, useMemo, useCallback } = React;

const root = document.getElementById("flight-search-root");
const AIRPORTS = JSON.parse(document.getElementById("airports-data").textContent);
const CFG = { api: root.dataset.api, book: root.dataset.bookUrl, detail: root.dataset.detailUrl, today: root.dataset.today };

const fmtTime = (iso) => new Date(iso).toLocaleTimeString("en-KE", { hour: "2-digit", minute: "2-digit", hour12: false });
const fmtDate = (iso) => new Date(iso).toLocaleDateString("en-KE", { weekday: "short", day: "numeric", month: "short" });
const kes = (n) => "KES " + Number(n).toLocaleString("en-KE", { maximumFractionDigits: 0 });

function useDebounced(value, ms) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

function AirportSelect({ label, value, onChange, allowAny }) {
  return (
    <label>{label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {allowAny && <option value="">Anywhere</option>}
        {AIRPORTS.map((a) => <option key={a.code} value={a.code}>{a.city} ({a.code})</option>)}
      </select>
    </label>
  );
}

function FlightCard({ f, passengers }) {
  const href = `${CFG.book}${f.id}/?passengers=${passengers}`;
  return (
    <article className="flight-card">
      <div className="fc-route">
        <div><strong className="time">{fmtTime(f.departure_time)}</strong><span className="code">{f.origin.code}</span><small>{f.origin.city}</small></div>
        <div className="fc-line"><small>{f.duration_display}</small><span></span><small>Nonstop</small></div>
        <div><strong className="time">{fmtTime(f.arrival_time)}</strong><span className="code">{f.destination.code}</span><small>{f.destination.city}</small></div>
      </div>
      <div className="fc-meta">
        <span className="badge">{f.flight_number}</span>
        <span className="muted">{fmtDate(f.departure_time)}</span>
        <span className="muted">{f.seats_available <= 10 ? `Only ${f.seats_available} seats left!` : `${f.seats_available} seats left`}</span>
        {f.status === "DELAYED" && <span className="badge badge-delayed">Delayed</span>}
      </div>
      <div className="fc-action">
        <div className="price"><small>economy from</small>{kes(f.economy_price)}</div>
        <div>
          <a className="btn btn-ghost btn-sm" href={`${CFG.detail}${f.id}/`}>Details</a>{" "}
          {f.is_bookable
            ? <a className="btn btn-primary" href={href}>Book now</a>
            : <span className="badge badge-cancelled">Unavailable</span>}
        </div>
      </div>
    </article>
  );
}

function App() {
  const params = new URLSearchParams(window.location.search);
  const [origin, setOrigin] = useState(params.get("origin") || "NBO");
  const [destination, setDestination] = useState(params.get("destination") || "");
  const [date, setDate] = useState(params.get("date") || "");
  const [passengers, setPassengers] = useState(params.get("passengers") || "1");
  const [ordering, setOrdering] = useState("departure_time");
  const [page, setPage] = useState(1);
  const [state, setState] = useState({ loading: true, error: null, data: null });

  const query = useDebounced(useMemo(
    () => ({ origin, destination, date, passengers, ordering, page }),
    [origin, destination, date, passengers, ordering, page]
  ), 250);

  useEffect(() => { setPage(1); }, [origin, destination, date, passengers, ordering]);

  useEffect(() => {
    const ctrl = new AbortController();
    const qs = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => v && qs.set(k, v));
    setState((s) => ({ ...s, loading: true, error: null }));
    fetch(`${CFG.api}?${qs}`, { signal: ctrl.signal })
      .then((r) => { if (!r.ok) throw new Error("Could not load flights."); return r.json(); })
      .then((data) => setState({ loading: false, error: null, data }))
      .catch((err) => { if (err.name !== "AbortError") setState({ loading: false, error: err.message, data: null }); });
    window.history.replaceState(null, "", `?${new URLSearchParams({ origin, destination, date, passengers }).toString().replace(/[^&?]+=(&|$)/g, "")}`);
    return () => ctrl.abort();
  }, [query]);

  const swap = useCallback(() => { if (destination) { setOrigin(destination); setDestination(origin); } }, [origin, destination]);
  const { loading, error, data } = state;
  const results = data?.results || [];

  return (
    <div>
      <div className="filters">
        <AirportSelect label="From" value={origin} onChange={setOrigin} allowAny />
        <button type="button" className="swap" onClick={swap} title="Swap" aria-label="Swap airports">⇄</button>
        <AirportSelect label="To" value={destination} onChange={setDestination} allowAny />
        <label>Date<input type="date" min={CFG.today} value={date} onChange={(e) => setDate(e.target.value)} /></label>
        <label>Passengers
          <select value={passengers} onChange={(e) => setPassengers(e.target.value)}>
            {[1,2,3,4,5,6,7,8,9].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
      </div>

      <div className="toolbar">
        <strong>{loading ? "Searching…" : `${data?.count ?? 0} flight${data?.count === 1 ? "" : "s"} found`}</strong>
        <label style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>Sort by
          <select value={ordering} onChange={(e) => setOrdering(e.target.value)}>
            <option value="departure_time">Earliest</option>
            <option value="economy_price">Cheapest</option>
            <option value="-economy_price">Most expensive</option>
          </select>
        </label>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {loading && !data && [1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ marginBottom: 14 }} />)}
      {!loading && !error && results.length === 0 && (
        <div className="empty"><div className="big-emoji">🔍</div>No flights match your search. Try another date or destination.</div>
      )}
      <div className="flight-list" style={{ opacity: loading && data ? 0.55 : 1, transition: "opacity .15s" }}>
        {results.map((f) => <FlightCard key={f.id} f={f} passengers={passengers} />)}
      </div>

      {data && (data.next || data.previous) && (
        <div className="pager">
          <button className="btn btn-ghost" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>← Previous</button>
          <button className="btn btn-ghost" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next →</button>
        </div>
      )}
    </div>
  );
}

ReactDOM.createRoot(root).render(<App />);
