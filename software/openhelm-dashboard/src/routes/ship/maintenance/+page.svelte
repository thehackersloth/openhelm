<script lang="ts">
    import { onMount, onDestroy } from 'svelte';

    interface MaintenanceItem {
        id: string;
        name: string;
        description: string;
        category: string;
        trigger_type: 'hours' | 'days' | 'months';
        interval: number;
        status: 'ok' | 'due_soon' | 'overdue';
        remaining: number | null;
        next_due: string | null;
        last_completed_at: number | null;
        last_completed_hours: number | null;
        parts: string[];
        tools: string[];
        estimated_time_minutes: number;
        difficulty: 'easy' | 'medium' | 'hard' | 'professional';
    }

    interface StatusSummary {
        total: number;
        ok: number;
        due_soon: number;
        overdue: number;
        never_done: number;
        engine_hours: number;
        by_category: Record<string, { ok: number; due_soon: number; overdue: number }>;
    }

    let items: MaintenanceItem[] = [];
    let summary: StatusSummary | null = null;
    let loading = true;
    let engineHours = 0;
    let lastSync = '';

    // Filters
    let selectedCategory = 'all';
    let selectedStatus = 'all';
    let searchQuery = '';

    // Modal state
    let showCompleteModal = false;
    let showSetupModal = false;
    let completingItem: MaintenanceItem | null = null;
    let completeNotes = '';
    let completeCost = 0;

    // Setup options
    let engineType = '';
    let boatType = 'sailboat';

    let ws: WebSocket | null = null;

    const categories = [
        { id: 'all', name: 'All Systems' },
        { id: 'engine', name: 'Engine' },
        { id: 'rigging', name: 'Rigging' },
        { id: 'safety', name: 'Safety' },
        { id: 'electrical', name: 'Electrical' },
        { id: 'plumbing', name: 'Plumbing' },
        { id: 'hull', name: 'Hull & Deck' },
        { id: 'electronics', name: 'Electronics' },
        { id: 'anchor', name: 'Anchor' },
        { id: 'steering', name: 'Steering' },
        { id: 'sails', name: 'Sails' }
    ];

    const statusFilters = [
        { id: 'all', name: 'All' },
        { id: 'overdue', name: 'Overdue' },
        { id: 'due_soon', name: 'Due Soon' },
        { id: 'ok', name: 'OK' }
    ];

    const engineTypes = [
        { id: '', name: 'Select Engine (Optional)' },
        { id: 'lehman_120', name: 'Ford Lehman 120' },
        { id: 'lehman_135', name: 'Ford Lehman 135' },
        { id: 'yanmar_3gm', name: 'Yanmar 3GM' },
        { id: 'yanmar_3ym', name: 'Yanmar 3YM' },
        { id: 'yanmar_4jh', name: 'Yanmar 4JH' },
        { id: 'volvo_d1', name: 'Volvo Penta D1' },
        { id: 'volvo_d2', name: 'Volvo Penta D2' },
        { id: 'westerbeke_30b', name: 'Westerbeke 30B' },
        { id: 'beta_marine', name: 'Beta Marine' },
        { id: 'perkins', name: 'Perkins' },
        { id: 'other', name: 'Other Diesel' }
    ];

    onMount(() => {
        loadMaintenanceData();
        connectWebSocket();
    });

    onDestroy(() => {
        ws?.close();
    });

    function connectWebSocket() {
        try {
            ws = new WebSocket(`ws://${window.location.host}/api/maintenance/stream`);
            ws.onmessage = (e) => {
                const data = JSON.parse(e.data);
                if (data.type === 'engine_hours') {
                    engineHours = data.hours;
                    lastSync = new Date().toLocaleTimeString();
                }
            };
            ws.onclose = () => setTimeout(connectWebSocket, 5000);
        } catch (e) {
            console.error('WebSocket error:', e);
        }
    }

    async function loadMaintenanceData() {
        loading = true;
        try {
            const response = await fetch('/api/maintenance/schedule');
            const data = await response.json();
            items = data.items || [];
            summary = data.summary || null;
            engineHours = data.engine_hours || 0;

            if (items.length === 0) {
                showSetupModal = true;
            }
        } catch (e) {
            console.error('Failed to load maintenance data:', e);
        }
        loading = false;
    }

    async function autoPopulate() {
        loading = true;
        try {
            await fetch('/api/maintenance/auto-populate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ engine_type: engineType, boat_type: boatType })
            });
            showSetupModal = false;
            await loadMaintenanceData();
        } catch (e) {
            console.error('Failed to auto-populate:', e);
        }
        loading = false;
    }

    async function completeItem() {
        if (!completingItem) return;

        try {
            await fetch(`/api/maintenance/complete/${completingItem.id}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    notes: completeNotes,
                    cost: completeCost
                })
            });
            showCompleteModal = false;
            completingItem = null;
            completeNotes = '';
            completeCost = 0;
            await loadMaintenanceData();
        } catch (e) {
            console.error('Failed to complete item:', e);
        }
    }

    async function updateEngineHours() {
        const hours = prompt('Enter current engine hours:', engineHours.toString());
        if (hours !== null) {
            const parsed = parseFloat(hours);
            if (!isNaN(parsed)) {
                try {
                    await fetch('/api/maintenance/engine-hours', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ hours: parsed })
                    });
                    engineHours = parsed;
                    await loadMaintenanceData();
                } catch (e) {
                    console.error('Failed to update engine hours:', e);
                }
            }
        }
    }

    function openCompleteModal(item: MaintenanceItem) {
        completingItem = item;
        showCompleteModal = true;
    }

    function formatRemaining(item: MaintenanceItem): string {
        if (item.remaining === null) return 'Never done';

        const remaining = item.remaining;
        if (item.trigger_type === 'hours') {
            if (remaining <= 0) return `${Math.abs(remaining).toFixed(0)}h overdue`;
            return `${remaining.toFixed(0)}h remaining`;
        } else {
            if (remaining <= 0) return `${Math.abs(Math.floor(remaining))} days overdue`;
            return `${Math.floor(remaining)} days remaining`;
        }
    }

    function formatInterval(item: MaintenanceItem): string {
        if (item.trigger_type === 'hours') return `Every ${item.interval}h`;
        if (item.trigger_type === 'days') return `Every ${item.interval} days`;
        if (item.trigger_type === 'months') return `Every ${item.interval} months`;
        return '';
    }

    function formatLastCompleted(item: MaintenanceItem): string {
        if (!item.last_completed_at) return 'Never';
        const date = new Date(item.last_completed_at * 1000);
        return date.toLocaleDateString();
    }

    function getDifficultyColor(difficulty: string): string {
        switch (difficulty) {
            case 'easy': return 'var(--color-success)';
            case 'medium': return 'var(--color-warning)';
            case 'hard': return 'var(--color-error)';
            case 'professional': return 'var(--color-accent)';
            default: return 'var(--color-text-muted)';
        }
    }

    $: filteredItems = items.filter(item => {
        if (selectedCategory !== 'all' && item.category !== selectedCategory) return false;
        if (selectedStatus !== 'all' && item.status !== selectedStatus) return false;
        if (searchQuery && !item.name.toLowerCase().includes(searchQuery.toLowerCase())) return false;
        return true;
    }).sort((a, b) => {
        const statusOrder: Record<string, number> = { overdue: 0, due_soon: 1, ok: 2 };
        const statusDiff = statusOrder[a.status] - statusOrder[b.status];
        if (statusDiff !== 0) return statusDiff;
        const aRemaining = a.remaining ?? 0;
        const bRemaining = b.remaining ?? 0;
        return aRemaining - bRemaining;
    });
</script>

<svelte:head>
    <title>Maintenance Schedule - OpenHelm</title>
</svelte:head>

<div class="maintenance-page">
    <header class="page-header">
        <div class="header-content">
            <h1>Maintenance Schedule</h1>
            <p class="subtitle">Auto-generated maintenance tracking</p>
        </div>
        <div class="header-actions">
            <button class="engine-hours" on:click={updateEngineHours}>
                <span class="label">Engine Hours</span>
                <span class="value">{engineHours.toFixed(1)}</span>
                {#if lastSync}
                    <span class="sync">Synced {lastSync}</span>
                {/if}
            </button>
            <button class="btn-secondary" on:click={() => showSetupModal = true}>
                Configure
            </button>
        </div>
    </header>

    {#if loading}
        <div class="loading">Loading maintenance schedule...</div>
    {:else}
        {#if summary}
            <div class="status-cards">
                <div class="status-card overdue">
                    <span class="count">{summary.overdue}</span>
                    <span class="label">Overdue</span>
                </div>
                <div class="status-card due-soon">
                    <span class="count">{summary.due_soon}</span>
                    <span class="label">Due Soon</span>
                </div>
                <div class="status-card ok">
                    <span class="count">{summary.ok}</span>
                    <span class="label">On Track</span>
                </div>
                <div class="status-card never">
                    <span class="count">{summary.never_done}</span>
                    <span class="label">Never Done</span>
                </div>
            </div>
        {/if}

        <div class="filters">
            <div class="filter-group">
                <label for="category-filter">Category</label>
                <select id="category-filter" bind:value={selectedCategory}>
                    {#each categories as cat}
                        <option value={cat.id}>{cat.name}</option>
                    {/each}
                </select>
            </div>
            <div class="filter-group">
                <label for="status-filter">Status</label>
                <select id="status-filter" bind:value={selectedStatus}>
                    {#each statusFilters as status}
                        <option value={status.id}>{status.name}</option>
                    {/each}
                </select>
            </div>
            <div class="filter-group search">
                <label for="search-input">Search</label>
                <input id="search-input" type="text" bind:value={searchQuery} placeholder="Search items...">
            </div>
        </div>

        <div class="items-list">
            {#each filteredItems as item}
                <div class="maintenance-item {item.status}">
                    <div class="item-status">
                        <div class="status-indicator {item.status}"></div>
                    </div>

                    <div class="item-content">
                        <div class="item-header">
                            <h3>{item.name}</h3>
                            <span class="category-tag">{item.category}</span>
                        </div>
                        <p class="description">{item.description}</p>

                        <div class="item-meta">
                            <span class="remaining">{formatRemaining(item)}</span>
                            <span class="interval">{formatInterval(item)}</span>
                            <span class="last-done">Last: {formatLastCompleted(item)}</span>
                            <span class="difficulty" style="color: {getDifficultyColor(item.difficulty)}">
                                {item.difficulty}
                            </span>
                            <span class="time">{item.estimated_time_minutes} min</span>
                        </div>

                        {#if item.parts.length > 0}
                            <div class="parts">
                                <strong>Parts:</strong> {item.parts.join(', ')}
                            </div>
                        {/if}
                    </div>

                    <div class="item-actions">
                        <button
                            class="btn-complete"
                            on:click={() => openCompleteModal(item)}
                        >
                            Done
                        </button>
                    </div>
                </div>
            {:else}
                <div class="no-items">
                    {#if items.length === 0}
                        <p>No maintenance items configured.</p>
                        <button class="btn-primary" on:click={() => showSetupModal = true}>
                            Auto-Generate Schedule
                        </button>
                    {:else}
                        <p>No items match your filters.</p>
                    {/if}
                </div>
            {/each}
        </div>
    {/if}
</div>

{#if showSetupModal}
    <div class="modal-overlay" on:click={() => showSetupModal = false} on:keydown={(e) => e.key === 'Escape' && (showSetupModal = false)} role="dialog" aria-modal="true">
        <div class="modal" on:click|stopPropagation on:keydown|stopPropagation role="document">
            <h2>Setup Maintenance Schedule</h2>
            <p>Auto-generate a complete maintenance schedule based on industry standards. One click and you're done.</p>

            <div class="form-group">
                <label for="boat-type">Boat Type</label>
                <select id="boat-type" bind:value={boatType}>
                    <option value="sailboat">Sailboat</option>
                    <option value="powerboat">Powerboat</option>
                </select>
            </div>

            <div class="form-group">
                <label for="engine-type">Engine Type</label>
                <select id="engine-type" bind:value={engineType}>
                    {#each engineTypes as engine}
                        <option value={engine.id}>{engine.name}</option>
                    {/each}
                </select>
                <small>Select for engine-specific maintenance items</small>
            </div>

            <div class="form-group">
                <label for="engine-hours-input">Current Engine Hours</label>
                <input id="engine-hours-input" type="number" bind:value={engineHours} min="0" step="0.1">
            </div>

            <div class="what-you-get">
                <h3>What you'll get:</h3>
                <ul>
                    <li>80+ maintenance items auto-configured</li>
                    <li>Engine oil, filters, impeller schedules</li>
                    <li>Rigging inspection intervals</li>
                    <li>Safety equipment checks (liferaft, EPIRB, flares)</li>
                    <li>Hull, electrical, plumbing schedules</li>
                    <li>Auto-tracking based on hours & calendar</li>
                </ul>
            </div>

            <div class="modal-actions">
                <button class="btn-secondary" on:click={() => showSetupModal = false}>Cancel</button>
                <button class="btn-primary" on:click={autoPopulate}>
                    Generate Schedule
                </button>
            </div>
        </div>
    </div>
{/if}

{#if showCompleteModal && completingItem}
    <div class="modal-overlay" on:click={() => showCompleteModal = false} on:keydown={(e) => e.key === 'Escape' && (showCompleteModal = false)} role="dialog" aria-modal="true">
        <div class="modal" on:click|stopPropagation on:keydown|stopPropagation role="document">
            <h2>Mark as Complete</h2>
            <p class="item-name">{completingItem.name}</p>

            <div class="form-group">
                <label for="complete-notes">Notes (optional)</label>
                <textarea id="complete-notes" bind:value={completeNotes} placeholder="Any observations, issues found, etc."></textarea>
            </div>

            <div class="form-group">
                <label for="complete-cost">Cost (optional)</label>
                <input id="complete-cost" type="number" bind:value={completeCost} min="0" step="0.01" placeholder="0.00">
            </div>

            <div class="completion-info">
                <p>Recording at <strong>{engineHours.toFixed(1)} engine hours</strong></p>
                <p>Next due: <strong>{formatInterval(completingItem)}</strong></p>
            </div>

            <div class="modal-actions">
                <button class="btn-secondary" on:click={() => showCompleteModal = false}>Cancel</button>
                <button class="btn-primary" on:click={completeItem}>
                    Mark Complete
                </button>
            </div>
        </div>
    </div>
{/if}

<style>
    .maintenance-page {
        padding: 1rem;
        max-width: 1200px;
        margin: 0 auto;
    }

    .page-header {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        margin-bottom: 1.5rem;
        flex-wrap: wrap;
        gap: 1rem;
    }

    .header-content h1 {
        margin: 0;
        font-size: 1.5rem;
    }

    .subtitle {
        margin: 0.25rem 0 0;
        color: var(--color-text-muted, #888);
        font-size: 0.875rem;
    }

    .header-actions {
        display: flex;
        gap: 1rem;
        align-items: center;
    }

    .engine-hours {
        background: var(--color-surface, #1a1a2e);
        padding: 0.5rem 1rem;
        border-radius: 0.5rem;
        cursor: pointer;
        display: flex;
        flex-direction: column;
        align-items: center;
        border: 1px solid var(--color-border, #333);
        color: inherit;
    }

    .engine-hours:hover {
        border-color: var(--color-primary, #0066ff);
    }

    .engine-hours .label {
        font-size: 0.75rem;
        color: var(--color-text-muted, #888);
    }

    .engine-hours .value {
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--color-primary, #0066ff);
    }

    .engine-hours .sync {
        font-size: 0.625rem;
        color: var(--color-text-muted, #888);
    }

    .loading {
        text-align: center;
        padding: 3rem;
        color: var(--color-text-muted, #888);
    }

    .status-cards {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 1rem;
        margin-bottom: 1.5rem;
    }

    @media (max-width: 768px) {
        .status-cards {
            grid-template-columns: repeat(2, 1fr);
        }
    }

    .status-card {
        background: var(--color-surface, #1a1a2e);
        padding: 1rem;
        border-radius: 0.5rem;
        text-align: center;
        border-left: 4px solid transparent;
    }

    .status-card.overdue { border-left-color: #ff4444; }
    .status-card.due-soon { border-left-color: #ffaa00; }
    .status-card.ok { border-left-color: #00cc66; }
    .status-card.never { border-left-color: #888; }

    .status-card .count {
        display: block;
        font-size: 2rem;
        font-weight: 700;
    }

    .status-card.overdue .count { color: #ff4444; }
    .status-card.due-soon .count { color: #ffaa00; }
    .status-card.ok .count { color: #00cc66; }

    .status-card .label {
        font-size: 0.875rem;
        color: var(--color-text-muted, #888);
    }

    .filters {
        display: flex;
        gap: 1rem;
        margin-bottom: 1.5rem;
        flex-wrap: wrap;
    }

    .filter-group {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
    }

    .filter-group.search {
        flex: 1;
        min-width: 200px;
    }

    .filter-group label {
        font-size: 0.75rem;
        color: var(--color-text-muted, #888);
    }

    .filter-group select,
    .filter-group input {
        padding: 0.5rem;
        background: var(--color-surface, #1a1a2e);
        border: 1px solid var(--color-border, #333);
        border-radius: 0.25rem;
        color: inherit;
        min-width: 150px;
    }

    .items-list {
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
    }

    .maintenance-item {
        display: flex;
        gap: 1rem;
        background: var(--color-surface, #1a1a2e);
        padding: 1rem;
        border-radius: 0.5rem;
        border: 1px solid var(--color-border, #333);
        align-items: flex-start;
    }

    .maintenance-item.overdue { border-left: 4px solid #ff4444; }
    .maintenance-item.due_soon { border-left: 4px solid #ffaa00; }
    .maintenance-item.ok { border-left: 4px solid #00cc66; }

    .item-status { padding-top: 0.25rem; }

    .status-indicator {
        width: 12px;
        height: 12px;
        border-radius: 50%;
    }

    .status-indicator.overdue {
        background: #ff4444;
        animation: pulse 1.5s infinite;
    }
    .status-indicator.due_soon { background: #ffaa00; }
    .status-indicator.ok { background: #00cc66; }

    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.5; }
    }

    .item-content { flex: 1; }

    .item-header {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin-bottom: 0.25rem;
    }

    .item-header h3 {
        margin: 0;
        font-size: 1rem;
    }

    .category-tag {
        font-size: 0.625rem;
        padding: 0.125rem 0.375rem;
        background: rgba(255,255,255,0.1);
        border-radius: 0.25rem;
        color: var(--color-text-muted, #888);
        text-transform: uppercase;
    }

    .description {
        margin: 0.25rem 0 0.5rem;
        font-size: 0.875rem;
        color: var(--color-text-muted, #888);
    }

    .item-meta {
        display: flex;
        gap: 1rem;
        font-size: 0.75rem;
        flex-wrap: wrap;
    }

    .remaining { font-weight: 600; }
    .maintenance-item.overdue .remaining { color: #ff4444; }
    .maintenance-item.due_soon .remaining { color: #ffaa00; }

    .interval, .last-done, .time {
        color: var(--color-text-muted, #888);
    }

    .parts {
        margin-top: 0.5rem;
        font-size: 0.75rem;
        color: var(--color-text-muted, #888);
    }

    .item-actions {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
    }

    .btn-complete {
        padding: 0.5rem 1rem;
        background: #00cc66;
        color: white;
        border: none;
        border-radius: 0.25rem;
        cursor: pointer;
        font-weight: 500;
    }

    .btn-complete:hover { filter: brightness(1.1); }

    .btn-primary {
        padding: 0.5rem 1rem;
        background: var(--color-primary, #0066ff);
        color: white;
        border: none;
        border-radius: 0.25rem;
        cursor: pointer;
        font-weight: 500;
    }

    .btn-secondary {
        padding: 0.5rem 1rem;
        background: var(--color-surface, #1a1a2e);
        color: inherit;
        border: 1px solid var(--color-border, #333);
        border-radius: 0.25rem;
        cursor: pointer;
    }

    .no-items {
        text-align: center;
        padding: 3rem;
        color: var(--color-text-muted, #888);
    }

    .modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(0, 0, 0, 0.7);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 100;
        padding: 1rem;
    }

    .modal {
        background: var(--color-surface, #1a1a2e);
        padding: 1.5rem;
        border-radius: 0.5rem;
        max-width: 500px;
        width: 100%;
        max-height: 90vh;
        overflow-y: auto;
    }

    .modal h2 { margin: 0 0 0.5rem; }

    .modal p {
        margin: 0 0 1rem;
        color: var(--color-text-muted, #888);
    }

    .modal .item-name {
        color: var(--color-primary, #0066ff);
        font-weight: 600;
    }

    .form-group { margin-bottom: 1rem; }

    .form-group label {
        display: block;
        margin-bottom: 0.25rem;
        font-size: 0.875rem;
    }

    .form-group select,
    .form-group input,
    .form-group textarea {
        width: 100%;
        padding: 0.5rem;
        background: rgba(0,0,0,0.2);
        border: 1px solid var(--color-border, #333);
        border-radius: 0.25rem;
        color: inherit;
    }

    .form-group textarea {
        min-height: 80px;
        resize: vertical;
    }

    .form-group small {
        font-size: 0.75rem;
        color: var(--color-text-muted, #888);
    }

    .what-you-get {
        background: rgba(0,102,255,0.1);
        padding: 1rem;
        border-radius: 0.25rem;
        margin-bottom: 1rem;
    }

    .what-you-get h3 {
        margin: 0 0 0.5rem;
        font-size: 0.875rem;
    }

    .what-you-get ul {
        margin: 0;
        padding-left: 1.25rem;
        font-size: 0.875rem;
    }

    .what-you-get li {
        margin: 0.25rem 0;
        color: var(--color-text-muted, #888);
    }

    .completion-info {
        background: rgba(0,0,0,0.2);
        padding: 1rem;
        border-radius: 0.25rem;
        margin-bottom: 1rem;
    }

    .completion-info p {
        margin: 0.25rem 0;
        color: inherit;
    }

    .modal-actions {
        display: flex;
        gap: 1rem;
        justify-content: flex-end;
    }
</style>
