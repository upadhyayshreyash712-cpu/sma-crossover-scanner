const API_BASE = '';

export async function fetchSignals(timeframe = '15m', limit = 50) {
  const res = await fetch(`${API_BASE}/api/signals?timeframe=${timeframe}&limit=${limit}`);
  return res.json();
}

export async function fetchStats() {
  const res = await fetch(`${API_BASE}/api/stats`);
  return res.json();
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  return res.json();
}

export async function fetchWatchlist() {
  const res = await fetch(`${API_BASE}/api/watchlist`);
  return res.json();
}

export async function addCoin(symbol) {
  const res = await fetch(`${API_BASE}/api/watchlist/add`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ symbol }),
  });
  return res.json();
}

export async function removeCoin(symbol) {
  const res = await fetch(`${API_BASE}/api/watchlist/${symbol}`, { method: 'DELETE' });
  return res.json();
}

export async function triggerScan() {
  const res = await fetch(`${API_BASE}/api/scan`, { method: 'POST' });
  return res.json();
}

export async function fetchScanStatus() {
  const res = await fetch(`${API_BASE}/api/scan/status`);
  return res.json();
}

export async function fetchTelegramSettings() {
  const res = await fetch(`${API_BASE}/api/settings/telegram`);
  return res.json();
}

export async function saveTelegramSettings(botToken, chatId) {
  const res = await fetch(`${API_BASE}/api/settings/telegram`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ bot_token: botToken, chat_id: chatId }),
  });
  return res.json();
}

export function connectSSE(onSignal) {
  const es = new EventSource(`${API_BASE}/api/signals/stream`);
  es.onmessage = (event) => {
    try {
      onSignal(JSON.parse(event.data));
    } catch (e) {}
  };
  es.onerror = () => {
    setTimeout(() => connectSSE(onSignal), 3000);
  };
  return es;
}
