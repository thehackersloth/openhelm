<script lang="ts">
	let voyageStats = {
		currentPassage: 'Caribbean Crossing',
		daysAtSea: 12,
		distanceRemaining: 450,
		eta: '2024-02-20'
	};
</script>

<svelte:head>
	<title>Voyage - OpenHelm</title>
</svelte:head>

<div class="voyage-page">
	<header>
		<h1>🗺️ Voyage Planning</h1>
	</header>

	{#if voyageStats.currentPassage}
		<div class="current-passage">
			<h2>Current Passage: {voyageStats.currentPassage}</h2>
			<div class="passage-stats">
				<div class="stat">
					<span class="value">{voyageStats.daysAtSea}</span>
					<span class="label">Days at Sea</span>
				</div>
				<div class="stat">
					<span class="value">{voyageStats.distanceRemaining}</span>
					<span class="label">NM Remaining</span>
				</div>
				<div class="stat">
					<span class="value">{voyageStats.eta}</span>
					<span class="label">ETA</span>
				</div>
			</div>
		</div>
	{/if}

	<div class="sections">
		<a href="/voyage/documents" class="section">
			<span class="icon">📁</span>
			<span class="title">Document Vault</span>
			<span class="desc">Passports, registration, insurance</span>
		</a>
		<a href="/voyage/cruising" class="section">
			<span class="icon">🗺️</span>
			<span class="title">Cruising Guide</span>
			<span class="desc">Destinations, anchorages, marinas</span>
		</a>
		<a href="/voyage/clearance" class="section">
			<span class="icon">🛃</span>
			<span class="title">Clearance Helper</span>
			<span class="desc">Entry/exit formalities by country</span>
		</a>
		<a href="/voyage/planning" class="section">
			<span class="icon">📍</span>
			<span class="title">Passage Planning</span>
			<span class="desc">Plan routes and waypoints</span>
		</a>
	</div>
</div>

<style>
	.voyage-page { padding: 1rem; }
	header { margin-bottom: 1rem; }
	h1 { margin: 0; }
	.current-passage { background: var(--card-bg, #1a1a2e); padding: 1.5rem; border-radius: 0.5rem; margin-bottom: 1.5rem; }
	.current-passage h2 { margin: 0 0 1rem 0; }
	.passage-stats { display: flex; gap: 2rem; }
	.stat { display: flex; flex-direction: column; align-items: center; }
	.stat .value { font-size: 1.5rem; font-weight: bold; }
	.stat .label { font-size: 0.8rem; opacity: 0.7; }
	.sections { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; }
	.section { display: flex; flex-direction: column; align-items: center; padding: 2rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; text-align: center; transition: transform 0.2s; }
	.section:hover { transform: translateY(-2px); }
	.section .icon { font-size: 3rem; margin-bottom: 0.5rem; }
	.section .title { font-size: 1.2rem; font-weight: bold; }
	.section .desc { font-size: 0.9rem; opacity: 0.7; margin-top: 0.5rem; }
</style>
