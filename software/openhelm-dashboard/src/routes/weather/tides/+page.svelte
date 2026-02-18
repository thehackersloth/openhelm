<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface TideStation {
		id: string;
		name: string;
		lat: number;
		lon: number;
		distance: number;
	}

	interface TideEvent {
		time: Date;
		type: 'high' | 'low';
		height: number;
	}

	interface CurrentStation {
		id: string;
		name: string;
		lat: number;
		lon: number;
		distance: number;
	}

	interface CurrentEvent {
		time: Date;
		type: 'slack' | 'flood' | 'ebb';
		velocity: number;
		direction: number;
	}

	let selectedStation: TideStation | null = null;
	let tideStations: TideStation[] = [
		{ id: '8447930', name: 'Woods Hole', lat: 41.5236, lon: -70.6711, distance: 2.3 },
		{ id: '8447386', name: 'Vineyard Haven', lat: 41.4536, lon: -70.6044, distance: 0.5 },
		{ id: '8449130', name: 'Nantucket Island', lat: 41.2853, lon: -70.0967, distance: 25.4 }
	];

	let tideEvents: TideEvent[] = [
		{ time: new Date(Date.now() - 3600000), type: 'high', height: 1.2 },
		{ time: new Date(Date.now() + 18000000), type: 'low', height: -0.3 },
		{ time: new Date(Date.now() + 43200000), type: 'high', height: 1.4 },
		{ time: new Date(Date.now() + 64800000), type: 'low', height: -0.4 },
		{ time: new Date(Date.now() + 86400000), type: 'high', height: 1.1 }
	];

	let currentStation: CurrentStation | null = null;
	let currentStations: CurrentStation[] = [
		{ id: 'ACT4996', name: 'Woods Hole, Great Harbor', lat: 41.5217, lon: -70.6722, distance: 2.1 },
		{ id: 'ACT4991', name: 'Vineyard Sound', lat: 41.4500, lon: -70.7000, distance: 4.8 }
	];

	let currentEvents: CurrentEvent[] = [
		{ time: new Date(Date.now() - 1800000), type: 'flood', velocity: 1.8, direction: 45 },
		{ time: new Date(Date.now() + 10800000), type: 'slack', velocity: 0, direction: 0 },
		{ time: new Date(Date.now() + 21600000), type: 'ebb', velocity: 2.1, direction: 225 },
		{ time: new Date(Date.now() + 32400000), type: 'slack', velocity: 0, direction: 0 },
		{ time: new Date(Date.now() + 43200000), type: 'flood', velocity: 1.6, direction: 45 }
	];

	let currentTideHeight = 0.8;
	let currentTideState: 'rising' | 'falling' = 'falling';

	let ws: WebSocket | null = null;

	onMount(() => {
		selectedStation = tideStations[1];
		currentStation = currentStations[0];
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/tides`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.stations) tideStations = data.stations;
				if (data.tides) tideEvents = data.tides;
				if (data.currents) currentEvents = data.currents;
				if (data.currentHeight !== undefined) currentTideHeight = data.currentHeight;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function selectTideStation(station: TideStation) {
		selectedStation = station;
		ws?.send(JSON.stringify({ action: 'selectTideStation', stationId: station.id }));
	}

	function selectCurrentStation(station: CurrentStation) {
		currentStation = station;
		ws?.send(JSON.stringify({ action: 'selectCurrentStation', stationId: station.id }));
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false });
	}

	function formatDate(date: Date): string {
		return date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
	}

	function getTimeUntil(date: Date): string {
		const diff = date.getTime() - Date.now();
		if (diff < 0) return 'now';
		const hours = Math.floor(diff / 3600000);
		const minutes = Math.floor((diff % 3600000) / 60000);
		if (hours > 0) return `in ${hours}h ${minutes}m`;
		return `in ${minutes}m`;
	}

	function getTideColor(type: string): string {
		return type === 'high' ? 'var(--color-accent)' : 'var(--color-success)';
	}

	function getCurrentColor(type: string): string {
		switch (type) {
			case 'flood': return '#00aaff';
			case 'ebb': return '#ff8800';
			case 'slack': return 'var(--color-text-secondary)';
			default: return 'var(--color-text-secondary)';
		}
	}

	$: nextTide = tideEvents.find(e => e.time.getTime() > Date.now());
	$: nextCurrent = currentEvents.find(e => e.time.getTime() > Date.now());
</script>

<svelte:head>
	<title>Tides & Currents - OpenHelm</title>
</svelte:head>

<div class="tides-page">
	<header>
		<h1>Tides & Currents</h1>
	</header>

	<div class="tides-grid">
		<!-- Current Conditions -->
		<section class="card current-card">
			<h2>Current Conditions</h2>
			<div class="conditions-display">
				<div class="tide-now">
					<div class="tide-visual">
						<div class="tide-bar">
							<div class="tide-level" style="height: {((currentTideHeight + 1) / 3) * 100}%"></div>
							<div class="tide-marker" style="bottom: {((currentTideHeight + 1) / 3) * 100}%"></div>
						</div>
						<div class="tide-scale">
							<span>+2m</span>
							<span>0</span>
							<span>-1m</span>
						</div>
					</div>
					<div class="tide-info">
						<span class="height">{currentTideHeight.toFixed(1)}m</span>
						<span class="state" class:rising={currentTideState === 'rising'} class:falling={currentTideState === 'falling'}>
							{currentTideState === 'rising' ? '↑ Rising' : '↓ Falling'}
						</span>
					</div>
				</div>
				{#if nextTide}
					<div class="next-event">
						<span class="label">Next {nextTide.type}</span>
						<span class="time">{formatTime(nextTide.time)}</span>
						<span class="countdown">{getTimeUntil(nextTide.time)}</span>
						<span class="height">{nextTide.height > 0 ? '+' : ''}{nextTide.height.toFixed(1)}m</span>
					</div>
				{/if}
			</div>
		</section>

		<!-- Tide Graph -->
		<section class="card graph-card">
			<h2>Tide Graph - {selectedStation?.name || 'Select Station'}</h2>
			<div class="tide-graph">
				<svg viewBox="0 0 400 150" preserveAspectRatio="none">
					<!-- Grid lines -->
					<line x1="0" y1="75" x2="400" y2="75" stroke="var(--color-border)" stroke-dasharray="4"/>
					<line x1="0" y1="25" x2="400" y2="25" stroke="var(--color-border)" stroke-dasharray="2"/>
					<line x1="0" y1="125" x2="400" y2="125" stroke="var(--color-border)" stroke-dasharray="2"/>

					<!-- Tide curve (simplified sine wave) -->
					<path
						d="M 0 50 Q 50 25, 100 75 Q 150 125, 200 75 Q 250 25, 300 75 Q 350 125, 400 75"
						fill="none"
						stroke="var(--color-accent)"
						stroke-width="2"
					/>

					<!-- Current time marker -->
					<line x1="80" y1="0" x2="80" y2="150" stroke="var(--color-success)" stroke-width="1"/>
					<text x="82" y="12" fill="var(--color-success)" font-size="10">NOW</text>

					<!-- Time labels -->
					<text x="0" y="145" fill="var(--color-text-secondary)" font-size="8">00:00</text>
					<text x="95" y="145" fill="var(--color-text-secondary)" font-size="8">06:00</text>
					<text x="195" y="145" fill="var(--color-text-secondary)" font-size="8">12:00</text>
					<text x="295" y="145" fill="var(--color-text-secondary)" font-size="8">18:00</text>
					<text x="380" y="145" fill="var(--color-text-secondary)" font-size="8">24:00</text>
				</svg>
			</div>
		</section>

		<!-- Tide Events -->
		<section class="card events-card">
			<h2>Tide Schedule</h2>
			<div class="events-list">
				{#each tideEvents as event}
					<div class="event-row" class:past={event.time.getTime() < Date.now()}>
						<span class="event-type" style="color: {getTideColor(event.type)}">
							{event.type === 'high' ? '▲' : '▼'} {event.type}
						</span>
						<span class="event-time">{formatTime(event.time)}</span>
						<span class="event-date">{formatDate(event.time)}</span>
						<span class="event-height">{event.height > 0 ? '+' : ''}{event.height.toFixed(1)}m</span>
					</div>
				{/each}
			</div>
		</section>

		<!-- Tide Stations -->
		<section class="card stations-card">
			<h2>Tide Stations</h2>
			<div class="stations-list">
				{#each tideStations as station}
					<button
						class="station-row"
						class:selected={selectedStation?.id === station.id}
						on:click={() => selectTideStation(station)}
					>
						<span class="station-name">{station.name}</span>
						<span class="station-distance">{station.distance.toFixed(1)} nm</span>
					</button>
				{/each}
			</div>
		</section>

		<!-- Current Flow -->
		<section class="card currents-card">
			<h2>Tidal Currents - {currentStation?.name || 'Select Station'}</h2>
			<div class="current-display">
				{#if nextCurrent}
					<div class="current-now">
						<div class="current-arrow" style="transform: rotate({currentEvents[0]?.direction || 0}deg)">
							➤
						</div>
						<div class="current-info">
							<span class="velocity">{currentEvents[0]?.velocity.toFixed(1) || 0} kt</span>
							<span class="type" style="color: {getCurrentColor(currentEvents[0]?.type || 'slack')}">
								{currentEvents[0]?.type || 'slack'}
							</span>
						</div>
					</div>
				{/if}
			</div>
			<div class="currents-list">
				{#each currentEvents as event}
					<div class="current-row" class:past={event.time.getTime() < Date.now()}>
						<span class="current-type" style="color: {getCurrentColor(event.type)}">
							{event.type}
						</span>
						<span class="current-time">{formatTime(event.time)}</span>
						{#if event.type !== 'slack'}
							<span class="current-velocity">{event.velocity.toFixed(1)} kt</span>
							<span class="current-dir">{event.direction}°</span>
						{:else}
							<span class="current-velocity">-</span>
							<span class="current-dir">-</span>
						{/if}
					</div>
				{/each}
			</div>
		</section>

		<!-- Current Stations -->
		<section class="card current-stations-card">
			<h2>Current Stations</h2>
			<div class="stations-list">
				{#each currentStations as station}
					<button
						class="station-row"
						class:selected={currentStation?.id === station.id}
						on:click={() => selectCurrentStation(station)}
					>
						<span class="station-name">{station.name}</span>
						<span class="station-distance">{station.distance.toFixed(1)} nm</span>
					</button>
				{/each}
			</div>
		</section>
	</div>
</div>

<style>
	.tides-page { padding: 1rem; max-width: 1400px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }

	.tides-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }

	/* Current Conditions */
	.conditions-display { display: flex; gap: 2rem; align-items: center; }
	.tide-now { display: flex; align-items: center; gap: 1rem; }
	.tide-visual { display: flex; gap: 0.5rem; }
	.tide-bar { width: 24px; height: 80px; background: var(--color-bg-tertiary); border-radius: 4px; position: relative; overflow: hidden; }
	.tide-level { position: absolute; bottom: 0; width: 100%; background: linear-gradient(to top, #0066cc, #00aaff); border-radius: 0 0 4px 4px; }
	.tide-marker { position: absolute; left: -4px; right: -4px; height: 3px; background: var(--color-accent); border-radius: 2px; }
	.tide-scale { display: flex; flex-direction: column; justify-content: space-between; font-size: 0.625rem; color: var(--color-text-secondary); }
	.tide-info { display: flex; flex-direction: column; gap: 0.25rem; }
	.tide-info .height { font-size: 1.5rem; font-weight: bold; font-family: monospace; }
	.tide-info .state { font-size: 0.875rem; }
	.state.rising { color: var(--color-accent); }
	.state.falling { color: var(--color-success); }
	.next-event { display: flex; flex-direction: column; align-items: center; padding: 0.75rem; background: var(--color-bg-primary); border-radius: 0.5rem; }
	.next-event .label { font-size: 0.75rem; color: var(--color-text-secondary); text-transform: uppercase; }
	.next-event .time { font-size: 1.25rem; font-weight: bold; font-family: monospace; }
	.next-event .countdown { font-size: 0.75rem; color: var(--color-success); }
	.next-event .height { font-size: 0.875rem; color: var(--color-accent); }

	/* Graph */
	.graph-card { grid-column: span 2; }
	.tide-graph { background: var(--color-bg-primary); border-radius: 0.25rem; padding: 0.5rem; }
	.tide-graph svg { width: 100%; height: 150px; }

	/* Events */
	.events-list, .currents-list { display: flex; flex-direction: column; gap: 0.25rem; }
	.event-row, .current-row { display: grid; grid-template-columns: 70px 60px 100px 60px; gap: 0.5rem; padding: 0.5rem; background: var(--color-bg-primary); border-radius: 0.25rem; font-size: 0.875rem; }
	.event-row.past, .current-row.past { opacity: 0.5; }
	.event-type, .current-type { font-weight: 500; text-transform: capitalize; }
	.event-time, .current-time { font-family: monospace; }
	.event-date { color: var(--color-text-secondary); font-size: 0.75rem; }
	.event-height { text-align: right; font-family: monospace; }
	.current-velocity { font-family: monospace; }
	.current-dir { color: var(--color-text-secondary); text-align: right; }

	/* Stations */
	.stations-list { display: flex; flex-direction: column; gap: 0.25rem; }
	.station-row { display: flex; justify-content: space-between; padding: 0.5rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); border-radius: 0.25rem; cursor: pointer; width: 100%; text-align: left; }
	.station-row:hover { border-color: var(--color-accent); }
	.station-row.selected { border-color: var(--color-accent); background: var(--color-bg-secondary); }
	.station-name { font-size: 0.875rem; }
	.station-distance { font-size: 0.75rem; color: var(--color-text-secondary); }

	/* Currents Display */
	.current-display { display: flex; justify-content: center; margin-bottom: 1rem; }
	.current-now { display: flex; align-items: center; gap: 1rem; padding: 1rem; background: var(--color-bg-primary); border-radius: 0.5rem; }
	.current-arrow { font-size: 2rem; transition: transform 0.3s; }
	.current-info { display: flex; flex-direction: column; }
	.current-info .velocity { font-size: 1.5rem; font-weight: bold; font-family: monospace; }
	.current-info .type { text-transform: uppercase; font-size: 0.75rem; }

	@media (max-width: 1000px) {
		.tides-grid { grid-template-columns: 1fr 1fr; }
		.graph-card { grid-column: span 2; }
	}
	@media (max-width: 700px) {
		.tides-grid { grid-template-columns: 1fr; }
		.graph-card { grid-column: span 1; }
	}
</style>
