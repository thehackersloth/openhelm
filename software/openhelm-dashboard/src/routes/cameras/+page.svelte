<script>
	import { onMount, onDestroy } from 'svelte';

	// Camera data populated from WebSocket - starts empty until real data arrives
	let cameras = [];
	let ws = null;

	let selectedCamera = null;
	let fullscreen = false;
	let gridSize = '2x2'; // 2x2, 3x3, 1x1

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => {
		ws?.close();
	});

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/cameras`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.cameras) cameras = data.cameras;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function selectCamera(camera) {
		selectedCamera = camera;
		fullscreen = true;
	}

	function closeFullscreen() {
		fullscreen = false;
		selectedCamera = null;
	}

	function toggleRecording(camera) {
		cameras = cameras.map(c =>
			c.id === camera.id ? { ...c, recording: !c.recording } : c
		);
	}

	function takeSnapshot(camera) {
		// Placeholder for snapshot functionality
		console.log('Taking snapshot of', camera.name);
	}

	function setGridSize(size) {
		gridSize = size;
	}
</script>

<svelte:head>
	<title>Cameras - OpenHelm</title>
</svelte:head>

<div class="cameras-page">
	<div class="cameras-header">
		<h1>Camera Feeds</h1>
		<div class="header-controls">
			<div class="grid-selector">
				<button
					class="grid-btn"
					class:active={gridSize === '1x1'}
					on:click={() => setGridSize('1x1')}
					title="Single view"
				>
					<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
						<rect x="3" y="3" width="18" height="18" rx="2"/>
					</svg>
				</button>
				<button
					class="grid-btn"
					class:active={gridSize === '2x2'}
					on:click={() => setGridSize('2x2')}
					title="2x2 grid"
				>
					<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
						<rect x="3" y="3" width="8" height="8" rx="1"/>
						<rect x="13" y="3" width="8" height="8" rx="1"/>
						<rect x="3" y="13" width="8" height="8" rx="1"/>
						<rect x="13" y="13" width="8" height="8" rx="1"/>
					</svg>
				</button>
				<button
					class="grid-btn"
					class:active={gridSize === '3x3'}
					on:click={() => setGridSize('3x3')}
					title="3x3 grid"
				>
					<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
						<rect x="3" y="3" width="5" height="5" rx="0.5"/>
						<rect x="9.5" y="3" width="5" height="5" rx="0.5"/>
						<rect x="16" y="3" width="5" height="5" rx="0.5"/>
						<rect x="3" y="9.5" width="5" height="5" rx="0.5"/>
						<rect x="9.5" y="9.5" width="5" height="5" rx="0.5"/>
						<rect x="16" y="9.5" width="5" height="5" rx="0.5"/>
						<rect x="3" y="16" width="5" height="5" rx="0.5"/>
						<rect x="9.5" y="16" width="5" height="5" rx="0.5"/>
						<rect x="16" y="16" width="5" height="5" rx="0.5"/>
					</svg>
				</button>
			</div>
			<div class="online-count">
				<span class="status-indicator status-online"></span>
				{cameras.filter(c => c.status === 'online').length} / {cameras.length} Online
			</div>
		</div>
	</div>

	<!-- Camera Grid -->
	<div class="camera-grid" class:grid-1x1={gridSize === '1x1'} class:grid-2x2={gridSize === '2x2'} class:grid-3x3={gridSize === '3x3'}>
		{#each cameras as camera}
			<div class="camera-card" class:offline={camera.status === 'offline'}>
				<div class="camera-feed" on:click={() => selectCamera(camera)} on:keypress={() => selectCamera(camera)} role="button" tabindex="0">
					{#if camera.status === 'online'}
						<!-- Placeholder for actual video feed -->
						<div class="feed-placeholder">
							<svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
								<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
								<circle cx="12" cy="13" r="4"></circle>
							</svg>
							<span>Live Feed</span>
						</div>
					{:else}
						<div class="feed-offline">
							<svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
								<line x1="1" y1="1" x2="23" y2="23"></line>
								<path d="M21 21H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h3m3-3h6l2 3h4a2 2 0 0 1 2 2v9.34m-7.72-2.06a4 4 0 1 1-5.56-5.56"></path>
							</svg>
							<span>Offline</span>
						</div>
					{/if}

					{#if camera.recording}
						<div class="recording-indicator">
							<span class="rec-dot"></span>
							REC
						</div>
					{/if}
				</div>

				<div class="camera-info">
					<div class="camera-name">
						<span class="status-indicator" class:status-online={camera.status === 'online'} class:status-offline={camera.status === 'offline'}></span>
						{camera.name}
					</div>
					<div class="camera-actions">
						<button
							class="action-btn"
							class:recording={camera.recording}
							on:click={() => toggleRecording(camera)}
							disabled={camera.status === 'offline'}
							title={camera.recording ? 'Stop Recording' : 'Start Recording'}
						>
							<svg width="16" height="16" viewBox="0 0 24 24" fill={camera.recording ? 'currentColor' : 'none'} stroke="currentColor" stroke-width="2">
								<circle cx="12" cy="12" r="10"></circle>
							</svg>
						</button>
						<button
							class="action-btn"
							on:click={() => takeSnapshot(camera)}
							disabled={camera.status === 'offline'}
							title="Take Snapshot"
						>
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
								<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
								<circle cx="12" cy="13" r="4"></circle>
							</svg>
						</button>
					</div>
				</div>
			</div>
		{/each}
	</div>

	<!-- Fullscreen View -->
	{#if fullscreen && selectedCamera}
		<div class="fullscreen-overlay" on:click={closeFullscreen} on:keypress={closeFullscreen} role="button" tabindex="0">
			<div class="fullscreen-content" on:click|stopPropagation on:keypress|stopPropagation role="button" tabindex="0">
				<div class="fullscreen-header">
					<h2>{selectedCamera.name}</h2>
					<button class="close-btn" on:click={closeFullscreen}>
						<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<line x1="18" y1="6" x2="6" y2="18"></line>
							<line x1="6" y1="6" x2="18" y2="18"></line>
						</svg>
					</button>
				</div>
				<div class="fullscreen-feed">
					<div class="feed-placeholder large">
						<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
							<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
							<circle cx="12" cy="13" r="4"></circle>
						</svg>
						<span>Full Screen Live Feed</span>
					</div>
					{#if selectedCamera.recording}
						<div class="recording-indicator large">
							<span class="rec-dot"></span>
							RECORDING
						</div>
					{/if}
				</div>
				<div class="fullscreen-controls">
					<button
						class="control-btn"
						class:active={selectedCamera.recording}
						on:click={() => toggleRecording(selectedCamera)}
					>
						<svg width="20" height="20" viewBox="0 0 24 24" fill={selectedCamera.recording ? 'currentColor' : 'none'} stroke="currentColor" stroke-width="2">
							<circle cx="12" cy="12" r="10"></circle>
						</svg>
						{selectedCamera.recording ? 'Stop' : 'Record'}
					</button>
					<button class="control-btn" on:click={() => takeSnapshot(selectedCamera)}>
						<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
							<circle cx="12" cy="13" r="4"></circle>
						</svg>
						Snapshot
					</button>
				</div>
			</div>
		</div>
	{/if}
</div>

<style>
	.cameras-page {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}

	.cameras-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
	}

	.cameras-header h1 {
		font-size: 1.25rem;
		font-weight: 600;
	}

	.header-controls {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.grid-selector {
		display: flex;
		gap: 0.25rem;
		padding: 0.25rem;
		background-color: var(--color-bg-card);
		border-radius: var(--radius-sm);
	}

	.grid-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		background: none;
		border: none;
		color: var(--color-text-muted);
		border-radius: var(--radius-sm);
	}

	.grid-btn:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.grid-btn.active {
		background-color: var(--color-accent);
		color: white;
	}

	.online-count {
		display: flex;
		align-items: center;
		font-size: 0.75rem;
		color: var(--color-text-secondary);
	}

	.camera-grid {
		display: grid;
		gap: 1rem;
	}

	.camera-grid.grid-1x1 {
		grid-template-columns: 1fr;
	}

	.camera-grid.grid-2x2 {
		grid-template-columns: repeat(2, 1fr);
	}

	.camera-grid.grid-3x3 {
		grid-template-columns: repeat(3, 1fr);
	}

	.camera-card {
		background-color: var(--color-bg-card);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		overflow: hidden;
	}

	.camera-card.offline {
		opacity: 0.7;
	}

	.camera-feed {
		position: relative;
		aspect-ratio: 16 / 9;
		background-color: var(--color-bg-primary);
		cursor: pointer;
	}

	.feed-placeholder,
	.feed-offline {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		height: 100%;
		gap: 0.5rem;
		color: var(--color-text-muted);
	}

	.feed-placeholder span,
	.feed-offline span {
		font-size: 0.75rem;
	}

	.feed-placeholder.large svg {
		width: 64px;
		height: 64px;
	}

	.feed-placeholder.large span {
		font-size: 1rem;
	}

	.recording-indicator {
		position: absolute;
		top: 0.5rem;
		right: 0.5rem;
		display: flex;
		align-items: center;
		gap: 0.25rem;
		padding: 0.25rem 0.5rem;
		background-color: var(--color-danger);
		color: white;
		font-size: 0.625rem;
		font-weight: 600;
		border-radius: var(--radius-sm);
	}

	.recording-indicator.large {
		top: 1rem;
		right: 1rem;
		padding: 0.375rem 0.75rem;
		font-size: 0.75rem;
	}

	.rec-dot {
		width: 6px;
		height: 6px;
		background-color: white;
		border-radius: 50%;
		animation: blink 1s infinite;
	}

	@keyframes blink {
		0%, 100% { opacity: 1; }
		50% { opacity: 0.3; }
	}

	.camera-info {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.75rem;
	}

	.camera-name {
		display: flex;
		align-items: center;
		font-size: 0.875rem;
		font-weight: 500;
	}

	.camera-actions {
		display: flex;
		gap: 0.5rem;
	}

	.action-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		background-color: var(--color-bg-secondary);
		border: none;
		color: var(--color-text-secondary);
		border-radius: var(--radius-sm);
	}

	.action-btn:hover:not(:disabled) {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.action-btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}

	.action-btn.recording {
		color: var(--color-danger);
	}

	.fullscreen-overlay {
		position: fixed;
		top: 0;
		left: 0;
		right: 0;
		bottom: 0;
		background-color: rgba(0, 0, 0, 0.9);
		display: flex;
		align-items: center;
		justify-content: center;
		z-index: 1000;
	}

	.fullscreen-content {
		width: 90%;
		max-width: 1200px;
		background-color: var(--color-bg-card);
		border-radius: var(--radius-lg);
		overflow: hidden;
	}

	.fullscreen-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 1rem;
		border-bottom: 1px solid var(--color-border);
	}

	.fullscreen-header h2 {
		font-size: 1.125rem;
		font-weight: 600;
	}

	.close-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 40px;
		height: 40px;
		background: none;
		border: none;
		color: var(--color-text-secondary);
		border-radius: var(--radius-sm);
	}

	.close-btn:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.fullscreen-feed {
		position: relative;
		aspect-ratio: 16 / 9;
		background-color: var(--color-bg-primary);
	}

	.fullscreen-controls {
		display: flex;
		justify-content: center;
		gap: 1rem;
		padding: 1rem;
		border-top: 1px solid var(--color-border);
	}

	.control-btn {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.75rem 1.5rem;
		font-size: 0.875rem;
		font-weight: 500;
		background-color: var(--color-bg-secondary);
		border: 1px solid var(--color-border);
		color: var(--color-text-primary);
		border-radius: var(--radius-sm);
	}

	.control-btn:hover {
		background-color: var(--color-bg-hover);
	}

	.control-btn.active {
		background-color: var(--color-danger);
		border-color: var(--color-danger);
		color: white;
	}

	@media (max-width: 640px) {
		.camera-grid.grid-3x3 {
			grid-template-columns: repeat(2, 1fr);
		}
	}
</style>
