<script>
	import { onDestroy } from 'svelte';
	import Map from '$lib/components/Map.svelte';
	import { position as positionStore, speed as speedStore, heading as headingStore, aisTargets as aisTargetsStore } from '$lib/stores/signalk.js';

	let trackPoints = [];
	let showTrack = true;
	let showAIS = true;
	let mapComponent;

	// Reactive values from Signal K stores
	$: currentPosition = { lat: $positionStore.lat ?? 0, lon: $positionStore.lon ?? 0 };
	$: currentHeading = $headingStore.cog ?? 0;
	$: currentSpeed = $speedStore.sog ?? 0;
	$: hasPosition = $positionStore.lat !== null && $positionStore.lon !== null;

	// Convert AIS targets from store Map to array format for Map component
	$: aisTargetsArray = Array.from($aisTargetsStore.values()).map(t => ({
		mmsi: t.mmsi,
		name: t.name || `MMSI ${t.mmsi}`,
		lat: t.lat,
		lon: t.lon,
		cog: t.cog ?? 0,
		sog: t.sog ?? 0
	}));

	// Record track points when position updates
	$: if (hasPosition && currentPosition.lat !== 0) {
		trackPoints = [...trackPoints.slice(-500), { ...currentPosition, time: Date.now() }];
	}

	function centerOnBoat() {
		if (mapComponent && hasPosition) {
			mapComponent.centerOn(currentPosition.lat, currentPosition.lon);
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
			position={currentPosition}
			heading={currentHeading}
			{trackPoints}
			aisTargets={aisTargetsArray}
			{showTrack}
			{showAIS}
		/>
	</div>

	<div class="chart-info-panel">
		<div class="info-item">
			<span class="info-label">Position</span>
			<span class="info-value">
				{hasPosition ? `${currentPosition.lat.toFixed(5)}N, ${Math.abs(currentPosition.lon).toFixed(5)}W` : 'No GPS fix'}
			</span>
		</div>
		<div class="info-item">
			<span class="info-label">SOG</span>
			<span class="info-value">{currentSpeed.toFixed(1)} kts</span>
		</div>
		<div class="info-item">
			<span class="info-label">COG</span>
			<span class="info-value">{currentHeading.toFixed(0)}°</span>
		</div>
		<div class="info-item">
			<span class="info-label">Track</span>
			<span class="info-value">{trackPoints.length} pts</span>
			{#if trackPoints.length > 0}
				<button class="btn-clear" on:click={clearTrack}>Clear</button>
			{/if}
		</div>
	</div>

	{#if showAIS && aisTargetsArray.length > 0}
		<div class="ais-panel">
			<h3 class="panel-title">AIS Targets ({aisTargetsArray.length})</h3>
			<div class="ais-list">
				{#each aisTargetsArray as target}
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
