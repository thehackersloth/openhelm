<script lang="ts">
	import { onMount } from 'svelte';

	let destinations: any[] = [];
	let search = '';
	let selectedRegion = 'all';

	const regions = ['Caribbean', 'Mediterranean', 'Pacific', 'Atlantic', 'Indian Ocean'];

	onMount(async () => {
		const res = await fetch('/api/cruising/destinations');
		if (res.ok) destinations = await res.json();
	});

	$: filtered = destinations.filter(d => {
		const matchesSearch = d.name.toLowerCase().includes(search.toLowerCase());
		const matchesRegion = selectedRegion === 'all' || d.region === selectedRegion;
		return matchesSearch && matchesRegion;
	});
</script>

<svelte:head>
	<title>Cruising Guide - OpenHelm</title>
</svelte:head>

<div class="cruising-page">
	<header>
		<h1>🗺️ Cruising Guide</h1>
		<span class="offline-badge">📴 Offline Ready</span>
	</header>

	<div class="search-bar">
		<input type="text" placeholder="Search destinations..." bind:value={search} />
		<select bind:value={selectedRegion}>
			<option value="all">All Regions</option>
			{#each regions as region}
				<option value={region}>{region}</option>
			{/each}
		</select>
	</div>

	<div class="grid">
		<div class="card stats">
			<h2>Database Stats</h2>
			<div class="stat-grid">
				<div class="stat">
					<span class="value">{destinations.length}</span>
					<span class="label">Destinations</span>
				</div>
				<div class="stat">
					<span class="value">--</span>
					<span class="label">Anchorages</span>
				</div>
				<div class="stat">
					<span class="value">--</span>
					<span class="label">Marinas</span>
				</div>
			</div>
			<button>🔄 Sync Database</button>
		</div>

		<div class="card destinations">
			<h2>Destinations</h2>
			{#if filtered.length === 0}
				<p class="empty">No destinations found</p>
			{:else}
				{#each filtered.slice(0, 10) as dest}
					<a href="/voyage/cruising/{dest.id}" class="destination">
						<span class="name">{dest.name}</span>
						<span class="country">{dest.country}</span>
						<span class="type">{dest.type}</span>
					</a>
				{/each}
			{/if}
		</div>
	</div>

	<div class="sections">
		<a href="/voyage/cruising/anchorages" class="section">
			<span class="icon">⚓</span>
			<span class="title">Anchorages</span>
			<span class="desc">Find safe anchorages worldwide</span>
		</a>
		<a href="/voyage/cruising/marinas" class="section">
			<span class="icon">🏗️</span>
			<span class="title">Marinas</span>
			<span class="desc">Marina info and availability</span>
		</a>
		<a href="/voyage/cruising/formalities" class="section">
			<span class="icon">🛃</span>
			<span class="title">Entry Formalities</span>
			<span class="desc">Customs and immigration info</span>
		</a>
		<a href="/voyage/cruising/hazards" class="section">
			<span class="icon">⚠️</span>
			<span class="title">Hazards</span>
			<span class="desc">Navigation hazards and warnings</span>
		</a>
	</div>
</div>

<style>
	.cruising-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.offline-badge { padding: 0.5rem 1rem; background: #00cc66; color: white; border-radius: 0.5rem; }
	.search-bar { display: flex; gap: 1rem; margin-bottom: 1rem; }
	input { flex: 1; padding: 0.75rem; background: #333; border: none; border-radius: 0.5rem; color: white; }
	select { padding: 0.75rem; background: #333; border: none; border-radius: 0.5rem; color: white; }
	.grid { display: grid; grid-template-columns: 300px 1fr; gap: 1rem; margin-bottom: 1rem; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.stat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5rem; margin-bottom: 1rem; }
	.stat { text-align: center; }
	.stat .value { display: block; font-size: 1.5rem; font-weight: bold; }
	.stat .label { font-size: 0.7rem; opacity: 0.7; }
	button { width: 100%; padding: 0.75rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; }
	.destination { display: flex; justify-content: space-between; padding: 0.75rem; background: rgba(255,255,255,0.05); border-radius: 0.25rem; margin-bottom: 0.5rem; text-decoration: none; color: inherit; }
	.destination .name { font-weight: bold; }
	.destination .country { opacity: 0.7; }
	.destination .type { font-size: 0.8rem; opacity: 0.5; }
	.empty { text-align: center; opacity: 0.5; }
	.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; }
	.section { display: flex; flex-direction: column; align-items: center; padding: 1.5rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; text-align: center; }
	.section .icon { font-size: 2rem; margin-bottom: 0.5rem; }
	.section .title { font-weight: bold; margin-bottom: 0.25rem; }
	.section .desc { font-size: 0.8rem; opacity: 0.7; }
</style>
