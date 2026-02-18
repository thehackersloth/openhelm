<script lang="ts">
	import { onMount } from 'svelte';

	let entries: any[] = [];
	let newEntry = { type: 'position', notes: '' };

	const entryTypes = [
		{ id: 'position', name: '📍 Position' },
		{ id: 'weather', name: '🌤️ Weather' },
		{ id: 'sail', name: '⛵ Sail Change' },
		{ id: 'watch', name: '👁️ Watch Change' },
		{ id: 'event', name: '📝 Event' },
		{ id: 'maintenance', name: '🔧 Maintenance' },
	];

	onMount(async () => {
		const res = await fetch('/api/voyage/log');
		if (res.ok) {
			entries = await res.json();
		}
	});

	async function addEntry() {
		await fetch('/api/voyage/log', {
			method: 'POST',
			body: JSON.stringify(newEntry),
			headers: { 'Content-Type': 'application/json' }
		});
		newEntry = { type: 'position', notes: '' };
		// Refresh entries
		const res = await fetch('/api/voyage/log');
		if (res.ok) entries = await res.json();
	}

	async function autoLog() {
		await fetch('/api/voyage/log/auto', { method: 'POST' });
		const res = await fetch('/api/voyage/log');
		if (res.ok) entries = await res.json();
	}
</script>

<svelte:head>
	<title>Ship's Log - OpenHelm</title>
</svelte:head>

<div class="log-page">
	<header>
		<h1>📔 Ship's Log</h1>
		<button on:click={autoLog}>📍 Auto Log Position</button>
	</header>

	<div class="new-entry">
		<h2>New Entry</h2>
		<div class="form">
			<select bind:value={newEntry.type}>
				{#each entryTypes as type}
					<option value={type.id}>{type.name}</option>
				{/each}
			</select>
			<textarea bind:value={newEntry.notes} placeholder="Notes..."></textarea>
			<button on:click={addEntry}>Add Entry</button>
		</div>
	</div>

	<div class="entries">
		<h2>Log Entries</h2>
		{#if entries.length === 0}
			<p class="empty">No log entries yet</p>
		{:else}
			{#each entries as entry}
				<div class="entry">
					<div class="entry-header">
						<span class="time">{new Date(entry.timestamp).toLocaleString()}</span>
						<span class="type">{entry.type}</span>
					</div>
					{#if entry.position}
						<div class="position">
							📍 {entry.position.lat.toFixed(4)}°, {entry.position.lon.toFixed(4)}°
						</div>
					{/if}
					{#if entry.weather}
						<div class="weather">
							💨 {entry.weather.windSpeed} kts {entry.weather.windDir} |
							🌡️ {entry.weather.temp}°C |
							📊 {entry.weather.pressure} hPa
						</div>
					{/if}
					{#if entry.notes}
						<div class="notes">{entry.notes}</div>
					{/if}
				</div>
			{/each}
		{/if}
	</div>
</div>

<style>
	.log-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	button { padding: 0.5rem 1rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; }
	.new-entry { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; }
	.form { display: flex; gap: 0.5rem; flex-wrap: wrap; }
	select { padding: 0.5rem; background: #333; border: none; border-radius: 0.25rem; color: white; }
	textarea { flex: 1; min-width: 200px; padding: 0.5rem; background: #333; border: none; border-radius: 0.25rem; color: white; resize: vertical; }
	.entries { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	.empty { opacity: 0.5; text-align: center; }
	.entry { padding: 1rem; border-bottom: 1px solid rgba(255,255,255,0.1); }
	.entry:last-child { border-bottom: none; }
	.entry-header { display: flex; justify-content: space-between; margin-bottom: 0.5rem; }
	.time { opacity: 0.7; }
	.type { background: #333; padding: 0.25rem 0.5rem; border-radius: 0.25rem; font-size: 0.8rem; }
	.position, .weather { font-size: 0.9rem; opacity: 0.8; margin-bottom: 0.25rem; }
	.notes { margin-top: 0.5rem; }
</style>
