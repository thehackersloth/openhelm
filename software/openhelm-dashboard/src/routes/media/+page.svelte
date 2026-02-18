<script lang="ts">
	import { onMount } from 'svelte';

	let library = {
		movies: [],
		music: [],
		audiobooks: [],
		podcasts: []
	};
	let nowPlaying: any = null;
	let storageUsed = 0;
	let storageTotal = 500;

	onMount(async () => {
		const res = await fetch('/api/media/library');
		if (res.ok) {
			const data = await res.json();
			library = data.library || library;
			storageUsed = data.storageUsed || 0;
			storageTotal = data.storageTotal || 500;
		}
	});
</script>

<svelte:head>
	<title>Media - OpenHelm</title>
</svelte:head>

<div class="media-page">
	<header>
		<h1>🎬 Media Center</h1>
		<div class="storage">
			💾 {storageUsed} / {storageTotal} GB
		</div>
	</header>

	{#if nowPlaying}
		<div class="now-playing">
			<div class="artwork">🎵</div>
			<div class="info">
				<span class="title">{nowPlaying.title}</span>
				<span class="artist">{nowPlaying.artist}</span>
			</div>
			<div class="controls">
				<button>⏮️</button>
				<button>⏯️</button>
				<button>⏭️</button>
			</div>
		</div>
	{/if}

	<div class="categories">
		<a href="/media/movies" class="category">
			<span class="icon">🎬</span>
			<span class="name">Movies</span>
			<span class="count">{library.movies.length}</span>
		</a>
		<a href="/media/music" class="category">
			<span class="icon">🎵</span>
			<span class="name">Music</span>
			<span class="count">{library.music.length}</span>
		</a>
		<a href="/media/audiobooks" class="category">
			<span class="icon">📚</span>
			<span class="name">Audiobooks</span>
			<span class="count">{library.audiobooks.length}</span>
		</a>
		<a href="/media/podcasts" class="category">
			<span class="icon">🎙️</span>
			<span class="name">Podcasts</span>
			<span class="count">{library.podcasts.length}</span>
		</a>
	</div>

	<div class="card recent">
		<h2>Recently Added</h2>
		<div class="media-list">
			<div class="media-item">
				<span class="artwork">🎬</span>
				<div class="info">
					<span class="title">Sample Movie</span>
					<span class="meta">Movie • 2h 15m</span>
				</div>
				<button>▶️</button>
			</div>
		</div>
	</div>

	<div class="card sync">
		<h2>Sync Status</h2>
		<p>Last sync: Never</p>
		<button>🔄 Sync Now</button>
		<p class="note">Sync downloads new content when on free WiFi (shore connection)</p>
	</div>
</div>

<style>
	.media-page { padding: 1rem; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	h1 { margin: 0; }
	.storage { padding: 0.5rem 1rem; background: #333; border-radius: 0.5rem; }
	.now-playing { display: flex; align-items: center; gap: 1rem; padding: 1rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; margin-bottom: 1rem; }
	.artwork { font-size: 3rem; }
	.now-playing .info { flex: 1; display: flex; flex-direction: column; }
	.title { font-weight: bold; }
	.artist { opacity: 0.7; }
	.controls button { padding: 0.5rem 1rem; background: #333; border: none; border-radius: 0.25rem; cursor: pointer; font-size: 1.2rem; }
	.categories { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; margin-bottom: 1rem; }
	.category { display: flex; flex-direction: column; align-items: center; padding: 1.5rem; background: var(--card-bg, #1a1a2e); border-radius: 0.5rem; text-decoration: none; color: inherit; }
	.category .icon { font-size: 3rem; }
	.category .name { font-weight: bold; margin-top: 0.5rem; }
	.category .count { opacity: 0.7; }
	.card { background: var(--card-bg, #1a1a2e); padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; opacity: 0.8; }
	.media-list { display: flex; flex-direction: column; gap: 0.5rem; }
	.media-item { display: flex; align-items: center; gap: 1rem; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 0.5rem; }
	.media-item .artwork { font-size: 2rem; }
	.media-item .info { flex: 1; display: flex; flex-direction: column; }
	.meta { font-size: 0.8rem; opacity: 0.7; }
	.media-item button { padding: 0.5rem 1rem; background: #0066ff; border: none; border-radius: 0.5rem; cursor: pointer; }
	.sync button { width: 100%; padding: 0.75rem; background: #0066ff; color: white; border: none; border-radius: 0.5rem; cursor: pointer; margin: 0.5rem 0; }
	.note { font-size: 0.8rem; opacity: 0.7; margin: 0; }
</style>
