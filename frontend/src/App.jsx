import { useState, useEffect, useRef, useCallback } from 'react';
import PillNav from './components/PillNav/PillNav';
import Hyperspeed from './components/Hyperspeed/Hyperspeed';
import TrueFocus from './components/TrueFocus/TrueFocus';
import Ribbons from './components/Ribbons/Ribbons';
import { fetchSignals, fetchStats, fetchHealth, fetchWatchlist, addCoin, removeCoin, triggerScan, fetchScanStatus, fetchTelegramSettings, saveTelegramSettings, connectSSE } from './api';
import './App.css';

function App() {
  const [signals, setSignals] = useState([]);
  const [stats, setStats] = useState({ total: 0, buy: 0, sell: 0 });
  const [health, setHealth] = useState({});
  const [watchlist, setWatchlist] = useState([]);
  const [activeTimeframe, setActiveTimeframe] = useState('15m');
  const [isScanning, setIsScanning] = useState(false);
  const [connected, setConnected] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [telegramSettings, setTelegramSettings] = useState({ bot_token: '', chat_id: '' });
  const [telegramStatus, setTelegramStatus] = useState('');
  const [addCoinInput, setAddCoinInput] = useState('');
  const eventSourceRef = useRef(null);

  const loadData = useCallback(async () => {
    try {
      const [s, st, h, w] = await Promise.all([
        fetchSignals(activeTimeframe, 50),
        fetchStats(),
        fetchHealth(),
        fetchWatchlist(),
      ]);
      setSignals(s);
      setStats(st);
      setHealth(h);
      setWatchlist(w);
    } catch (e) {}
  }, [activeTimeframe]);

  useEffect(() => { loadData(); }, [loadData]);

  useEffect(() => {
    const es = connectSSE((signal) => {
      setSignals(prev => [signal, ...prev].slice(0, 50));
      setStats(prev => ({
        total: prev.total + 1,
        buy: signal.signal_type === 'BUY' ? prev.buy + 1 : prev.buy,
        sell: signal.signal_type === 'SELL' ? prev.sell + 1 : prev.sell,
      }));
    });
    eventSourceRef.current = es;
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    return () => es.close();
  }, []);

  useEffect(() => {
    const interval = setInterval(() => {
      fetchHealth().then(setHealth).catch(() => {});
    }, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleTimeframeChange = (tf) => {
    setActiveTimeframe(tf);
    fetchSignals(tf, 50).then(setSignals).catch(() => {});
  };

  const handleManualScan = async () => {
    setIsScanning(true);
    try {
      await triggerScan();
      const poll = setInterval(async () => {
        const status = await fetchScanStatus();
        if (!status.running) {
          clearInterval(poll);
          setIsScanning(false);
          loadData();
        }
      }, 2000);
    } catch (e) {
      setIsScanning(false);
    }
  };

  const handleAddCoin = async () => {
    if (!addCoinInput.trim()) return;
    await addCoin(addCoinInput.trim());
    setAddCoinInput('');
    const w = await fetchWatchlist();
    setWatchlist(w);
  };

  const handleRemoveCoin = async (symbol) => {
    await removeCoin(symbol);
    const w = await fetchWatchlist();
    setWatchlist(w);
  };

  const handleSaveTelegram = async () => {
    const res = await saveTelegramSettings(telegramSettings.bot_token, telegramSettings.chat_id);
    setTelegramStatus(res.test_sent ? 'Saved! Test sent.' : 'Saved.');
    setTimeout(() => setTelegramStatus(''), 3000);
  };

  const formatTime = (iso) => {
    return new Date(iso).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true, timeZone: 'UTC' }) + ' UTC';
  };

  const formatPrice = (p) => '$' + Number(p).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 });

  const navItems = [
    { label: 'Home', href: '/' },
    { label: 'Dashboard', href: '#dashboard' },
  ];

  return (
    <div className="app">
      <div className="bg-animation"></div>
      <div className="bg-overlay"></div>

      {/* Hyperspeed Background */}
      <div className="hyperspeed-bg">
        <Hyperspeed effectOptions={{
          distortion: 'turbulentDistortion',
          length: 400,
          roadWidth: 10,
          islandWidth: 2,
          lanesPerRoad: 3,
          fov: 90,
          fovSpeedUp: 150,
          speedUp: 2,
          colors: { roadColor: 0x0a0a1a, islandColor: 0x0f0f23, background: 0x000000, shoulderLines: 0x222233, brokenLines: 0x222233, leftCars: [0x22c55e, 0x16a34a, 0x15803d], rightCars: [0xef4444, 0xdc2626, 0xb91c1c], sticks: 0x6366f1 }
        }} />
      </div>

      <PillNav items={navItems} activeHref="/" baseColor="#0a0a0f" pillColor="rgba(30,41,59,0.8)" hoveredPillTextColor="#ffffff" pillTextColor="#94a3b8" />

      {/* Hero Section */}
      <section className="hero-section">
        <div className="hero-ribbons">
          <Ribbons colors={['#6366f1', '#22c55e']} baseThickness={20} speedMultiplier={0.4} maxAge={600} enableFade enableShaderEffect backgroundColor={[0, 0, 0, 0]} />
        </div>
        <div className="hero-content">
          <TrueFocus
            sentence="Never Miss a Golden Cross or Death Cross"
            blurAmount={5}
            borderColor="#6366f1"
            glowColor="rgba(99, 102, 241, 0.6)"
            animationDuration={0.5}
            pauseBetweenAnimations={1.5}
          />
          <p className="hero-sub">Real-time SMA crossover scanner monitoring Top 100 cryptocurrencies. Zero repainting. Instant alerts.</p>
          <a href="#dashboard" className="hero-cta">Open Dashboard</a>
        </div>
      </section>

      {/* Dashboard */}
      <section className="dashboard-section" id="dashboard">
        <div className="container">
          {/* Stats */}
          <div className="stats-bar glass">
            <div className="stat-item">
              <span className="stat-num">{stats.total}</span>
              <span className="stat-lbl">Total Signals</span>
            </div>
            <div className="stat-item green">
              <span className="stat-num">{stats.buy}</span>
              <span className="stat-lbl">Buy Signals</span>
            </div>
            <div className="stat-item red">
              <span className="stat-num">{stats.sell}</span>
              <span className="stat-lbl">Sell Signals</span>
            </div>
            <div className="stat-item">
              <span className="stat-num">{watchlist.length}</span>
              <span className="stat-lbl">Coins Scanned</span>
            </div>
          </div>

          {/* Controls */}
          <div className="controls glass">
            <div className="tf-selector">
              {['15m', '1h', '4h', '1d'].map(tf => (
                <button key={tf} className={`tf-btn ${activeTimeframe === tf ? 'active' : ''}`} onClick={() => handleTimeframeChange(tf)}>
                  {tf.toUpperCase()}
                </button>
              ))}
            </div>
            <div className="controls-right">
              <button className={`scan-btn ${isScanning ? 'scanning' : ''}`} onClick={handleManualScan} disabled={isScanning}>
                {isScanning ? 'Scanning...' : '\u25B6 Scan Now'}
              </button>
              <div className="status-indicator">
                <span className={`status-dot ${connected ? 'connected' : ''}`}></span>
                <span>{connected ? 'Connected' : 'Reconnecting...'}</span>
              </div>
              <button className="settings-btn" onClick={() => { setShowSettings(true); fetchTelegramSettings().then(setTelegramSettings); }}>\u2699 Settings</button>
            </div>
          </div>

          <div className="main-grid">
            {/* Signals */}
            <div className="glass signal-panel">
              <h2>Live Signals</h2>
              <div className="signal-list">
                {signals.length === 0 ? (
                  <div className="empty">Waiting for signals...</div>
                ) : signals.map((s, i) => {
                  const isBuy = s.signal_type === 'BUY';
                  const entry = s.high || s.price;
                  const sl = isBuy ? entry * 0.98 : entry * 1.02;
                  const tp = isBuy ? entry * 1.05 : entry * 0.95;
                  const trailing = entry * 0.001;
                  return (
                    <div key={i} className={`signal-card ${s.signal_type.toLowerCase()}`}>
                      <div className="signal-head">
                        <span className={`signal-type ${s.signal_type.toLowerCase()}`}>{isBuy ? '\u25B2' : '\u25BC'} {isBuy ? 'Golden' : 'Death'} Cross</span>
                        <span className="signal-time">{formatTime(s.cross_time)}</span>
                      </div>
                      <div className="signal-body">
                        <div><span className="lbl">Asset: </span><span className="val">{s.coin.replace('USDT', '')}</span></div>
                        <div><span className="lbl">TF: </span><span className="val">{s.timeframe.toUpperCase()}</span></div>
                        <div><span className="lbl">Entry: </span><span className="val">{formatPrice(entry)}</span></div>
                        <div><span className="lbl">SL 2%: </span><span className="val">{formatPrice(sl)}</span></div>
                        <div><span className="lbl">TP 5%: </span><span className="val">{formatPrice(tp)}</span></div>
                        <div><span className="lbl">Trail: </span><span className="val">{formatPrice(trailing)}</span></div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Health + Watchlist */}
            <div className="side-panels">
              <div className="glass health-panel">
                <h2>System Health</h2>
                <div className="health-items">
                  <div className="health-row"><span className="hlbl">Scanner</span><span className={`hbadge ${health.scanner === 'running' ? 'ok' : ''}`}>{health.scanner === 'running' ? 'Running' : 'Stopped'}</span></div>
                  <div className="health-row"><span className="hlbl">Telegram</span><span className={`hbadge ${health.telegram_configured ? 'ok' : ''}`}>{health.telegram_configured ? 'Connected' : 'Not Configured'}</span></div>
                  <div className="health-row"><span className="hlbl">Last Scan</span><span className="hval">{health.last_scan ? formatTime(health.last_scan) : '--'}</span></div>
                  <div className="health-row"><span className="hlbl">Errors Fixed</span><span className="hval">{health.errors_fixed || 0}</span></div>
                </div>
              </div>

              <div className="glass watchlist-panel">
                <h2>Scanning {watchlist.length} Coins</h2>
                <div className="watchlist-add">
                  <input type="text" value={addCoinInput} onChange={e => setAddCoinInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && handleAddCoin()} placeholder="Add coin (e.g. FET)" className="glass-input" />
                  <button className="btn-add" onClick={handleAddCoin}>+ Add</button>
                </div>
                <div className="watchlist-grid">
                  {watchlist.map(c => (
                    <div key={c.symbol} className="watchlist-coin">
                      <span className="coin-name">{c.symbol}</span>
                      <span className="coin-rank">#{c.market_cap_rank || '?'}</span>
                      <button className="coin-remove" onClick={() => handleRemoveCoin(c.symbol)}>&times;</button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Settings Modal */}
      {showSettings && (
        <div className="modal-overlay" onClick={() => setShowSettings(false)}>
          <div className="modal glass" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Telegram Settings</h2>
              <button className="modal-close" onClick={() => setShowSettings(false)}>&times;</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Bot Token</label>
                <input type="text" value={telegramSettings.bot_token} onChange={e => setTelegramSettings(p => ({ ...p, bot_token: e.target.value }))} placeholder="123456:ABC-DEF..." className="glass-input" />
              </div>
              <div className="form-group">
                <label>Chat ID</label>
                <input type="text" value={telegramSettings.chat_id} onChange={e => setTelegramSettings(p => ({ ...p, chat_id: e.target.value }))} placeholder="-1001234567890" className="glass-input" />
              </div>
              <div className="form-actions">
                <button className="btn-primary" onClick={handleSaveTelegram}>Save & Test</button>
                {telegramStatus && <span className="form-status">{telegramStatus}</span>}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
