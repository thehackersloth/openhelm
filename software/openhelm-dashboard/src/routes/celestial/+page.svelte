<script lang="ts">
	import { onMount } from 'svelte';

	let currentTime = new Date();
	let position = { lat: 0, lon: 0 };
	let sights: any[] = [];
	let celestialBodies = [
		{ name: 'Sun', symbol: '☀️', altitude: 45.2, azimuth: 180 },
		{ name: 'Moon', symbol: '🌙', altitude: -12, azimuth: 45 },
		{ name: 'Polaris', symbol: '⭐', altitude: 35.5, azimuth: 0 },
		{ name: 'Venus', symbol: '🌟', altitude: 22, azimuth: 270 },
	];

	onMount(() => {
		const interval = setInterval(() => currentTime = new Date(), 1000);
		return () => clearInterval(interval);
	});

	function takeSight(body: string) {
		const altitude = prompt(`Enter observed altitude for ${body} (degrees):`);
		if (altitude) {
			sights = [...sights, {
				body,
				altitude: parseFloat(altitude),
				time: new Date().toISOString(),
			}];
		}
	}

	function computePosition() {
		if (sights.length < 2) {
			alert('Need at least 2 sights to compute position');
			return;
		}
		// Would call backend for actual computation
		fetch('/api/celestial/compute', {
			method: 'POST',
			body: JSON.stringify({ sights }),
			headers: { 'Content-Type': 'application/json' }
		});
	}
</script>

<svelte:head>
	<title>Celestial Navigation - OpenHelm</title>
</svelte:head>

<div class="celestial-page">
	<header>
		<h1>⭐ Celestial Navigation</h1>
		<div class="time">
			<span class="utc">UTC: {currentTime.toUTCString()}</span>
		</div>
	</header>

	<div class="grid">
		<div class="card almanac">
			<h2>Celestial Bodies</h2>
			<div class="body-list">
				{#each celestialBodies as body}
					<div class="body" class:visible={body.altitude > 0}>
						<span class="symbol">{body.symbol}</span>
						<div class="info">
							<span class="name">{body.name}</span>
							<span class="coords">
								Alt: {body.altitude.toFixed(1)}° | Az: {body.azimuth.toFixed(1)}°
							</span>
						</div>
						<button on:click={() => takeSight(body.name)}>📐 Sight</button>
					</div>
				{/each}
			</div>
		</div>

		<div class="card sights">
			<h2>Recorded Sights</h2>
			{#if sights.length === 0}
				<p class="empty">No sights recorded</p>
			{:else}
				{#each sights as sight}
					<div class="sight">
						<span class="body">{sight.body}</span>
						<span class="alt">{sight.altitude}°</span>
						<span class="time">{new Date(sight.time).toLocaleTimeString()}</span>
					</div>
				{/each}
			{/if}
			<button on:click={computePosition} disabled={sights.length < 2}>
				🧮 Compute Position
			</button>
		</div>

		<div class="card position">
			<h2>Computed Position</h2>
			<div class="coords">
				<div class="coord">
					<span class="label">Latitude</span>
					<span class="value">{position.lat.toFixed(4)}°</span>
				</div>
				<div class="coord">
					<span class="label">Longitude</span>
					<span class="value">{position.lon.toFixed(4)}°</span>
				</div>
			</div>
			<p class="note">GPS-independent position fix</p>
		</div>

		<div class="card tools">
			<h2>Tools</h2>
			<a href="/celestial/almanac" class="tool">
				<span class="icon">📖</span>
				<span>Nautical Almanac</span>
			</a>
			<a href="/celestial/tables" class="tool">
				<span class="icon">📊</span>
				<span>Sight Reduction Tables</span>
			</a>
			<a href="/celestial/star-finder" class="tool">
				<span class="icon">🔭</span>
				<span>Star Finder</span>
			</a>
			<a href="/celestial/practice" class="tool">
				<span class="icon">📝</span>
				<span>Practice Mode</span>
			</a>
		</div>
	</div>
</div>

<style>
	.celestial-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.time { font-family: monospace; }
	.utc { display: block; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.body-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.body { display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; opacity: 0.5; }
	.body.visible { opacity: 1; }
	.symbol { font-size: 1.5rem; }
	.info { flex: 1; display: flex; flex-direction: column; }
	.name { font-weight: bold; }
	.coords { font-size: 0.8rem; opacity: 0.7; font-family: monospace; }
	.body button { padding: 0.5rem 1rem; background: #0066ff; border: none; border-radius: 0.5rem; color: white; cursor: pointer; }
	.empty { text-align: center; opacity: 0.5; }
	.sight { display: flex; justify-content: space-between; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.25rem; margin-bottom: 0.25rem; }
	.sights button { width: 100%; padding: 0.75rem; background: #00cc66; border: none; border-radius: 0.5rem; color: white; cursor: pointer; margin-top: 1rem; }
	.sights button:disabled { opacity: 0.5; cursor: not-allowed; }
	.position .coords { display: flex; gap: 2rem; margin-bottom: 1rem; }
	.coord { display: flex; flex-direction: column; align-items: center; }
	.coord .label { font-size: 0.8rem; opacity: 0.7; }
	.coord .value { font-size: 1.5rem; font-weight: bold; font-family: monospace; }
	.note { font-size: 0.8rem; opacity: 0.7; text-align: center; margin: 0; }
	.tools { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.5rem; }
	.tools h2 { grid-column: span 2; }
	.tool { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.tool .icon { font-size: 1.5rem; }
</style>
