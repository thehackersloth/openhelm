<script>
	import '../app.css';
	import { page } from '$app/stores';

	const navSections = [
		{
			title: 'Navigation',
			items: [
				{ href: '/', label: 'Dashboard', icon: 'dashboard' },
				{ href: '/chart', label: 'Charts', icon: 'map' },
				{ href: '/instruments', label: 'Instruments', icon: 'gauge' },
				{ href: '/autopilot', label: 'Autopilot', icon: 'autopilot' },
				{ href: '/anchor', label: 'Anchor Watch', icon: 'anchor' },
				{ href: '/celestial', label: 'Celestial Nav', icon: 'star' }
			]
		},
		{
			title: 'Weather',
			items: [
				{ href: '/weather', label: 'Weather/GRIB', icon: 'cloud' },
				{ href: '/weather/routing', label: 'Routing', icon: 'route' },
				{ href: '/weather/tides', label: 'Tides', icon: 'waves' }
			]
		},
		{
			title: 'Safety',
			items: [
				{ href: '/safety', label: 'Safety/MOB', icon: 'alert' },
				{ href: '/cameras', label: 'Cameras', icon: 'camera' },
				{ href: '/safety/ais', label: 'AIS Targets', icon: 'ship' }
			]
		},
		{
			title: 'Ship',
			items: [
				{ href: '/power', label: 'Power/Tanks', icon: 'battery' },
				{ href: '/ship/log', label: "Ship's Log", icon: 'book' },
				{ href: '/ship/inventory', label: 'Inventory', icon: 'package' },
				{ href: '/ship/maintenance', label: 'Maintenance', icon: 'tool' }
			]
		},
		{
			title: 'Voyage',
			items: [
				{ href: '/voyage/cruising', label: 'Cruising Guide', icon: 'compass' },
				{ href: '/voyage/documents', label: 'Documents', icon: 'file' },
				{ href: '/crew', label: 'Crew/Watch', icon: 'users' }
			]
		},
		{
			title: 'Comms',
			items: [
				{ href: '/comms', label: 'Satellite', icon: 'satellite' },
				{ href: '/comms/radio', label: 'HF Radio', icon: 'radio' },
				{ href: '/system/network', label: 'Network', icon: 'wifi' }
			]
		},
		{
			title: 'System',
			items: [
				{ href: '/system', label: 'System Status', icon: 'settings' },
				{ href: '/system/vdr', label: 'Data Recorder', icon: 'record' },
				{ href: '/media', label: 'Media', icon: 'play' },
				{ href: '/medical', label: 'Medical', icon: 'medical' }
			]
		}
	];

	// Flatten for backward compatibility
	const navItems = navSections.flatMap(s => s.items);

	let sidebarOpen = false;

	function toggleSidebar() {
		sidebarOpen = !sidebarOpen;
	}

	function closeSidebar() {
		sidebarOpen = false;
	}
</script>

<div class="app-container">
	<header class="top-bar">
		<button class="menu-toggle" on:click={toggleSidebar} aria-label="Toggle menu">
			<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
				<line x1="3" y1="6" x2="21" y2="6"></line>
				<line x1="3" y1="12" x2="21" y2="12"></line>
				<line x1="3" y1="18" x2="21" y2="18"></line>
			</svg>
		</button>
		<div class="logo">
			<span class="logo-icon">
				<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<circle cx="12" cy="12" r="10"></circle>
					<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>
				</svg>
			</span>
			<span class="logo-text">OpenHelm</span>
		</div>
		<div class="connection-status">
			<span class="status-indicator status-online"></span>
			<span class="status-text">Connected</span>
		</div>
	</header>

	<nav class="sidebar" class:open={sidebarOpen}>
		<div class="sidebar-overlay" on:click={closeSidebar} on:keypress={closeSidebar} role="button" tabindex="0"></div>
		<div class="sidebar-content">
			<ul class="nav-list">
				{#each navItems as item}
					<li>
						<a
							href={item.href}
							class="nav-item"
							class:active={$page.url.pathname === item.href}
							on:click={closeSidebar}
						>
							<span class="nav-icon">
								{#if item.icon === 'dashboard'}
									<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<rect x="3" y="3" width="7" height="7"></rect>
										<rect x="14" y="3" width="7" height="7"></rect>
										<rect x="14" y="14" width="7" height="7"></rect>
										<rect x="3" y="14" width="7" height="7"></rect>
									</svg>
								{:else if item.icon === 'map'}
									<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"></polygon>
										<line x1="8" y1="2" x2="8" y2="18"></line>
										<line x1="16" y1="6" x2="16" y2="22"></line>
									</svg>
								{:else if item.icon === 'autopilot'}
									<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<circle cx="12" cy="12" r="10"></circle>
										<polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"></polygon>
									</svg>
								{:else if item.icon === 'camera'}
									<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
										<circle cx="12" cy="13" r="4"></circle>
									</svg>
								{:else if item.icon === 'settings'}
									<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<circle cx="12" cy="12" r="3"></circle>
										<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
									</svg>
								{/if}
							</span>
							<span class="nav-label">{item.label}</span>
						</a>
					</li>
				{/each}
			</ul>
		</div>
	</nav>

	<main class="main-content">
		<slot />
	</main>
</div>

<style>
	.app-container {
		display: flex;
		flex-direction: column;
		height: 100vh;
		overflow: hidden;
	}

	.top-bar {
		display: flex;
		align-items: center;
		height: 56px;
		padding: 0 1rem;
		background-color: var(--color-bg-secondary);
		border-bottom: 1px solid var(--color-border);
		z-index: 100;
	}

	.menu-toggle {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 40px;
		height: 40px;
		background: none;
		border: none;
		color: var(--color-text-primary);
		border-radius: var(--radius-sm);
	}

	.menu-toggle:hover {
		background-color: var(--color-bg-hover);
	}

	.logo {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		margin-left: 0.5rem;
	}

	.logo-icon {
		display: flex;
		color: var(--color-accent);
	}

	.logo-text {
		font-size: 1.25rem;
		font-weight: 700;
		color: var(--color-text-primary);
	}

	.connection-status {
		display: flex;
		align-items: center;
		margin-left: auto;
		font-size: 0.75rem;
		color: var(--color-text-secondary);
	}

	.status-text {
		display: none;
	}

	.sidebar {
		position: fixed;
		top: 56px;
		left: 0;
		bottom: 0;
		width: 240px;
		z-index: 90;
		pointer-events: none;
	}

	.sidebar.open {
		pointer-events: auto;
	}

	.sidebar-overlay {
		position: fixed;
		top: 56px;
		left: 0;
		right: 0;
		bottom: 0;
		background-color: rgba(0, 0, 0, 0.5);
		opacity: 0;
		transition: opacity 0.2s ease;
	}

	.sidebar.open .sidebar-overlay {
		opacity: 1;
	}

	.sidebar-content {
		position: relative;
		width: 240px;
		height: 100%;
		background-color: var(--color-bg-secondary);
		border-right: 1px solid var(--color-border);
		transform: translateX(-100%);
		transition: transform 0.2s ease;
		overflow-y: auto;
	}

	.sidebar.open .sidebar-content {
		transform: translateX(0);
	}

	.nav-list {
		list-style: none;
		padding: 0.5rem;
	}

	.nav-item {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		padding: 0.75rem 1rem;
		color: var(--color-text-secondary);
		border-radius: var(--radius-sm);
		transition: all 0.15s ease;
	}

	.nav-item:hover {
		background-color: var(--color-bg-hover);
		color: var(--color-text-primary);
	}

	.nav-item.active {
		background-color: var(--color-accent);
		color: white;
	}

	.nav-icon {
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.nav-label {
		font-size: 0.875rem;
		font-weight: 500;
	}

	.main-content {
		flex: 1;
		overflow-y: auto;
		padding: 1rem;
	}

	@media (min-width: 768px) {
		.menu-toggle {
			display: none;
		}

		.sidebar {
			pointer-events: auto;
		}

		.sidebar-overlay {
			display: none;
		}

		.sidebar-content {
			transform: translateX(0);
		}

		.main-content {
			margin-left: 240px;
		}

		.status-text {
			display: inline;
		}
	}
</style>
