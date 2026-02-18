<script lang="ts">
	import { onMount } from 'svelte';

	let documents: any[] = [];
	let categories = ['passports', 'registration', 'insurance', 'certificates', 'clearance'];
	let selectedCategory = 'all';

	onMount(async () => {
		const res = await fetch('/api/documents');
		if (res.ok) documents = await res.json();
	});

	$: filteredDocs = selectedCategory === 'all'
		? documents
		: documents.filter(d => d.category === selectedCategory);

	$: expiringDocs = documents.filter(d => {
		if (!d.expiryDate) return false;
		const days = (new Date(d.expiryDate).getTime() - Date.now()) / (1000 * 60 * 60 * 24);
		return days <= 90 && days > 0;
	});
</script>

<svelte:head>
	<title>Documents - OpenHelm</title>
</svelte:head>

<div class="documents-page">
	<header>
		<h1>📁 Document Vault</h1>
		<button class="btn">+ Add Document</button>
	</header>

	{#if expiringDocs.length > 0}
		<div class="expiry-alert">
			⚠️ {expiringDocs.length} documents expiring within 90 days
		</div>
	{/if}

	<div class="categories">
		<button class:active={selectedCategory === 'all'} on:click={() => selectedCategory = 'all'}>All</button>
		{#each categories as cat}
			<button class:active={selectedCategory === cat} on:click={() => selectedCategory = cat}>
				{cat.charAt(0).toUpperCase() + cat.slice(1)}
			</button>
		{/each}
	</div>

	<div class="documents">
		{#if filteredDocs.length === 0}
			<div class="empty">No documents in this category</div>
		{:else}
			{#each filteredDocs as doc}
				<div class="document" class:expiring={doc.daysUntilExpiry <= 90}>
					<div class="doc-icon">📄</div>
					<div class="doc-info">
						<span class="name">{doc.name}</span>
						<span class="category">{doc.category}</span>
						{#if doc.expiryDate}
							<span class="expiry">Expires: {new Date(doc.expiryDate).toLocaleDateString()}</span>
						{/if}
					</div>
					<div class="doc-actions">
						<button>👁️</button>
						<button>📥</button>
					</div>
				</div>
			{/each}
		{/if}
	</div>

	<div class="quick-access">
		<h2>Quick Access</h2>
		<div class="shortcuts">
			<a href="/voyage/clearance" class="shortcut">
				<span class="icon">🛃</span>
				<span>Clearance Checklist</span>
			</a>
			<a href="/voyage/cruising" class="shortcut">
				<span class="icon">🗺️</span>
				<span>Cruising Permits</span>
			</a>
		</div>
	</div>
</div>

<style>
	.documents-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.btn { padding: 0.5rem 1rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; }
	.expiry-alert { background: #ff9900; color: black; padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; }
	.categories { display: flex; gap: 0.5rem; margin-bottom: 1rem; flex-wrap: wrap; }
	.categories button { padding: 0.5rem 1rem; background: #333; border: none; border-radius: 0.5rem; color: white; cursor: pointer; }
	.categories button.active { background: #0066ff; }
	.documents { display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem; }
	.document { display: flex; align-items: center; gap: 1rem; padding: 1rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; }
	.document.expiring { border-left: 3px solid #ff9900; }
	.doc-icon { font-size: 2rem; }
	.doc-info { flex: 1; display: flex; flex-direction: column; }
	.name { font-weight: bold; }
	.category { font-size: 0.8rem; opacity: 0.7; }
	.expiry { font-size: 0.8rem; color: #ff9900; }
	.doc-actions button { padding: 0.5rem; background: #333; border: none; border-radius: 0.25rem; cursor: pointer; margin-left: 0.25rem; }
	.empty { text-align: center; opacity: 0.5; padding: 2rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; }
	.quick-access { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; }
	.shortcuts { display: flex; gap: 1rem; }
	.shortcut { display: flex; align-items: center; gap: 0.5rem; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.shortcut .icon { font-size: 1.5rem; }
</style>
