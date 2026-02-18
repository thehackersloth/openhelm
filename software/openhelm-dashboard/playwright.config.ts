import { defineConfig, devices } from '@playwright/test';

/**
 * OpenHelm Dashboard - Playwright E2E Test Configuration
 *
 * This configuration is optimized for testing a SvelteKit application
 * with comprehensive coverage of all dashboard routes.
 */
export default defineConfig({
	// Test directory
	testDir: './tests/e2e',

	// Test file patterns
	testMatch: '**/*.spec.ts',

	// Run tests in parallel
	fullyParallel: true,

	// Fail the build on CI if you accidentally left test.only in the source code
	forbidOnly: !!process.env.CI,

	// Retry on CI only
	retries: process.env.CI ? 2 : 0,

	// Limit parallel workers on CI
	workers: process.env.CI ? 1 : undefined,

	// Reporter configuration
	reporter: [
		['html', { outputFolder: 'playwright-report' }],
		['json', { outputFile: 'test-results/results.json' }],
		['list']
	],

	// Shared settings for all projects
	use: {
		// Base URL for the dev server
		baseURL: 'http://localhost:5173',

		// Collect trace when retrying the failed test
		trace: 'on-first-retry',

		// Screenshot on failure
		screenshot: 'only-on-failure',

		// Video recording on failure
		video: 'retain-on-failure',

		// Viewport settings
		viewport: { width: 1280, height: 720 },

		// Action timeout
		actionTimeout: 10000,

		// Navigation timeout
		navigationTimeout: 30000,
	},

	// Test projects for different browsers and viewports
	projects: [
		{
			name: 'chromium-desktop',
			use: {
				...devices['Desktop Chrome'],
			},
		},
		{
			name: 'chromium-mobile',
			use: {
				...devices['Pixel 5'],
			},
		},
		{
			name: 'chromium-tablet',
			use: {
				...devices['iPad Pro 11'],
			},
		},
	],

	// Web server configuration - starts the SvelteKit dev server before tests
	webServer: {
		command: 'npm run dev',
		url: 'http://localhost:5173',
		reuseExistingServer: !process.env.CI,
		timeout: 120000,
		stdout: 'pipe',
		stderr: 'pipe',
	},

	// Output directory for test artifacts
	outputDir: 'test-results',

	// Global timeout for each test
	timeout: 60000,

	// Expect configuration
	expect: {
		timeout: 10000,
	},
});
