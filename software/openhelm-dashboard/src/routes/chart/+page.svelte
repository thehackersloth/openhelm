<script>
	import { onMount, onDestroy } from 'svelte';
	import Map from '$lib/components/Map.svelte';

	let position = { lat: 37.8199, lon: -122.4783 };
	let heading = 245;
	let speed = 6.2;
	let trackPoints = [];
	let showTrack = true;
	let showAIS = true;
	let mapComponent;

	// Simulated AIS targets
	let aisTargets = [
		{ mmsi: '123456789', name: 'CARGO VESSEL', lat: 37.825, lon: -122.465, cog: 180, sog: 12.5 },
		{ mmsi: '987654321', name: 'TANKER ONE', lat: 37.810, lon: -122.490, cog: 45, sog: 8.2 },
		{ mmsi: '456789123', name: 'FISHING BOAT', lat: 37.830, lon: -122.495, cog: 270, sog: 4.1 }
	];

	// Simulate position updates and track recording
	onMount(() => {
		const interval = setInterval(() => {
			// Update position slightly
			const deltaLat = (Math.random() - 0.5) * 0.0001;
			const deltaLon = (Math.random() - 0.5) * 0.0001;
			position = {
				lat: position.lat + deltaLat,
				lon: position.lon + deltaLon
			};

			// Record track point
			trackPoints = [...trackPoints.slice(-500), { ...position, time: Date.now() }];

			// Update heading slightly
			heading = (heading + (Math.random() - 0.5) * 2 + 360) % 360;
			speed = Math.max(0, speed + (Math.random() - 0.5) * 0.2);

			// Move AIS targets
			aisTargets = aisTargets.map(t => ({
				...t,
				lat: t.lat + (Math.cos(t.cog * Math.PI / 180) * t.sog * 0.00001),
				lon: t.lon + (Math.sin(t.cog * Math.PI / 180) * t.sog * 0.00001)
			}));
		}, 2000);

		return () => clearInterval(interval);
	});

	function centerOnBoat() {
		if (mapComponent) {
			mapComponent.centerOn(position.lat, position.lon);
		}
	}

	function toggleTrack() {
		showTrack = !showTrack;
	}

	function toggleAIS() {
		showAIS = !showAIS;
	}

	function clearTrack() {
		trackPoints = [];
	}
</script>

<svelte:head>
	<title>Chart - OpenHelm</title>
</svelte:head>

<div class="chart-page">
	<div class="chart-header">
		<h1>Navigation Chart</h1>
		<div class="chart-controls">
			<button class="btn btn-control" class:active={showTrack} on:click={toggleTrack}>
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>
				</svg>
				Track
			</button>
			<button class="btn btn-control" class:active={showAIS} on:click={toggleAIS}>
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M22 12h-4l-3 9L9 3l-3 9H2"></path>
				</svg>
				AIS
			</button>
			<button class="btn btn-control" on:click={centerOnBoat}>
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<circle cx="12" cy="12" r="10"></circle>
					<circle cx="12" cy="12" r="3"></circle>
				</svg>
				Center
			</button>
		</div>
	</div>

	<div class="map-container">
		<Map
			bind:this={mapComponent}
			{position}
			{heading}
			{trackPoints}
			{aisTargets}
			{showTrack}
			{showAIS}
		/>
	</div>

	<div class="chart-info-panel">
		<div class="info-item">
			<span class="info-label">Position</span>
			<span class="info-value">
				{position.lat.toFixed(5)}N, {Math.abs(position.lon).toFixed(5)}W
			</span>
		</div>
		<div class="info-item">
			<span class="info-label">SOG</span>
			<span class="info-value">{speed.toFixed(1)} kts</span>
		</div>
		<div class="info-item">
			<span class="info-label">COG</span>
			<span class="info-value">{heading.toFixed(0)}°</span>
		</div>
		<div class="info-item">
			<span class="info-label">Track</span>
			<span class="info-value">{trackPoints.length} pts</span>
			{#if trackPoints.length > 0}
				<button class="btn-clear" on:click={clearTrack}>Clear</button>
			{/if}
		</div>
	</div>

	{#if showAIS && aisTargets.length > 0}
		<div class="ais-panel">
			<h3 class="panel-title">AIS Targets ({aisTargets.length})</h3>
			<div class="ais-list">
				{#each aisTargets as target}
					<div class="ais-item">
						<div class="ais-name">{target.name}</div>
						<div class="ais-details">
							<span>MMSI: {target.mmsi}</span>
							<span>SOG: {target.sog.toFixed(1)} kts</span>
							<span>COG: {target.cog}°</span>
						</div>
					</div>
				{/each}
			</div>
		</div>
	{/if}
</div>

<style>
	.chart-page {
		display: flex;
		flex-direction: column;
		height: calc(100vh - 88px);
		gap: 0;
	}

	.chart-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.5rem 0;
		flex-shrink: 0;
	}

	.chart-header h1 {
		font-size: 1.25rem;
		font-weight: 600;
	}

	.chart-controls {
		display: flex;
		gap: 0.5rem;
	}

	.btn-control {
		display: flex;
		align-items: center;
		gap: 0.25rem;
		padding: 0.375rem 0.75rem;
		font-size: 0.75rem;
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		color: var(--color-text-secondary);
		border-radius: var(--radius-sm);
		transition: all 0.15s ease;
	}

	.btn-control:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.btn-control.active {
		background-color: var(--color-accent);
		border-color: var(--color-accent);
		color: white;
	}

	.map-container {
		flex: 1;
		min-height: 300px;
		border-radius: var(--radius-md);
		overflow: hidden;
		border: 1px solid var(--color-border);
	}

	.chart-info-panel {
		display: flex;
		flex-wrap: wrap;
		gap: 1rem;
		padding: 0.75rem;
		background-color: var(--color-bg-card);
		border-radius: var(--radius-md);
		margin-top: 0.75rem;
		flex-shrink: 0;
	}

	.info-item {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.info-label {
		font-size: 0.75rem;
		color: var(--color-text-muted);
		text-transform: uppercase;
	}

	.info-value {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		color: var(--color-text-primary);
	}

	.btn-clear {
		padding: 0.125rem 0.375rem;
		font-size: 0.625rem;
		background-color: var(--color-bg-hover);
		border: none;
		color: var(--color-text-secondary);
		border-radius: var(--radius-sm);
	}

	.btn-clear:hover {
		background-color: var(--color-danger);
		color: white;
	}

	.ais-panel {
		margin-top: 0.75rem;
		padding: 0.75rem;
		background-color: var(--color-bg-card);
		border-radius: var(--radius-md);
		flex-shrink: 0;
	}

	.panel-title {
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--color-text-secondary);
		text-transform: uppercase;
		margin-bottom: 0.5rem;
	}

	.ais-list {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		max-height: 150px;
		overflow-y: auto;
	}

	.ais-item {
		padding: 0.5rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.ais-name {
		font-size: 0.875rem;
		font-weight: 500;
		color: var(--color-text-primary);
	}

	.ais-details {
		display: flex;
		gap: 1rem;
		font-size: 0.75rem;
		color: var(--color-text-muted);
		margin-top: 0.25rem;
	}

	@media (min-width: 768px) {
		.chart-page {
			height: calc(100vh - 88px);
		}
	}
</style>
