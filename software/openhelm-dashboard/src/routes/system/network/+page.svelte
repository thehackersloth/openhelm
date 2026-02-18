<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	let networkStatus = {
		activeInterface: null,
		metered: false,
		interfaces: {
			wlan1: { type: 'shore_wifi', status: 'disconnected', ssid: null, signal: 0 },
			eth1: { type: 'starlink', status: 'disconnected', ip: null },
		},
		waps: {
			wlan0: { ssid: 'OpenHelm', enabled: true, clients: 0 },
			wlan2: { ssid: 'OpenHelm-Deck', enabled: false, clients: 0 },
		},
		usage: { today: 0, month: 0, cap: 100 }
	};

	let availableNetworks: any[] = [];
	let scanning = false;
	let ws: WebSocket;

	onMount(() => {
		ws = new WebSocket(`ws://${window.location.host}/api/network/status`);
		ws.onmessage = (e) => {
			networkStatus = { ...networkStatus, ...JSON.parse(e.data) };
		};
	});

	onDestroy(() => ws?.close());

	async function scanNetworks() {
		scanning = true;
		try {
			const res = await fetch('/api/network/scan', { method: 'POST' });
			if (res.ok) availableNetworks = await res.json();
		} finally {
			scanning = false;
		}
	}

	async function connectWifi(ssid: string) {
		const password = prompt(`Enter password for ${ssid}:`);
		if (password) {
			await fetch('/api/network/connect', {
				method: 'POST',
				body: JSON.stringify({ ssid, password }),
				headers: { 'Content-Type': 'application/json' }
			});
		}
	}

	async function toggleWAP(iface: string) {
		await fetch(`/api/network/wap/${iface}/toggle`, { method: 'POST' });
	}
</script>

<svelte:head>
	<title>Network - OpenHelm</title>
</svelte:head>

<div class="network-page">
	<header>
		<h1>🌐 Network Manager</h1>
		<div class="status" class:metered={networkStatus.metered}>
			{networkStatus.activeInterface || 'No Connection'}
			{networkStatus.metered ? '(Metered)' : ''}
		</div>
	</header>

	<div class="grid">
		<div class="card interfaces">
			<h2>WAN Connections</h2>

			<div class="interface" class:active={networkStatus.interfaces.wlan1?.status === 'connected'}>
				<span class="icon">📶</span>
				<div class="info">
					<span class="name">Shore WiFi (Long Range)</span>
					<span class="status">{networkStatus.interfaces.wlan1?.status || 'unknown'}</span>
					{#if networkStatus.interfaces.wlan1?.ssid}
						<span class="detail">{networkStatus.interfaces.wlan1.ssid}</span>
					{/if}
				</div>
				<span class="priority">Priority 1 (Free)</span>
			</div>

			<div class="interface" class:active={networkStatus.interfaces.eth1?.status === 'connected'}>
				<span class="icon">🛰️</span>
				<div class="info">
					<span class="name">Starlink</span>
					<span class="status">{networkStatus.interfaces.eth1?.status || 'unknown'}</span>
				</div>
				<span class="priority metered">Priority 2 (Metered)</span>
			</div>
		</div>

		<div class="card waps">
			<h2>Access Points</h2>

			<div class="wap">
				<span class="icon">📡</span>
				<div class="info">
					<span class="name">{networkStatus.waps.wlan0?.ssid} (Low Power)</span>
					<span class="detail">Pi Built-in WiFi</span>
				</div>
				<label class="toggle">
					<input type="checkbox" checked={networkStatus.waps.wlan0?.enabled} on:change={() => toggleWAP('wlan0')} />
					<span class="slider"></span>
				</label>
			</div>

			<div class="wap">
				<span class="icon">📡</span>
				<div class="info">
					<span class="name">{networkStatus.waps.wlan2?.ssid} (High Power)</span>
					<span class="detail">Alpha USB + Firewall</span>
				</div>
				<label class="toggle">
					<input type="checkbox" checked={networkStatus.waps.wlan2?.enabled} on:change={() => toggleWAP('wlan2')} />
					<span class="slider"></span>
				</label>
			</div>
		</div>

		<div class="card usage">
			<h2>Starlink Usage</h2>
			<div class="usage-bar">
				<div class="fill" style="width: {(networkStatus.usage.month / networkStatus.usage.cap) * 100}%"></div>
			</div>
			<div class="usage-stats">
				<span>Today: {networkStatus.usage.today.toFixed(1)} GB</span>
				<span>Month: {networkStatus.usage.month.toFixed(1)} / {networkStatus.usage.cap} GB</span>
			</div>
		</div>

		<div class="card wifi-scan">
			<h2>Available Networks</h2>
			<button on:click={scanNetworks} disabled={scanning}>
				{scanning ? 'Scanning...' : '🔄 Scan'}
			</button>
			<div class="network-list">
				{#each availableNetworks as network}
					<div class="network" on:click={() => connectWifi(network.ssid)}>
						<span class="ssid">{network.ssid}</span>
						<span class="signal">{network.signal} dBm</span>
					</div>
				{/each}
			</div>
		</div>
	</div>
</div>

<style>
	.network-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.status { padding: 0.5rem 1rem; background: #00cc66; color: white; border-radius: 0.5rem; }
	.status.metered { background: #ff9900; color: black; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.interface, .wap { display: flex; align-items: center; gap: 1rem; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; margin-bottom: 0.5rem; }
	.interface.active { border-left: 3px solid #00cc66; }
	.icon { font-size: 1.5rem; }
	.info { flex: 1; display: flex; flex-direction: column; }
	.name { font-weight: bold; }
	.detail { font-size: 0.8rem; opacity: 0.7; }
	.priority { font-size: 0.8rem; padding: 0.25rem 0.5rem; background: #00cc66; color: white; border-radius: 0.25rem; }
	.priority.metered { background: #ff9900; color: black; }
	.toggle { position: relative; width: 50px; height: 26px; }
	.toggle input { display: none; }
	.slider { position: absolute; inset: 0; background: #333; border-radius: 13px; cursor: pointer; }
	.slider::before { content: ''; position: absolute; left: 2px; top: 2px; width: 22px; height: 22px; background: white; border-radius: 50%; transition: 0.3s; }
	.toggle input:checked + .slider { background: #00cc66; }
	.toggle input:checked + .slider::before { transform: translateX(24px); }
	.usage-bar { height: 20px; background: #333; border-radius: 0.25rem; overflow: hidden; margin-bottom: 0.5rem; }
	.usage-bar .fill { height: 100%; background: linear-gradient(90deg, #00cc66, #ffaa00, #ff4444); }
	.usage-stats { display: flex; justify-content: space-between; font-size: 0.9rem; }
	button { width: 100%; padding: 0.75rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; margin-bottom: 0.5rem; }
	button:disabled { opacity: 0.5; }
	.network-list { max-height: 200px; overflow-y: auto; }
	.network { display: flex; justify-content: space-between; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.25rem; margin-bottom: 0.25rem; cursor: pointer; }
	.network:hover { background: rgba(255,255,255,0.1); }
</style>
