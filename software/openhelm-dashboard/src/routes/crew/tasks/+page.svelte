<script lang="ts">
	import { onMount, onDestroy } from 'svelte';

	interface Task {
		id: string;
		title: string;
		description: string;
		assignee: string | null;
		priority: 'critical' | 'high' | 'normal' | 'low';
		status: 'pending' | 'in_progress' | 'completed';
		dueDate: Date | null;
		category: 'maintenance' | 'safety' | 'navigation' | 'provisioning' | 'general';
		createdAt: Date;
		completedAt: Date | null;
	}

	interface CrewMember {
		id: string;
		name: string;
	}

	let tasks: Task[] = [
		{
			id: '1',
			title: 'Check engine oil level',
			description: 'Weekly engine maintenance check',
			assignee: 'Mike',
			priority: 'normal',
			status: 'pending',
			dueDate: new Date(Date.now() + 86400000),
			category: 'maintenance',
			createdAt: new Date(Date.now() - 172800000),
			completedAt: null
		},
		{
			id: '2',
			title: 'Inspect standing rigging',
			description: 'Check all shrouds, stays, and turnbuckles for wear',
			assignee: 'Sarah',
			priority: 'high',
			status: 'in_progress',
			dueDate: new Date(Date.now() + 172800000),
			category: 'safety',
			createdAt: new Date(Date.now() - 259200000),
			completedAt: null
		},
		{
			id: '3',
			title: 'Update charts for next passage',
			description: 'Download latest charts for Bermuda approach',
			assignee: null,
			priority: 'normal',
			status: 'pending',
			dueDate: new Date(Date.now() + 604800000),
			category: 'navigation',
			createdAt: new Date(Date.now() - 86400000),
			completedAt: null
		},
		{
			id: '4',
			title: 'Provision fresh vegetables',
			description: 'Buy produce for next 2-week passage',
			assignee: 'Alex',
			priority: 'normal',
			status: 'completed',
			dueDate: new Date(Date.now() - 86400000),
			category: 'provisioning',
			createdAt: new Date(Date.now() - 432000000),
			completedAt: new Date(Date.now() - 86400000)
		},
		{
			id: '5',
			title: 'Check fire extinguishers',
			description: 'Verify all extinguishers are charged and accessible',
			assignee: 'Jamie',
			priority: 'critical',
			status: 'pending',
			dueDate: new Date(Date.now() + 43200000),
			category: 'safety',
			createdAt: new Date(Date.now() - 604800000),
			completedAt: null
		}
	];

	let crew: CrewMember[] = [
		{ id: '1', name: 'Sarah' },
		{ id: '2', name: 'Mike' },
		{ id: '3', name: 'Alex' },
		{ id: '4', name: 'Jamie' }
	];

	let newTask = {
		title: '',
		description: '',
		assignee: '',
		priority: 'normal' as Task['priority'],
		category: 'general' as Task['category'],
		dueDate: ''
	};

	let filter = {
		status: 'all',
		category: 'all',
		assignee: 'all'
	};

	let showAddForm = false;
	let ws: WebSocket | null = null;

	onMount(() => {
		connectWebSocket();
	});

	onDestroy(() => ws?.close());

	function connectWebSocket() {
		try {
			ws = new WebSocket(`ws://${window.location.host}/api/tasks`);
			ws.onmessage = (e) => {
				const data = JSON.parse(e.data);
				if (data.tasks) tasks = data.tasks.map((t: any) => ({
					...t,
					dueDate: t.dueDate ? new Date(t.dueDate) : null,
					createdAt: new Date(t.createdAt),
					completedAt: t.completedAt ? new Date(t.completedAt) : null
				}));
				if (data.crew) crew = data.crew;
			};
			ws.onclose = () => setTimeout(connectWebSocket, 5000);
		} catch (e) {
			console.error('WebSocket error:', e);
		}
	}

	function addTask() {
		if (!newTask.title.trim()) return;

		const task: Task = {
			id: Date.now().toString(),
			title: newTask.title,
			description: newTask.description,
			assignee: newTask.assignee || null,
			priority: newTask.priority,
			status: 'pending',
			dueDate: newTask.dueDate ? new Date(newTask.dueDate) : null,
			category: newTask.category,
			createdAt: new Date(),
			completedAt: null
		};

		tasks = [task, ...tasks];
		ws?.send(JSON.stringify({ action: 'addTask', task }));
		newTask = { title: '', description: '', assignee: '', priority: 'normal', category: 'general', dueDate: '' };
		showAddForm = false;
	}

	function updateTaskStatus(taskId: string, status: Task['status']) {
		tasks = tasks.map(t => {
			if (t.id === taskId) {
				return {
					...t,
					status,
					completedAt: status === 'completed' ? new Date() : null
				};
			}
			return t;
		});
		ws?.send(JSON.stringify({ action: 'updateStatus', taskId, status }));
	}

	function deleteTask(taskId: string) {
		tasks = tasks.filter(t => t.id !== taskId);
		ws?.send(JSON.stringify({ action: 'deleteTask', taskId }));
	}

	function formatDate(date: Date | null): string {
		if (!date) return '';
		return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
	}

	function formatRelativeDate(date: Date | null): string {
		if (!date) return '';
		const diff = date.getTime() - Date.now();
		const days = Math.round(diff / 86400000);
		if (days < 0) return `${Math.abs(days)}d overdue`;
		if (days === 0) return 'Today';
		if (days === 1) return 'Tomorrow';
		return `in ${days}d`;
	}

	function getPriorityColor(priority: string): string {
		switch (priority) {
			case 'critical': return '#ff4444';
			case 'high': return '#ff8800';
			case 'normal': return '#00aaff';
			case 'low': return '#888888';
			default: return '#888888';
		}
	}

	function getCategoryIcon(category: string): string {
		switch (category) {
			case 'maintenance': return '🔧';
			case 'safety': return '⚠️';
			case 'navigation': return '🧭';
			case 'provisioning': return '🛒';
			case 'general': return '📋';
			default: return '📋';
		}
	}

	function isOverdue(task: Task): boolean {
		if (!task.dueDate || task.status === 'completed') return false;
		return task.dueDate.getTime() < Date.now();
	}

	$: filteredTasks = tasks.filter(t => {
		if (filter.status !== 'all' && t.status !== filter.status) return false;
		if (filter.category !== 'all' && t.category !== filter.category) return false;
		if (filter.assignee !== 'all') {
			if (filter.assignee === 'unassigned' && t.assignee) return false;
			if (filter.assignee !== 'unassigned' && t.assignee !== filter.assignee) return false;
		}
		return true;
	});

	$: pendingCount = tasks.filter(t => t.status === 'pending').length;
	$: inProgressCount = tasks.filter(t => t.status === 'in_progress').length;
	$: completedCount = tasks.filter(t => t.status === 'completed').length;
	$: overdueCount = tasks.filter(t => isOverdue(t)).length;
</script>

<svelte:head>
	<title>Tasks - OpenHelm</title>
</svelte:head>

<div class="tasks-page">
	<header>
		<h1>Tasks</h1>
		<button class="add-btn" on:click={() => showAddForm = !showAddForm}>
			{showAddForm ? '× Cancel' : '+ Add Task'}
		</button>
	</header>

	<!-- Summary -->
	<div class="summary-bar">
		<div class="summary-item">
			<span class="count">{pendingCount}</span>
			<span class="label">Pending</span>
		</div>
		<div class="summary-item">
			<span class="count">{inProgressCount}</span>
			<span class="label">In Progress</span>
		</div>
		<div class="summary-item">
			<span class="count">{completedCount}</span>
			<span class="label">Completed</span>
		</div>
		{#if overdueCount > 0}
			<div class="summary-item overdue">
				<span class="count">{overdueCount}</span>
				<span class="label">Overdue</span>
			</div>
		{/if}
	</div>

	<!-- Add Task Form -->
	{#if showAddForm}
		<section class="card add-form">
			<h2>New Task</h2>
			<div class="form-grid">
				<input type="text" placeholder="Task title" bind:value={newTask.title} class="title-input" />
				<textarea placeholder="Description (optional)" bind:value={newTask.description}></textarea>
				<div class="form-row">
					<select bind:value={newTask.assignee}>
						<option value="">Unassigned</option>
						{#each crew as member}
							<option value={member.name}>{member.name}</option>
						{/each}
					</select>
					<select bind:value={newTask.priority}>
						<option value="critical">Critical</option>
						<option value="high">High</option>
						<option value="normal">Normal</option>
						<option value="low">Low</option>
					</select>
					<select bind:value={newTask.category}>
						<option value="maintenance">Maintenance</option>
						<option value="safety">Safety</option>
						<option value="navigation">Navigation</option>
						<option value="provisioning">Provisioning</option>
						<option value="general">General</option>
					</select>
					<input type="date" bind:value={newTask.dueDate} />
				</div>
				<button class="submit-btn" on:click={addTask} disabled={!newTask.title.trim()}>
					Add Task
				</button>
			</div>
		</section>
	{/if}

	<!-- Filters -->
	<div class="filters">
		<select bind:value={filter.status}>
			<option value="all">All Status</option>
			<option value="pending">Pending</option>
			<option value="in_progress">In Progress</option>
			<option value="completed">Completed</option>
		</select>
		<select bind:value={filter.category}>
			<option value="all">All Categories</option>
			<option value="maintenance">Maintenance</option>
			<option value="safety">Safety</option>
			<option value="navigation">Navigation</option>
			<option value="provisioning">Provisioning</option>
			<option value="general">General</option>
		</select>
		<select bind:value={filter.assignee}>
			<option value="all">All Crew</option>
			<option value="unassigned">Unassigned</option>
			{#each crew as member}
				<option value={member.name}>{member.name}</option>
			{/each}
		</select>
	</div>

	<!-- Task List -->
	<div class="tasks-list">
		{#each filteredTasks as task}
			<div class="task-card" class:completed={task.status === 'completed'} class:overdue={isOverdue(task)}>
				<div class="task-header">
					<div class="task-priority" style="background: {getPriorityColor(task.priority)}"></div>
					<span class="task-category">{getCategoryIcon(task.category)}</span>
					<h3 class="task-title">{task.title}</h3>
					{#if task.assignee}
						<span class="task-assignee">{task.assignee}</span>
					{/if}
				</div>

				{#if task.description}
					<p class="task-description">{task.description}</p>
				{/if}

				<div class="task-footer">
					<div class="task-meta">
						{#if task.dueDate}
							<span class="due-date" class:overdue={isOverdue(task)}>
								{formatRelativeDate(task.dueDate)}
							</span>
						{/if}
					</div>

					<div class="task-actions">
						{#if task.status === 'pending'}
							<button class="action-btn start" on:click={() => updateTaskStatus(task.id, 'in_progress')}>
								Start
							</button>
						{/if}
						{#if task.status === 'in_progress'}
							<button class="action-btn complete" on:click={() => updateTaskStatus(task.id, 'completed')}>
								Complete
							</button>
						{/if}
						{#if task.status === 'completed'}
							<button class="action-btn reopen" on:click={() => updateTaskStatus(task.id, 'pending')}>
								Reopen
							</button>
						{/if}
						<button class="action-btn delete" on:click={() => deleteTask(task.id)}>
							×
						</button>
					</div>
				</div>
			</div>
		{/each}

		{#if filteredTasks.length === 0}
			<div class="no-tasks">
				No tasks match the current filters
			</div>
		{/if}
	</div>
</div>

<style>
	.tasks-page { padding: 1rem; max-width: 900px; margin: 0 auto; }
	header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
	h1 { margin: 0; font-size: 1.5rem; }
	h2 { margin: 0 0 1rem 0; font-size: 1rem; color: var(--color-text-secondary); }
	h3 { margin: 0; }

	.add-btn { padding: 0.5rem 1rem; background: var(--color-accent); color: white; border: none; border-radius: 0.25rem; cursor: pointer; }

	/* Summary */
	.summary-bar { display: flex; gap: 1rem; margin-bottom: 1.5rem; }
	.summary-item { display: flex; flex-direction: column; align-items: center; padding: 0.75rem 1.5rem; background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; }
	.summary-item .count { font-size: 1.5rem; font-weight: bold; }
	.summary-item .label { font-size: 0.75rem; color: var(--color-text-secondary); }
	.summary-item.overdue { border-color: var(--color-danger); }
	.summary-item.overdue .count { color: var(--color-danger); }

	/* Add Form */
	.card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; margin-bottom: 1.5rem; }
	.form-grid { display: flex; flex-direction: column; gap: 0.75rem; }
	.title-input { padding: 0.75rem; font-size: 1rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; }
	.form-grid textarea { padding: 0.5rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; min-height: 60px; resize: vertical; }
	.form-row { display: flex; gap: 0.5rem; flex-wrap: wrap; }
	.form-row select, .form-row input { padding: 0.5rem; background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; flex: 1; min-width: 120px; }
	.submit-btn { padding: 0.75rem; background: var(--color-success); color: white; border: none; border-radius: 0.25rem; cursor: pointer; font-weight: 500; }
	.submit-btn:disabled { opacity: 0.5; cursor: not-allowed; }

	/* Filters */
	.filters { display: flex; gap: 0.5rem; margin-bottom: 1rem; flex-wrap: wrap; }
	.filters select { padding: 0.5rem; background: var(--color-bg-secondary); border: 1px solid var(--color-border); color: var(--color-text-primary); border-radius: 0.25rem; }

	/* Tasks */
	.tasks-list { display: flex; flex-direction: column; gap: 0.75rem; }
	.task-card { background: var(--color-bg-secondary); border: 1px solid var(--color-border); border-radius: 0.5rem; padding: 1rem; }
	.task-card.completed { opacity: 0.6; }
	.task-card.completed .task-title { text-decoration: line-through; }
	.task-card.overdue { border-left: 3px solid var(--color-danger); }

	.task-header { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.5rem; }
	.task-priority { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
	.task-category { font-size: 1rem; }
	.task-title { flex: 1; font-size: 1rem; }
	.task-assignee { font-size: 0.75rem; padding: 0.25rem 0.5rem; background: var(--color-bg-tertiary); border-radius: 0.25rem; color: var(--color-text-secondary); }

	.task-description { font-size: 0.875rem; color: var(--color-text-secondary); margin: 0 0 0.75rem 0; padding-left: 1.75rem; }

	.task-footer { display: flex; justify-content: space-between; align-items: center; padding-left: 1.75rem; }
	.task-meta { font-size: 0.75rem; color: var(--color-text-secondary); }
	.due-date.overdue { color: var(--color-danger); font-weight: 500; }

	.task-actions { display: flex; gap: 0.5rem; }
	.action-btn { padding: 0.375rem 0.75rem; border: none; border-radius: 0.25rem; font-size: 0.75rem; cursor: pointer; }
	.action-btn.start { background: var(--color-accent); color: white; }
	.action-btn.complete { background: var(--color-success); color: white; }
	.action-btn.reopen { background: var(--color-bg-primary); border: 1px solid var(--color-border); color: var(--color-text-primary); }
	.action-btn.delete { background: transparent; color: var(--color-text-secondary); font-size: 1rem; padding: 0.25rem 0.5rem; }
	.action-btn.delete:hover { color: var(--color-danger); }

	.no-tasks { text-align: center; padding: 3rem; color: var(--color-text-secondary); background: var(--color-bg-secondary); border-radius: 0.5rem; }

	@media (max-width: 600px) {
		.summary-bar { flex-wrap: wrap; }
		.summary-item { flex: 1; min-width: calc(50% - 0.5rem); }
		.form-row { flex-direction: column; }
		.form-row select, .form-row input { width: 100%; }
	}
</style>
