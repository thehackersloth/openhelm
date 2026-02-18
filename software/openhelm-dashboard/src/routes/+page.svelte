<script>
	import { onMount } from 'svelte';
	import Gauge from '$lib/components/Gauge.svelte';
	import { signalkStore } from '$lib/stores/signalk.js';

	// Placeholder data - will be replaced by Signal K store
	let position = { lat: 37.8199, lon: -122.4783 };
	let speed = 6.2;
	let heading = 245;
	let depth = 12.4;
	let windSpeed = 14.5;
	let windAngle = 42;
	let waterTemp = 15.2;

	// Simulated data updates for demo
	onMount(() => {
		const interval = setInterval(() => {
			speed = Math.max(0, speed + (Math.random() - 0.5) * 0.4);
			heading = (heading + (Math.random() - 0.5) * 2 + 360) % 360;
			depth = Math.max(1, depth + (Math.random() - 0.5) * 0.2);
			windSpeed = Math.max(0, windSpeed + (Math.random() - 0.5) * 0.5);
			windAngle = (windAngle + (Math.random() - 0.5) * 3 + 360) % 360;
		}, 1000);

		return () => clearInterval(interval);
	});

	function formatCoord(value, type) {
		const abs = Math.abs(value);
		const deg = Math.floor(abs);
		const min = ((abs - deg) * 60).toFixed(3);
		const dir = type === 'lat'
			? (value >= 0 ? 'N' : 'S')
			: (value >= 0 ? 'E' : 'W');
		return `${deg}° ${min}' ${dir}`;
	}
</script>

<svelte:head>
	<title>Dashboard - OpenHelm</title>
</svelte:head>

<div class="dashboard">
	<div class="dashboard-header">
		<h1>Dashboard</h1>
		<div class="time-display">
			{new Date().toLocaleTimeString('en-US', { hour12: false })} UTC
		</div>
	</div>

	<!-- Position Card -->
	<section class="card position-card">
		<div class="card-header">
			<h2 class="card-title">Position</h2>
			<span class="gps-status">
				<span class="status-indicator status-online"></span>
				GPS Fixed
			</span>
		</div>
		<div class="position-grid">
			<div class="coord">
				<span class="value-label">Latitude</span>
				<span class="value-display coord-value">{formatCoord(position.lat, 'lat')}</span>
			</div>
			<div class="coord">
				<span class="value-label">Longitude</span>
				<span class="value-display coord-value">{formatCoord(position.lon, 'lon')}</span>
			</div>
		</div>
	</section>

	<!-- Speed & Heading -->
	<div class="gauge-row">
		<section class="card gauge-card">
			<div class="card-header">
				<h2 class="card-title">Speed</h2>
			</div>
			<Gauge
				value={speed}
				max={20}
				unit="kts"
				label="SOG"
			/>
		</section>

		<section class="card gauge-card">
			<div class="card-header">
				<h2 class="card-title">Heading</h2>
			</div>
			<Gauge
				value={heading}
				max={360}
				unit="°"
				label="COG"
				isCompass={true}
			/>
		</section>
	</div>

	<!-- Quick Status Cards -->
	<div class="status-grid">
		<section class="card status-card">
			<div class="status-icon depth">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M12 2v20M2 12h20M6 6l12 12M18 6L6 18"></path>
				</svg>
			</div>
			<div class="status-info">
				<span class="value-label">Depth</span>
				<span class="value-display small">{depth.toFixed(1)}<span class="value-unit">m</span></span>
			</div>
		</section>

		<section class="card status-card">
			<div class="status-icon wind">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M9.59 4.59A2 2 0 1 1 11 8H2m10.59 11.41A2 2 0 1 0 14 16H2m15.73-8.27A2.5 2.5 0 1 1 19.5 12H2"></path>
				</svg>
			</div>
			<div class="status-info">
				<span class="value-label">Wind</span>
				<span class="value-display small">{windSpeed.toFixed(1)}<span class="value-unit">kts</span></span>
				<span class="status-sub">{windAngle.toFixed(0)}° apparent</span>
			</div>
		</section>

		<section class="card status-card">
			<div class="status-icon temp">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"></path>
				</svg>
			</div>
			<div class="status-info">
				<span class="value-label">Water Temp</span>
				<span class="value-display small">{waterTemp.toFixed(1)}<span class="value-unit">°C</span></span>
			</div>
		</section>

		<section class="card status-card">
			<div class="status-icon autopilot">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<circle cx="12" cy="12" r="10"></circle>
					<polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"></polygon>
				</svg>
			</div>
			<div class="status-info">
				<span class="value-label">Autopilot</span>
				<span class="value-display small status-standby">Standby</span>
			</div>
		</section>
	</div>

	<!-- System Status Summary -->
	<section class="card system-summary">
		<div class="card-header">
			<h2 class="card-title">System Status</h2>
			<a href="/system" class="view-all">View All</a>
		</div>
		<div class="system-grid">
			<div class="system-item">
				<span class="status-indicator status-online"></span>
				<span class="system-name">Nav Node</span>
			</div>
			<div class="system-item">
				<span class="status-indicator status-online"></span>
				<span class="system-name">Net Node</span>
			</div>
			<div class="system-item">
				<span class="status-indicator status-online"></span>
				<span class="system-name">NAS Node</span>
			</div>
			<div class="system-item">
				<span class="status-indicator status-warning"></span>
				<span class="system-name">AI Node</span>
			</div>
		</div>
	</section>
</div>

<style>
	.dashboard {
		display: flex;
		flex-direction: column;
		gap: 1rem;
		max-width: 1200px;
		margin: 0 auto;
	}

	.dashboard-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 0.5rem;
	}

	.dashboard-header h1 {
		font-size: 1.5rem;
		font-weight: 600;
	}

	.time-display {
		font-family: var(--font-mono);
		font-size: 0.875rem;
		color: var(--color-text-secondary);
	}

	.position-card .position-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 1rem;
	}

	.coord-value {
		font-size: 1.25rem;
	}

	.gps-status {
		display: flex;
		align-items: center;
		font-size: 0.75rem;
		color: var(--color-success);
	}

	.gauge-row {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 1rem;
	}

	.gauge-card {
		display: flex;
		flex-direction: column;
	}

	.status-grid {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 1rem;
	}

	.status-card {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.status-icon {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 48px;
		height: 48px;
		border-radius: var(--radius-md);
		flex-shrink: 0;
	}

	.status-icon.depth {
		background-color: rgba(88, 166, 255, 0.15);
		color: var(--color-accent);
	}

	.status-icon.wind {
		background-color: rgba(63, 185, 80, 0.15);
		color: var(--color-success);
	}

	.status-icon.temp {
		background-color: rgba(210, 153, 34, 0.15);
		color: var(--color-warning);
	}

	.status-icon.autopilot {
		background-color: rgba(139, 148, 158, 0.15);
		color: var(--color-text-secondary);
	}

	.status-info {
		display: flex;
		flex-direction: column;
	}

	.value-display.small {
		font-size: 1.5rem;
	}

	.status-sub {
		font-size: 0.75rem;
		color: var(--color-text-muted);
	}

	.status-standby {
		font-size: 1rem;
		color: var(--color-text-secondary);
	}

	.system-summary .system-grid {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 0.75rem;
	}

	.system-item {
		display: flex;
		align-items: center;
		padding: 0.5rem;
		background-color: var(--color-bg-secondary);
		border-radius: var(--radius-sm);
	}

	.system-name {
		font-size: 0.875rem;
	}

	.view-all {
		font-size: 0.75rem;
		color: var(--color-accent);
	}

	@media (min-width: 640px) {
		.status-grid {
			grid-template-columns: repeat(4, 1fr);
		}

		.system-summary .system-grid {
			grid-template-columns: repeat(4, 1fr);
		}

		.coord-value {
			font-size: 1.5rem;
		}
	}

	@media (min-width: 1024px) {
		.dashboard {
			display: grid;
			grid-template-columns: repeat(2, 1fr);
			grid-template-rows: auto auto auto auto;
		}

		.dashboard-header {
			grid-column: 1 / -1;
		}

		.position-card {
			grid-column: 1 / -1;
		}

		.gauge-row {
			grid-column: 1 / -1;
		}

		.status-grid {
			grid-column: 1 / -1;
		}

		.system-summary {
			grid-column: 1 / -1;
		}
	}
</style>
