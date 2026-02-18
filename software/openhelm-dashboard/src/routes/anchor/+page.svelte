<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	let anchorData = {
		status: 'set',
		position: { lat: 0, lon: 0 },
		swingRadius: 0,
		currentDistance: 0,
		alarmRadius: 50,
		depth: 0,
		scope: 0,
		chainOut: 0,
		setTime: null,
		alerts: []
	};

	let historyPoints: {lat: number; lon: number; time: Date}[] = [];
	let ws: WebSocket;

	onMount(() => {
		ws = new WebSocket(`ws://${window.location.host}/api/anchor`);
		ws.onmessage = (event) => {
			const data = JSON.parse(event.data);
			anchorData = { ...anchorData, ...data };
			if (data.position) {
				historyPoints = [...historyPoints.slice(-500), { ...data.position, time: new Date() }];
			}
		};
	});

	onDestroy(() => ws?.close());

	function setAnchor() {
		fetch('/api/anchor/set', { method: 'POST' });
	}

	function weighAnchor() {
		fetch('/api/anchor/weigh', { method: 'POST' });
	}

	function updateAlarmRadius(e: Event) {
		const radius = (e.target as HTMLInputElement).valueAsNumber;
		fetch('/api/anchor/alarm', {
			method: 'POST',
			body: JSON.stringify({ radius }),
			headers: { 'Content-Type': 'application/json' }
		});
	}
</script>

<svelte:head>
	<title>Anchor Watch - OpenHelm</title>
</svelte:head>

<div class="anchor-page">
	<header>
		<h1>⚓ Anchor Watch</h1>
		<div class="status" class:alarm={anchorData.alerts.length > 0}>
			{anchorData.status === 'set' ? 'Anchor Set' : 'Anchor Up'}
		</div>
	</header>

	{#if anchorData.alerts.length > 0}
		<div class="alerts">
			{#each anchorData.alerts as alert}
				<div class="alert">{alert}</div>
			{/each}
		</div>
	{/if}

	<div class="grid">
		<div class="card position">
			<h2>Position</h2>
			<div class="map-placeholder">
				<!-- Anchor position map will go here -->
				<svg viewBox="0 0 200 200">
					<circle cx="100" cy="100" r="{anchorData.alarmRadius}" fill="none" stroke="#ff4444" stroke-width="2" stroke-dasharray="5,5"/>
					<circle cx="100" cy="100" r="5" fill="#0066ff"/>
					<circle cx="{100 + (anchorData.currentDistance/2)}" cy="100" r="8" fill="#00ff00"/>
				</svg>
			</div>
			<div class="stats">
				<div class="stat">
					<span class="label">Distance from set</span>
					<span class="value">{anchorData.currentDistance.toFixed(0)} m</span>
				</div>
				<div class="stat">
					<span class="label">Swing radius</span>
					<span class="value">{anchorData.swingRadius.toFixed(0)} m</span>
				</div>
			</div>
		</div>

		<div class="card settings">
			<h2>Settings</h2>
			<div class="setting">
				<label>Alarm Radius: {anchorData.alarmRadius}m</label>
				<input type="range" min="10" max="200" bind:value={anchorData.alarmRadius} on:change={updateAlarmRadius}/>
			</div>
			<div class="setting">
				<label>Depth</label>
				<span>{anchorData.depth.toFixed(1)} m</span>
			</div>
			<div class="setting">
				<label>Chain Out</label>
				<span>{anchorData.chainOut} m</span>
			</div>
			<div class="setting">
				<label>Scope</label>
				<span>{anchorData.scope.toFixed(1)}:1</span>
			</div>
		</div>

		<div class="card controls">
			<h2>Controls</h2>
			<button class="primary" on:click={setAnchor}>Set Anchor</button>
			<button class="secondary" on:click={weighAnchor}>Weigh Anchor</button>
		</div>

		<div class="card history">
			<h2>Drift History</h2>
			<div class="history-list">
				{#each historyPoints.slice(-10).reverse() as point}
					<div class="history-item">
						{point.time.toLocaleTimeString()}: {point.lat.toFixed(5)}, {point.lon.toFixed(5)}
					</div>
				{/each}
			</div>
		</div>
	</div>
</div>

<style>
	.anchor-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.status { padding: 0.5rem 1rem; border-radius: 0.5rem; background: #00cc66; color: white; }
	.status.alarm { background: #ff4444; animation: pulse 1s infinite; }
	.alerts { margin-bottom: 1rem; }
	.alert { padding: 1rem; background: #ff4444; color: white; border-radius: 0.5rem; margin-bottom: 0.5rem; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.stats { display: flex; gap: 2rem; }
	.stat { display: flex; flex-direction: column; }
	.label { font-size: 0.8rem; opacity: 0.7; }
	.value { font-size: 1.5rem; font-weight: bold; }
	.setting { display: flex; justify-content: space-between; margin-bottom: 0.5rem; }
	button { width: 100%; padding: 1rem; margin-bottom: 0.5rem; border: none; border-radius: 0.5rem; cursor: pointer; }
	.primary { background: #0066ff; color: white; }
	.secondary { background: #333; color: white; }
	.map-placeholder { height: 200px; background: #111; border-radius: 0.5rem; display: flex; align-items: center; justify-content: center; margin-bottom: 1rem; }
	svg { width: 100%; height: 100%; }
	.history-item { font-size: 0.8rem; opacity: 0.8; padding: 0.25rem 0; }
	@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.7; } }
</style>
