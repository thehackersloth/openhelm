<script lang="ts">
	import { onMount } from 'svelte';

	let items: any[] = [];
	let categories: string[] = [];
	let selectedCategory = 'all';
	let search = '';
	let lowStock: any[] = [];

	onMount(async () => {
		const res = await fetch('/api/inventory');
		if (res.ok) {
			const data = await res.json();
			items = data.items || [];
			categories = [...new Set(items.map(i => i.category))];
			lowStock = items.filter(i => i.quantity <= i.minQuantity);
		}
	});

	$: filteredItems = items.filter(item => {
		const matchesCategory = selectedCategory === 'all' || item.category === selectedCategory;
		const matchesSearch = item.name.toLowerCase().includes(search.toLowerCase());
		return matchesCategory && matchesSearch;
	});
</script>

<svelte:head>
	<title>Inventory - OpenHelm</title>
</svelte:head>

<div class="inventory-page">
	<header>
		<h1>📦 Inventory</h1>
		<a href="/ship/inventory/add" class="btn">+ Add Item</a>
	</header>

	{#if lowStock.length > 0}
		<div class="low-stock-alert">
			⚠️ {lowStock.length} items low on stock
		</div>
	{/if}

	<div class="controls">
		<input type="text" placeholder="Search..." bind:value={search} />
		<select bind:value={selectedCategory}>
			<option value="all">All Categories</option>
			{#each categories as cat}
				<option value={cat}>{cat}</option>
			{/each}
		</select>
	</div>

	<div class="categories">
		<a href="/ship/inventory/provisions" class="category">
			<span class="icon">🥫</span>
			<span>Provisions</span>
		</a>
		<a href="/ship/inventory/spares" class="category">
			<span class="icon">🔩</span>
			<span>Spares</span>
		</a>
		<a href="/ship/inventory/safety" class="category">
			<span class="icon">🛟</span>
			<span>Safety</span>
		</a>
		<a href="/ship/inventory/tools" class="category">
			<span class="icon">🛠️</span>
			<span>Tools</span>
		</a>
	</div>

	<div class="items">
		<table>
			<thead>
				<tr>
					<th>Item</th>
					<th>Category</th>
					<th>Qty</th>
					<th>Location</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each filteredItems as item}
					<tr class:low={item.quantity <= item.minQuantity}>
						<td>{item.name}</td>
						<td>{item.category}</td>
						<td>{item.quantity} {item.unit}</td>
						<td>{item.location}</td>
						<td>
							<button class="small">-</button>
							<button class="small">+</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
</div>

<style>
	.inventory-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.btn { padding: 0.5rem 1rem; background: #0066ff; color: white; text-decoration: none; border-radius: 0.5rem; }
	.low-stock-alert { background: #ff9900; color: black; padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; }
	.controls { display: flex; gap: 1rem; margin-bottom: 1rem; }
	input, select { padding: 0.5rem; background: #333; border: none; border-radius: 0.25rem; color: white; }
	input { flex: 1; }
	.categories { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.5rem; margin-bottom: 1rem; }
	.category { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.category .icon { font-size: 2rem; }
	.items { background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; overflow: hidden; }
	table { width: 100%; border-collapse: collapse; }
	th, td { padding: 0.75rem; text-align: left; border-bottom: 1px solid rgba(255,255,255,0.1); }
	th { background: rgba(0,0,0,0.2); }
	tr.low { background: rgba(255,150,0,0.1); }
	button.small { padding: 0.25rem 0.5rem; background: #333; border: none; border-radius: 0.25rem; color: white; cursor: pointer; margin: 0 0.1rem; }
</style>
