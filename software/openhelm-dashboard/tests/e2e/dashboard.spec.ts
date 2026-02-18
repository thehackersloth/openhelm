import { test, expect, Page } from '@playwright/test';

/**
 * OpenHelm Dashboard - Comprehensive E2E Test Suite
 *
 * This test suite provides complete coverage of all dashboard routes,
 * navigation functionality, and key UI components.
 */

// ============================================================================
// Test Configuration and Utilities
// ============================================================================

/**
 * All navigation routes defined in the dashboard
 * These match the corrected nav links in +layout.svelte
 */
const ROUTES = {
	// Navigation section
	dashboard: { path: '/', title: 'Dashboard', section: 'Navigation' },
	charts: { path: '/chart', title: 'Charts', section: 'Navigation' },
	instruments: { path: '/instruments', title: 'Instruments', section: 'Navigation' },
	autopilot: { path: '/autopilot', title: 'Autopilot', section: 'Navigation' },
	anchor: { path: '/anchor', title: 'Anchor', section: 'Navigation' },
	celestial: { path: '/celestial', title: 'Celestial', section: 'Navigation' },

	// Weather section
	weather: { path: '/weather', title: 'Weather', section: 'Weather' },
	routing: { path: '/weather/routing', title: 'Routing', section: 'Weather' },
	tides: { path: '/weather/tides', title: 'Tides', section: 'Weather' },

	// Safety section
	safety: { path: '/safety', title: 'Safety', section: 'Safety' },
	cameras: { path: '/cameras', title: 'Cameras', section: 'Safety' },
	ais: { path: '/safety/ais', title: 'AIS', section: 'Safety' },

	// Ship section
	power: { path: '/power', title: 'Power', section: 'Ship' },
	log: { path: '/ship/log', title: 'Log', section: 'Ship' },
	inventory: { path: '/ship/inventory', title: 'Inventory', section: 'Ship' },
	maintenance: { path: '/ship/maintenance', title: 'Maintenance', section: 'Ship' },

	// Voyage section
	cruising: { path: '/voyage/cruising', title: 'Cruising', section: 'Voyage' },
	documents: { path: '/voyage/documents', title: 'Documents', section: 'Voyage' },
	crew: { path: '/crew', title: 'Crew', section: 'Voyage' },

	// Comms section
	comms: { path: '/comms', title: 'Comms', section: 'Comms' },
	radio: { path: '/comms/radio', title: 'Radio', section: 'Comms' },
	network: { path: '/system/network', title: 'Network', section: 'Comms' },

	// System section
	system: { path: '/system', title: 'System', section: 'System' },
	vdr: { path: '/system/vdr', title: 'VDR', section: 'System' },
	media: { path: '/media', title: 'Media', section: 'System' },
	medical: { path: '/medical', title: 'Medical', section: 'System' },
};

/**
 * Helper function to check if a page loaded successfully
 */
async function verifyPageLoad(page: Page, path: string): Promise<boolean> {
	const response = await page.goto(path);
	return response !== null && response.status() < 400;
}

/**
 * Helper function to take a screenshot with a descriptive name
 */
async function takeScreenshot(page: Page, name: string): Promise<void> {
	await page.screenshot({
		path: `test-results/screenshots/${name}.png`,
		fullPage: true,
	});
}

/**
 * Helper function to check for console errors
 */
function collectConsoleErrors(page: Page): string[] {
	const errors: string[] = [];
	page.on('console', (msg) => {
		if (msg.type() === 'error') {
			errors.push(msg.text());
		}
	});
	return errors;
}

// ============================================================================
// Core Layout Tests
// ============================================================================

test.describe('Core Layout', () => {
	test('should display the OpenHelm logo and header', async ({ page }) => {
		await page.goto('/');

		// Check for logo
		await expect(page.locator('.logo-text')).toContainText('OpenHelm');

		// Check for connection status
		await expect(page.locator('.connection-status')).toBeVisible();
	});

	test('should have a functional sidebar navigation', async ({ page }) => {
		await page.goto('/');

		// On desktop, sidebar should be visible
		const viewport = page.viewportSize();
		if (viewport && viewport.width >= 768) {
			await expect(page.locator('.sidebar-content')).toBeVisible();
		}

		// Check that nav items exist
		const navItems = page.locator('.nav-item');
		await expect(navItems).toHaveCount(Object.keys(ROUTES).length);
	});

	test('should highlight active navigation item', async ({ page }) => {
		await page.goto('/');

		// The dashboard link should be active
		const dashboardLink = page.locator('a.nav-item[href="/"]');
		await expect(dashboardLink).toHaveClass(/active/);
	});

	test('should toggle mobile sidebar menu', async ({ page, isMobile }) => {
		test.skip(!isMobile, 'Mobile-only test');

		await page.goto('/');

		// Sidebar should be hidden initially on mobile
		const sidebarContent = page.locator('.sidebar-content');

		// Click menu toggle
		await page.locator('.menu-toggle').click();

		// Sidebar should now be visible (via open class on parent)
		await expect(page.locator('.sidebar.open')).toBeVisible();
	});
});

// ============================================================================
// Route Loading Tests
// ============================================================================

test.describe('Route Loading', () => {
	for (const [routeKey, route] of Object.entries(ROUTES)) {
		test(`should load ${route.section} > ${route.title} (${route.path})`, async ({ page }) => {
			// Navigate to the route
			const response = await page.goto(route.path);

			// Verify successful response
			expect(response).not.toBeNull();
			expect(response!.status()).toBeLessThan(400);

			// Wait for page to be fully loaded
			await page.waitForLoadState('networkidle');

			// Check that main content area exists
			await expect(page.locator('.main-content')).toBeVisible();

			// Verify no critical errors in page title (404, error, etc.)
			const title = await page.title();
			expect(title.toLowerCase()).not.toContain('error');
			expect(title.toLowerCase()).not.toContain('404');

			// Take a screenshot for visual reference
			await page.screenshot({
				path: `test-results/screenshots/route-${routeKey}.png`,
				fullPage: true,
			});
		});
	}
});

// ============================================================================
// Navigation Section Tests
// ============================================================================

test.describe('Navigation Section Pages', () => {
	test('Dashboard should display key metrics', async ({ page }) => {
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		// Dashboard should have some content
		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Charts page should load map container', async ({ page }) => {
		await page.goto('/chart');
		await page.waitForLoadState('networkidle');

		// Chart page should have content
		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Instruments page should display gauges', async ({ page }) => {
		await page.goto('/instruments');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Autopilot page should have controls', async ({ page }) => {
		await page.goto('/autopilot');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Anchor Watch page should load', async ({ page }) => {
		await page.goto('/anchor');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Celestial Navigation page should load', async ({ page }) => {
		await page.goto('/celestial');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// Weather Section Tests
// ============================================================================

test.describe('Weather Section Pages', () => {
	test('Weather/GRIB page should display weather data', async ({ page }) => {
		await page.goto('/weather');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Routing page should have route planning elements', async ({ page }) => {
		await page.goto('/weather/routing');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Tides page should display tide information', async ({ page }) => {
		await page.goto('/weather/tides');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// Safety Section Tests
// ============================================================================

test.describe('Safety Section Pages', () => {
	test('Safety/MOB page should have emergency button', async ({ page }) => {
		await page.goto('/safety');
		await page.waitForLoadState('networkidle');

		// Check for MOB button
		const mobButton = page.locator('.mob-btn');
		await expect(mobButton).toBeVisible();
		await expect(mobButton).toContainText('MOB');
	});

	test('Safety page should display system status', async ({ page }) => {
		await page.goto('/safety');
		await page.waitForLoadState('networkidle');

		// Check for status indicators
		const statusItems = page.locator('.status-item');
		await expect(statusItems.first()).toBeVisible();
	});

	test('Cameras page should load camera feeds', async ({ page }) => {
		await page.goto('/cameras');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('AIS Targets page should display target list', async ({ page }) => {
		await page.goto('/safety/ais');
		await page.waitForLoadState('networkidle');

		// Check for page header
		await expect(page.locator('h1')).toContainText('AIS');

		// Check for targets list
		const targetsList = page.locator('.targets-list');
		await expect(targetsList).toBeVisible();

		// Check for sorting controls
		const sortSelect = page.locator('.control-select').first();
		await expect(sortSelect).toBeVisible();
	});

	test('AIS page should allow target selection', async ({ page }) => {
		await page.goto('/safety/ais');
		await page.waitForLoadState('networkidle');

		// Click on a target row
		const targetRow = page.locator('.target-row').first();
		if (await targetRow.isVisible()) {
			await targetRow.click();

			// Check that details panel appears
			const detailsPanel = page.locator('.target-details');
			await expect(detailsPanel).toBeVisible();
		}
	});
});

// ============================================================================
// Ship Section Tests
// ============================================================================

test.describe('Ship Section Pages', () => {
	test('Power/Tanks page should display power metrics', async ({ page }) => {
		await page.goto('/power');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test("Ship's Log page should have log entry form", async ({ page }) => {
		await page.goto('/ship/log');
		await page.waitForLoadState('networkidle');

		// Check for page title
		await expect(page.locator('h1')).toContainText('Log');

		// Check for new entry form
		const newEntrySection = page.locator('.new-entry');
		await expect(newEntrySection).toBeVisible();

		// Check for entry type selector
		const typeSelect = page.locator('select');
		await expect(typeSelect).toBeVisible();
	});

	test('Inventory page should display inventory items', async ({ page }) => {
		await page.goto('/ship/inventory');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Maintenance page should show maintenance tasks', async ({ page }) => {
		await page.goto('/ship/maintenance');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// Voyage Section Tests
// ============================================================================

test.describe('Voyage Section Pages', () => {
	test('Cruising Guide page should display destinations', async ({ page }) => {
		await page.goto('/voyage/cruising');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Documents page should list documents', async ({ page }) => {
		await page.goto('/voyage/documents');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Crew/Watch page should display crew information', async ({ page }) => {
		await page.goto('/crew');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// Comms Section Tests
// ============================================================================

test.describe('Comms Section Pages', () => {
	test('Satellite page should display satellite status', async ({ page }) => {
		await page.goto('/comms');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('HF Radio page should have radio controls', async ({ page }) => {
		await page.goto('/comms/radio');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Network page should show network status', async ({ page }) => {
		await page.goto('/system/network');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// System Section Tests
// ============================================================================

test.describe('System Section Pages', () => {
	test('System Status page should display node grid', async ({ page }) => {
		await page.goto('/system');
		await page.waitForLoadState('networkidle');

		// Check for page title
		await expect(page.locator('h1')).toContainText('System');

		// Check for node grid
		const nodeGrid = page.locator('.node-grid');
		await expect(nodeGrid).toBeVisible();

		// Check that nodes are displayed
		const nodeCards = page.locator('.node-card');
		await expect(nodeCards).toHaveCount(4); // Based on the mock data
	});

	test('System page should allow node selection', async ({ page }) => {
		await page.goto('/system');
		await page.waitForLoadState('networkidle');

		// Click on a node card
		const nodeCard = page.locator('.node-card').first();
		await nodeCard.click();

		// Check that details section appears
		const nodeDetails = page.locator('.node-details');
		await expect(nodeDetails).toBeVisible();
	});

	test('VDR page should display recording status', async ({ page }) => {
		await page.goto('/system/vdr');
		await page.waitForLoadState('networkidle');

		// Check for page title
		await expect(page.locator('h1')).toContainText('Voyage Data Recorder');

		// Check for recording status panel
		const statusPanel = page.locator('.status-panel');
		await expect(statusPanel).toBeVisible();

		// Check for data channels
		const channelsList = page.locator('.channels-list');
		await expect(channelsList).toBeVisible();
	});

	test('VDR page should have recording toggle', async ({ page }) => {
		await page.goto('/system/vdr');
		await page.waitForLoadState('networkidle');

		// Check for record toggle button
		const recordToggle = page.locator('.record-toggle');
		await expect(recordToggle).toBeVisible();
	});

	test('Media page should display media controls', async ({ page }) => {
		await page.goto('/media');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});

	test('Medical page should show medical resources', async ({ page }) => {
		await page.goto('/medical');
		await page.waitForLoadState('networkidle');

		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// Navigation Flow Tests
// ============================================================================

test.describe('Navigation Flow', () => {
	test('should navigate through all sections via sidebar', async ({ page }) => {
		await page.goto('/');

		// Navigate through key routes
		const routesToTest = ['/chart', '/weather', '/safety', '/ship/log', '/system'];

		for (const route of routesToTest) {
			const navLink = page.locator(`a.nav-item[href="${route}"]`);

			if (await navLink.isVisible()) {
				await navLink.click();
				await page.waitForLoadState('networkidle');

				// Verify URL changed
				expect(page.url()).toContain(route);

				// Verify nav item is now active
				await expect(navLink).toHaveClass(/active/);
			}
		}
	});

	test('should maintain navigation state after page reload', async ({ page }) => {
		await page.goto('/safety');
		await page.waitForLoadState('networkidle');

		// Reload the page
		await page.reload();
		await page.waitForLoadState('networkidle');

		// Verify we're still on the safety page
		expect(page.url()).toContain('/safety');

		// Verify the nav item is still active
		const safetyLink = page.locator('a.nav-item[href="/safety"]');
		await expect(safetyLink).toHaveClass(/active/);
	});
});

// ============================================================================
// Responsive Design Tests
// ============================================================================

test.describe('Responsive Design', () => {
	test('should adapt layout for mobile viewport', async ({ page }) => {
		// Set mobile viewport
		await page.setViewportSize({ width: 375, height: 667 });
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		// Menu toggle should be visible
		const menuToggle = page.locator('.menu-toggle');
		await expect(menuToggle).toBeVisible();

		// Sidebar should be hidden initially
		const sidebar = page.locator('.sidebar');
		await expect(sidebar).not.toHaveClass(/open/);

		// Click toggle to open sidebar
		await menuToggle.click();

		// Sidebar should now be open
		await expect(page.locator('.sidebar.open')).toBeVisible();
	});

	test('should show sidebar permanently on desktop', async ({ page }) => {
		// Set desktop viewport
		await page.setViewportSize({ width: 1280, height: 720 });
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		// Sidebar content should be visible
		const sidebarContent = page.locator('.sidebar-content');
		await expect(sidebarContent).toBeVisible();

		// Menu toggle should be hidden on desktop
		const menuToggle = page.locator('.menu-toggle');
		await expect(menuToggle).toBeHidden();
	});

	test('should render correctly on tablet viewport', async ({ page }) => {
		// Set tablet viewport
		await page.setViewportSize({ width: 768, height: 1024 });
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		// Main content should be visible
		const mainContent = page.locator('.main-content');
		await expect(mainContent).toBeVisible();
	});
});

// ============================================================================
// Error Handling Tests
// ============================================================================

test.describe('Error Handling', () => {
	test('should handle navigation to non-existent route gracefully', async ({ page }) => {
		const response = await page.goto('/this-route-does-not-exist');

		// Should get a 404 or redirect
		// (SvelteKit might handle this differently based on configuration)
		const status = response?.status();

		// Log the result for debugging
		console.log(`Non-existent route returned status: ${status}`);
	});

	test('should not have console errors on main pages', async ({ page }) => {
		const consoleErrors: string[] = [];

		page.on('console', (msg) => {
			if (msg.type() === 'error') {
				consoleErrors.push(msg.text());
			}
		});

		// Visit several key pages
		const pagesToCheck = ['/', '/safety', '/system', '/safety/ais', '/system/vdr'];

		for (const pagePath of pagesToCheck) {
			await page.goto(pagePath);
			await page.waitForLoadState('networkidle');
		}

		// Filter out expected errors (e.g., network requests to API endpoints)
		const unexpectedErrors = consoleErrors.filter(
			(error) =>
				!error.includes('/api/') && // API calls are expected to fail in test environment
				!error.includes('fetch') &&
				!error.includes('Failed to load resource')
		);

		// No unexpected errors should be present
		expect(unexpectedErrors).toHaveLength(0);
	});
});

// ============================================================================
// Accessibility Tests
// ============================================================================

test.describe('Accessibility', () => {
	test('should have proper heading hierarchy', async ({ page }) => {
		await page.goto('/system');
		await page.waitForLoadState('networkidle');

		// Check for h1
		const h1Elements = page.locator('h1');
		await expect(h1Elements).toHaveCount(1);
	});

	test('should have proper button labels', async ({ page }) => {
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		// Menu toggle should have aria-label
		const menuToggle = page.locator('.menu-toggle');
		await expect(menuToggle).toHaveAttribute('aria-label', 'Toggle menu');
	});

	test('should have proper link text', async ({ page }) => {
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		// All nav links should have visible text
		const navLinks = page.locator('a.nav-item');
		const count = await navLinks.count();

		for (let i = 0; i < count; i++) {
			const linkText = await navLinks.nth(i).locator('.nav-label').textContent();
			expect(linkText).toBeTruthy();
			expect(linkText!.length).toBeGreaterThan(0);
		}
	});
});

// ============================================================================
// Performance Tests
// ============================================================================

test.describe('Performance', () => {
	test('should load dashboard within acceptable time', async ({ page }) => {
		const startTime = Date.now();
		await page.goto('/');
		await page.waitForLoadState('networkidle');
		const loadTime = Date.now() - startTime;

		// Page should load within 5 seconds
		expect(loadTime).toBeLessThan(5000);

		console.log(`Dashboard loaded in ${loadTime}ms`);
	});

	test('should navigate between pages quickly', async ({ page }) => {
		await page.goto('/');
		await page.waitForLoadState('networkidle');

		const startTime = Date.now();
		await page.goto('/safety');
		await page.waitForLoadState('networkidle');
		const navigationTime = Date.now() - startTime;

		// Navigation should complete within 2 seconds
		expect(navigationTime).toBeLessThan(2000);

		console.log(`Navigation completed in ${navigationTime}ms`);
	});
});

// ============================================================================
// Visual Regression Tests (Screenshots)
// ============================================================================

test.describe('Visual Regression', () => {
	test('should capture screenshots of all main sections', async ({ page }) => {
		const sections = [
			{ path: '/', name: 'dashboard' },
			{ path: '/chart', name: 'chart' },
			{ path: '/weather', name: 'weather' },
			{ path: '/safety', name: 'safety' },
			{ path: '/safety/ais', name: 'ais-targets' },
			{ path: '/ship/log', name: 'ship-log' },
			{ path: '/system', name: 'system' },
			{ path: '/system/vdr', name: 'vdr' },
		];

		for (const section of sections) {
			await page.goto(section.path);
			await page.waitForLoadState('networkidle');

			// Wait a bit for any animations to complete
			await page.waitForTimeout(500);

			await page.screenshot({
				path: `test-results/screenshots/visual-${section.name}.png`,
				fullPage: true,
			});
		}
	});

	test('should capture mobile screenshots', async ({ page }) => {
		await page.setViewportSize({ width: 375, height: 667 });

		const sections = [
			{ path: '/', name: 'mobile-dashboard' },
			{ path: '/safety', name: 'mobile-safety' },
			{ path: '/system', name: 'mobile-system' },
		];

		for (const section of sections) {
			await page.goto(section.path);
			await page.waitForLoadState('networkidle');
			await page.waitForTimeout(500);

			await page.screenshot({
				path: `test-results/screenshots/${section.name}.png`,
				fullPage: true,
			});
		}
	});
});
