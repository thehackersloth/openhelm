<script lang="ts">
	import { onMount } from 'svelte';

	let forecasts: any[] = [];
	let gribFiles: any[] = [];
	let downloading = false;
	let selectedRegion = 'atlantic';
	let selectedDays = 5;

	const regions = [
		{ id: 'atlantic', name: 'North Atlantic' },
		{ id: 'caribbean', name: 'Caribbean' },
		{ id: 'pacific', name: 'Pacific' },
		{ id: 'mediterranean', name: 'Mediterranean' },
	];

	onMount(async () => {
		const res = await fetch('/api/weather/status');
		if (res.ok) {
			const data = await res.json();
			forecasts = data.forecasts || [];
			gribFiles = data.gribFiles || [];
		}
	});

	async function downloadGrib() {
		downloading = true;
		try {
			await fetch('/api/weather/grib/download', {
				method: 'POST',
				body: JSON.stringify({ region: selectedRegion, days: selectedDays }),
				headers: { 'Content-Type': 'application/json' }
			});
		} finally {
			downloading = false;
		}
	}
</script>

<svelte:head>
	<title>Weather - OpenHelm</title>
</svelte:head>

<div class="weather-page">
	<header>
		<h1>🌤️ Weather & GRIB</h1>
		<div class="connection-status online">
			{gribFiles.length > 0 ? 'Data Available' : 'No Data'}
		</div>
	</header>

	<div class="grid">
		<div class="card current">
			<h2>Current Conditions</h2>
			<div class="conditions">
				<div class="condition">
					<span class="icon">🌡️</span>
					<span class="value">24°C</span>
					<span class="label">Temperature</span>
				</div>
				<div class="condition">
					<span class="icon">💨</span>
					<span class="value">15 kts</span>
					<span class="label">Wind</span>
				</div>
				<div class="condition">
					<span class="icon">🧭</span>
					<span class="value">NE</span>
					<span class="label">Direction</span>
				</div>
				<div class="condition">
					<span class="icon">📊</span>
					<span class="value">1015</span>
					<span class="label">Pressure (hPa)</span>
				</div>
			</div>
		</div>

		<div class="card grib">
			<h2>GRIB Download</h2>
			<div class="form">
				<label>
					Region
					<select bind:value={selectedRegion}>
						{#each regions as region}
							<option value={region.id}>{region.name}</option>
						{/each}
					</select>
				</label>
				<label>
					Days: {selectedDays}
					<input type="range" min="1" max="10" bind:value={selectedDays} />
				</label>
				<button on:click={downloadGrib} disabled={downloading}>
					{downloading ? 'Downloading...' : 'Download GRIB'}
				</button>
			</div>
		</div>

		<div class="card files">
			<h2>GRIB Files</h2>
			{#if gribFiles.length === 0}
				<p class="empty">No GRIB files downloaded</p>
			{:else}
				<ul>
					{#each gribFiles as file}
						<li>
							<span class="name">{file.name}</span>
							<span class="date">{new Date(file.date).toLocaleDateString()}</span>
							<span class="size">{(file.size / 1024).toFixed(0)} KB</span>
						</li>
					{/each}
				</ul>
			{/if}
		</div>

		<div class="card forecast">
			<h2>5-Day Forecast</h2>
			<div class="forecast-grid">
				{#each Array(5) as _, i}
					<div class="day">
						<span class="date">{new Date(Date.now() + i * 86400000).toLocaleDateString('en', { weekday: 'short' })}</span>
						<span class="icon">⛅</span>
						<span class="wind">10-15 kts</span>
						<span class="dir">NE</span>
					</div>
				{/each}
			</div>
		</div>
	</div>

	<div class="actions">
		<a href="/weather/routing" class="action-btn">🗺️ Weather Routing</a>
		<a href="/weather/tides" class="action-btn">🌊 Tides</a>
	</div>
</div>

<style>
	.weather-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.connection-status { padding: 0.5rem 1rem; border-radius: 0.5rem; background: #333; }
	.connection-status.online { background: #00cc66; color: white; }
	.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; margin-bottom: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.conditions { display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem; }
	.condition { display: flex; flex-direction: column; align-items: center; text-align: center; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; }
	.condition .icon { font-size: 2rem; }
	.condition .value { font-size: 1.5rem; font-weight: bold; }
	.condition .label { font-size: 0.8rem; opacity: 0.7; }
	.form { display: flex; flex-direction: column; gap: 1rem; }
	.form label { display: flex; flex-direction: column; gap: 0.5rem; }
	select, input[type="range"] { padding: 0.5rem; background: #333; border: none; border-radius: 0.25rem; color: white; }
	button { padding: 1rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; }
	button:disabled { opacity: 0.5; cursor: not-allowed; }
	ul { list-style: none; padding: 0; margin: 0; }
	li { display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid rgba(255,255,255,0.1); }
	.empty { opacity: 0.5; text-align: center; }
	.forecast-grid { display: flex; gap: 0.5rem; overflow-x: auto; }
	.day { display: flex; flex-direction: column; align-items: center; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; min-width: 60px; }
	.day .icon { font-size: 1.5rem; }
	.actions { display: flex; gap: 1rem; }
	.action-btn { padding: 1rem 2rem; background: #333; color: white; text-decoration: none; border-radius: 0.5rem; }
</style>
