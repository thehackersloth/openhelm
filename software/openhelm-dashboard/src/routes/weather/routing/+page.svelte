<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface RoutePoint {
		lat: number;
		lon: number;
		timestamp: Date;
		tws: number;
		twd: number;
		waveHeight: number;
		sog: number;
		cog: number;
	}

	interface Route {
		id: string;
		name: string;
		departure: { lat: number; lon: number; name: string };
		destination: { lat: number; lon: number; name: string };
		departureTime: Date;
		arrivalTime: Date;
		distance: number;
		points: RoutePoint[];
		status: 'optimal' | 'caution' | 'avoid';
	}

	interface WeatherModel {
		name: string;
		run: Date;
		hours: number;
	}

	let routes: Route[] = [
		{
			id: '1',
			name: 'Direct Route',
			departure: { lat: 41.5, lon: -70.9, name: 'Vineyard Haven' },
			destination: { lat: 47.6, lon: -52.7, name: 'St. Johns' },
			departureTime: new Date(Date.now() + 3600000),
			arrivalTime: new Date(Date.now() + 432000000),
			distance: 892,
			points: [],
			status: 'caution'
		},
		{
			id: '2',
			name: 'Northern Arc',
			departure: { lat: 41.5, lon: -70.9, name: 'Vineyard Haven' },
			destination: { lat: 47.6, lon: -52.7, name: 'St. Johns' },
			departureTime: new Date(Date.now() + 3600000),
			arrivalTime: new Date(Date.now() + 468000000),
			distance: 945,
			points: [],
			status: 'optimal'
		}
	];

	let selectedRoute: Route | null = routes[1];

	let weatherModels: WeatherModel[] = [
		{ name: 'GFS', run: new Date(Date.now() - 7200000), hours: 384 },
		{ name: 'ECMWF', run: new Date(Date.now() - 14400000), hours: 240 },
		{ name: 'NAM', run: new Date(Date.now() - 3600000), hours: 84 }
	];

	let polarData = {
		boatName: 'Contest 42CS',
		twsRange: [6, 8, 10, 12, 14, 16, 20, 25],
		twaRange: [40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180]
	};

	let routingSettings = {
		avoidWaves: 2.5,
		avoidWinds: 35,
		preferredTWA: { min: 50, max: 150 },
		motorsailing: false,
		currentCorrection: true,
		isochrones: 6
	};

	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/routing`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.routes) routes = data.routes;
				if (data.models) weatherModels = data.models;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function calculateRoute() {
		ws?.send(JSON.stringify({
			action: 'calculate',
			settings: routingSettings
		}));
	}

	function selectRoute(route: Route) {
		selectedRoute = route;
	}

	function activateRoute() {
		if (!selectedRoute) return;
		ws?.send(JSON.stringify({
			action: 'activate',
			routeId: selectedRoute.id
		}));
	}

	function formatDuration(start: Date, end: Date): string {
		const hours = Math.round((end.getTime() - start.getTime()) / 3600000);
		const days = Math.floor(hours / 24);
		const remainingHours = hours % 24;
		return days > 0 ? `${days}d ${remainingHours}h` : `${remainingHours}h`;
	}

	function formatDateTime(date: Date): string {
		return date.toLocaleDateString('en-US', {
			month: 'short',
			day: 'numeric',
			hour: '2-digit',
			minute: '2-digit',
			hour12: false
		});
	}

	function getStatusColor(status: string): string {
		switch (status) {
			case 'optimal': return 'var(--color-success)';
			case 'caution': return 'var(--color-warning)';
			case 'avoid': return 'var(--color-danger)';
			default: return 'var(--color-text-secondary)';
		}
	}

	function formatModelAge(date: Date): string {
		const hours = Math.round((Date.now() - date.getTime()) / 3600000);
		return `${hours}h ago`;
	}
</script>

<svelte:head>
	<title>Weather Routing - OpenHelm</title>
</svelte:head>

<div class="routing-page">
	<header>
		<h1>Weather Routing</h1>
		<button class="calculate-btn" on:click={calculateRoute}>Calculate Routes</button>
	</header>

	<div class="routing-grid">
		<!-- Route Map Placeholder -->
		<section class="card map-card">
			<div class="map-placeholder">
				<div class="map-overlay">
					<div class="departure-marker">
						<span class="marker">◆</span>
						<span class="label">{routes[0]?.departure.name}</span>
					</div>
					<div class="destination-marker">
						<span class="marker">◆</span>
						<span class="label">{routes[0]?.destination.name}</span>
					</div>
					<div class="route-line direct"></div>
					<div class="route-line arc"></div>
					<div class="legend">
						<span class="legend-item"><span class="line direct"></span> Direct</span>
						<span class="legend-item"><span class="line arc"></span> Northern Arc</span>
					</div>
				</div>
			</div>
		</section>

		<!-- Route Options -->
		<section class="card routes-card">
			<h2>Route Options</h2>
			<div class="routes-list">
				{#each routes as route}
					<button
						class="route-option"
						class:selected={selectedRoute?.id === route.id}
						on:click={() => selectRoute(route)}
					>
						<div class="route-header">
							<span class="route-name">{route.name}</span>
							<span class="route-status" style="color: {getStatusColor(route.status)}">{route.status}</span>
						</div>
						<div class="route-stats">
							<div class="stat">
								<span class="label">Distance</span>
								<span class="value">{route.distance} nm</span>
							</div>
							<div class="stat">
								<span class="label">Duration</span>
								<span class="value">{formatDuration(route.departureTime, route.arrivalTime)}</span>
							</div>
							<div class="stat">
								<span class="label">ETA</span>
								<span class="value">{formatDateTime(route.arrivalTime)}</span>
							</div>
						</div>
					</button>
				{/each}
			</div>
			{#if selectedRoute}
				<button class="activate-btn" on:click={activateRoute}>
					Activate "{selectedRoute.name}"
				</button>
			{/if}
		</section>

		<!-- Weather Models -->
		<section class="card models-card">
			<h2>Weather Models</h2>
			<div class="models-list">
				{#each weatherModels as model}
					<div class="model-row">
						<span class="model-name">{model.name}</span>
						<span class="model-age">{formatModelAge(model.run)}</span>
						<span class="model-hours">{model.hours}h forecast</span>
					</div>
				{/each}
			</div>
			<button class="refresh-btn">Refresh GRIB Data</button>
		</section>

		<!-- Routing Settings -->
		<section class="card settings-card">
			<h2>Routing Parameters</h2>
			<div class="settings-form">
				<div class="setting-row">
					<label>Max Wave Height</label>
					<div class="input-group">
						<input type="range" min="1" max="5" step="0.5" bind:value={routingSettings.avoidWaves} />
						<span class="value">{routingSettings.avoidWaves}m</span>
					</div>
				</div>
				<div class="setting-row">
					<label>Max Wind Speed</label>
					<div class="input-group">
						<input type="range" min="20" max="50" step="5" bind:value={routingSettings.avoidWinds} />
						<span class="value">{routingSettings.avoidWinds}kt</span>
					</div>
				</div>
				<div class="setting-row">
					<label>Preferred TWA</label>
					<div class="input-group dual">
						<input type="number" bind:value={routingSettings.preferredTWA.min} min="30" max="90" />
						<span>to</span>
						<input type="number" bind:value={routingSettings.preferredTWA.max} min="90" max="180" />
						<span>°</span>
					</div>
				</div>
				<div class="setting-row">
					<label>Isochrone Interval</label>
					<select bind:value={routingSettings.isochrones}>
						<option value={3}>3 hours</option>
						<option value={6}>6 hours</option>
						<option value={12}>12 hours</option>
					</select>
				</div>
				<div class="setting-row checkbox">
					<label>
						<input type="checkbox" bind:checked={routingSettings.motorsailing} />
						Allow Motorsailing
					</label>
				</div>
				<div class="setting-row checkbox">
					<label>
						<input type="checkbox" bind:checked={routingSettings.currentCorrection} />
						Apply Current Correction
					</label>
				</div>
			</div>
		</section>

		<!-- Polar/Performance -->
		<section class="card polar-card">
			<h2>Polar Performance</h2>
			<div class="polar-info">
				<div class="boat-name">{polarData.boatName}</div>
				<div class="polar-grid">
					<div class="polar-header">
						<span></span>
						{#each polarData.twsRange.slice(0, 5) as tws}
							<span>{tws}</span>
						{/each}
					</div>
					{#each [60, 90, 120, 150] as twa}
						<div class="polar-row">
							<span class="twa">{twa}°</span>
							{#each polarData.twsRange.slice(0, 5) as tws}
								<span class="speed">{(tws * 0.6 + twa * 0.02).toFixed(1)}</span>
							{/each}
						</div>
					{/each}
				</div>
			</div>
			<button class="edit-polar-btn">Edit Polars</button>
		</section>
	</div>
</div>

<style>
	.routing-page { padding: 1rem; max-width: 1400px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.calculate-btn { padding: 0.5rem 1.5rem; background: var(--color-accent); color: white; border: none; border-radius: 0.25rem; cursor: pointer; font-weight: 500; }

	.routing-grid { display: grid; grid-template-columns: 2fr 1fr; gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Map */
	.map-card { grid-row: span 2; min-height: 400px; }
	.map-placeholder { background: linear-gradient(180deg, #0a1628 0%, #1a2a40 100%); height: 100%; border-radius: 0.25rem; position: relative; overflow: hidden; }
	.map-overlay { position: absolute; inset: 0; padding: 1rem; }
	.departure-marker, .destination-marker { position: absolute; display: flex; align-items: center; gap: 0.5rem; }
	.departure-marker { top: 60%; left: 20%; }
	.destination-marker { top: 30%; right: 25%; }
	.marker { color: var(--color-accent); font-size: 1rem; }
	.map-overlay .label { font-size: 0.75rem; color: var(--color-text-primary); }
	.route-line { position: absolute; height: 2px; transform-origin: left center; }
	.route-line.direct { top: 45%; left: 25%; width: 50%; background: var(--color-warning); transform: rotate(-15deg); }
	.route-line.arc { top: 35%; left: 25%; width: 55%; background: var(--color-success); transform: rotate(-25deg); border-radius: 50%; }
	.legend { position: absolute; bottom: 1rem; left: 1rem; display: flex; gap: 1rem; font-size: 0.75rem; }
	.legend-item { display: flex; align-items: center; gap: 0.25rem; }
	.legend .line { width: 20px; height: 2px; }
	.legend .line.direct { background: var(--color-warning); }
	.legend .line.arc { background: var(--color-success); }

	/* Routes */
	.routes-list { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.route-option { background: var(--color-bg-primary); border: 2px solid var(--color-border); border-radius: 0.5rem; padding: 0.75rem; cursor: pointer; text-align: left; width: 100%; }
	.route-option.selected { border-color: var(--color-accent); }
	.route-header { display: flex; justify-content: space-between; margin-bottom: 0.5rem; }
	.route-name { font-weight: 500; }
	.route-status { font-size: 0.75rem; text-transform: uppercase; }
	.route-stats { display: flex; gap: 1rem; }
	.route-stats .stat { display: flex; flex-direction: column; }
	.route-stats .label { font-size: 0.625rem; color: var(--color-text-secondary); text-transform: uppercase; }
	.route-stats .value { font-size: 0.875rem; font-weight: 500; }
	.activate-btn { width: 100%; padding: 0.75rem; background: var(--color-success); color: white; border: none; border-radius: 0.25rem; cursor: pointer; font-weight: 500; }

	/* Models */
	.models-list { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.model-row { display: flex; justify-content: space-between; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; font-size: 0.875rem; }
	.model-name { font-weight: 500; }
	.model-age { color: var(--color-text-secondary); }
	.model-hours { color: var(--color-success); }
	.refresh-btn { width: 100%; padding: 0.5rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }

	/* Settings */
	.settings-form { display: flex; flex-direction: column; gap: 0.75rem; }
	.setting-row { display: flex; flex-direction: column; gap: 0.25rem; }
	.setting-row label { font-size: 0.875rem; color: var(--color-text-secondary); }
	.input-group { display: flex; align-items: center; gap: 0.5rem; }
	.input-group input[type="range"] { flex: 1; }
	.input-group .value { min-width: 50px; text-align: right; font-family: monospace; }
	.input-group.dual input { width: 60px; padding: 0.25rem; text-align: center; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; }
	.setting-row select { padding: 0.5rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; }
	.setting-row.checkbox { flex-direction: row; }
	.setting-row.checkbox label { display: flex; align-items: center; gap: 0.5rem; cursor: pointer; color: var(--color-text-primary); }

	/* Polar */
	.polar-info { margin-bottom: 1rem; }
	.boat-name { font-weight: 500; margin-bottom: 0.75rem; }
	.polar-grid { font-size: 0.75rem; font-family: monospace; }
	.polar-header, .polar-row { display: grid; grid-template-columns: 40px repeat(5, 1fr); gap: 0.25rem; }
	.polar-header { color: var(--color-text-secondary); margin-bottom: 0.25rem; }
	.polar-header span { text-align: center; }
	.polar-row { padding: 0.25rem 0; }
	.twa { color: var(--color-text-secondary); }
	.speed { text-align: center; color: var(--color-success); }
	.edit-polar-btn { width: 100%; padding: 0.5rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; cursor: pointer; }

	@media (max-width: 900px) {
		.routing-grid { grid-template-columns: 1fr; }
		.map-card { grid-row: span 1; min-height: 300px; }
	}
</style>
