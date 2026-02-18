<script lang="ts">
	import { onMount } from 'svelte';

	let commsStatus = {
		starlink: { connected: true, latency: 45, usage: { today: 1.2, month: 28.5 } },
		shoreWifi: { connected: false, ssid: null, signal: 0 },
		iridium: { active: false, credits: 150 },
		winlink: { lastSync: null, pending: 0 }
	};

	onMount(async () => {
		const res = await fetch('/api/comms/status');
		if (res.ok) commsStatus = await res.json();
	});
</script>

<svelte:head>
	<title>Communications - OpenHelm</title>
</svelte:head>

<div class="comms-page">
	<header>
		<h1>📡 Communications</h1>
	</header>

	<div class="grid">
		<div class="card connection" class:connected={commsStatus.shoreWifi.connected}>
			<h2>📶 Shore WiFi</h2>
			<div class="status">
				{#if commsStatus.shoreWifi.connected}
					<span class="indicator online"></span>
					<span>Connected to {commsStatus.shoreWifi.ssid}</span>
				{:else}
					<span class="indicator offline"></span>
					<span>Not Connected</span>
				{/if}
			</div>
			<button>Scan Networks</button>
		</div>

		<div class="card connection" class:connected={commsStatus.starlink.connected}>
			<h2>🛰️ Starlink</h2>
			<div class="status">
				{#if commsStatus.starlink.connected}
					<span class="indicator online"></span>
					<span>Connected ({commsStatus.starlink.latency}ms)</span>
				{:else}
					<span class="indicator offline"></span>
					<span>Disconnected</span>
				{/if}
			</div>
			<div class="usage">
				<span>Today: {commsStatus.starlink.usage.today} GB</span>
				<span>Month: {commsStatus.starlink.usage.month} GB</span>
			</div>
		</div>

		<a href="/comms/satellite" class="card link">
			<h2>📧 Satellite Email</h2>
			<p>Iridium GO! / Iridium Mail</p>
			<span class="credits">{commsStatus.iridium.credits} credits remaining</span>
		</a>

		<a href="/comms/radio" class="card link">
			<h2>📻 HF Radio</h2>
			<p>Winlink, Weatherfax, SSB</p>
			<span class="status-text">
				{commsStatus.winlink.pending} messages pending
			</span>
		</a>
	</div>

	<div class="sections">
		<a href="/comms/satellite" class="section">
			<span class="icon">🛰️</span>
			<span>Satellite Comms</span>
		</a>
		<a href="/comms/radio" class="section">
			<span class="icon">📻</span>
			<span>HF Radio</span>
		</a>
		<a href="/comms/winlink" class="section">
			<span class="icon">📧</span>
			<span>Winlink Email</span>
		</a>
		<a href="/system/network" class="section">
			<span class="icon">🌐</span>
			<span>Network Settings</span>
		</a>
	</div>
</div>

<style>
	.comms-page { padding: 1rem; }
	header { margin-bottom: 1rem; }
	h1 { margin: 0; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; margin-bottom: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	.card.link { text-decoration: none; color: inherit; }
	h2 { margin: 0 0 0.5rem 0; font-size: 1rem; }
	.status { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem; }
	.indicator { width: 10px; height: 10px; border-radius: 50%; background: #666; }
	.indicator.online { background: #00ff00; }
	.indicator.offline { background: #ff4444; }
	.usage { display: flex; gap: 1rem; font-size: 0.9rem; opacity: 0.8; margin-bottom: 0.5rem; }
	button { width: 100%; padding: 0.5rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; }
	.credits, .status-text { font-size: 0.9rem; opacity: 0.7; }
	p { margin: 0.5rem 0; opacity: 0.8; }
	.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0.5rem; }
	.section { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.section .icon { font-size: 2rem; }
</style>
