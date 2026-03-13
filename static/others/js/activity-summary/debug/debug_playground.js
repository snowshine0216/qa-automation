/**
 * Debug Playground for Activity Summary
 * 
 * Logic Sandbox to test DualPollingService state machine.
 * simulates the "Business Logic" of handling two parallel async tasks.
 * 
 * Run with: node static/others/js/activity-summary/debug/debug_playground.js
 */

const EventEmitter = require('events');

// --- Mocks & Stubs ---

// Config Stub
const CONFIG = {
    polling: { interval: 500, timeout: 5000 }
};

// Enum Stub
const TaskStatus = {
    PENDING: 'PENDING',
    FETCHING: 'FETCHING',
    COMPLETED: 'COMPLETED',
    FAILED: 'FAILED',
    TIMEOUT: 'TIMEOUT'
};
const TERMINAL_STATES = new Set(['COMPLETED', 'FAILED', 'TIMEOUT']);

/**
 * Mock API Service
 * Simulates backend processing with random delays
 */
class MockAPI {
    constructor(name, durationMs = 2000, shouldFail = false) {
        this.name = name;
        this.durationMs = durationMs;
        this.shouldFail = shouldFail;
        this.startTime = Date.now();
        this.status = TaskStatus.PENDING;
    }

    async getStatus(taskId) {
        const elapsed = Date.now() - this.startTime;
        const percent = Math.min(100, Math.floor((elapsed / this.durationMs) * 100));

        if (elapsed > this.durationMs) {
            if (this.shouldFail) return { status: TaskStatus.FAILED, error: 'Random Chaos Error' };
            return { 
                status: TaskStatus.COMPLETED, 
                result: { summary: `${this.name} Summary Data` } 
            };
        }

        return { 
            status: TaskStatus.FETCHING, 
            progress: { percent: percent, message: `Processing ${this.name}...` } 
        };
    }
}

/**
 * Simplified logic of DualPollingService for verification
 */
class DualPollingSandbox {
    constructor(apiGitHub, apiJira) {
        this.apiGitHub = apiGitHub;
        this.apiJira = apiJira;
        this.interval = null;
        this.isRunning = false;
        // Event emitter for logging
        this.events = new EventEmitter();
    }

    start() {
        if (this.isRunning) return;
        this.isRunning = true;
        console.log(">>> Starting Dual Polling...");

        this.interval = setInterval(async () => {
            if (!this.isRunning) return;

            try {
                // Parallel Fetch
                const [ghState, jiraState] = await Promise.all([
                    this.apiGitHub.getStatus('gh-1'),
                    this.apiJira.getStatus('jira-1')
                ]);

                this.logState(ghState, jiraState);

                // Check Completion
                const ghDone = TERMINAL_STATES.has(ghState.status);
                const jiraDone = TERMINAL_STATES.has(jiraState.status);

                if (ghDone && jiraDone) {
                    this.stop();
                    console.log(">>> BOTH TRASKS COMPLETE!");
                    console.log("GitHub Result:", ghState);
                    console.log("Jira Result:", jiraState);
                    this.events.emit('complete');
                }

            } catch (err) {
                console.error("Polling Error:", err);
                this.stop();
            }

        }, CONFIG.polling.interval);
    }

    stop() {
        if (this.interval) clearInterval(this.interval);
        this.isRunning = false;
        console.log(">>> Polling Stopped.");
    }

    logState(gh, jira) {
        const ghP = gh.progress ? `${gh.progress.percent}%` : gh.status;
        const jiraP = jira.progress ? `${jira.progress.percent}%` : jira.status;
        console.log(`[Poll] GitHub: [${ghP}] | Jira: [${jiraP}]`);
    }
}

// --- Main Execution ---

async function runScenario() {
    console.log("--- SCENARIO 1: Happy Path (Both Succeed) ---");
    const mockGH = new MockAPI("GitHub", 2000); // 2s
    const mockJira = new MockAPI("Jira", 3500);   // 3.5s

    const service = new DualPollingSandbox(mockGH, mockJira);
    
    // Run
    service.start();

    // Wait for completion
    await new Promise(resolve => service.events.once('complete', resolve));

    console.log("\n--- SCENARIO 2: Partial Failure ---");
    const mockGH_Fail = new MockAPI("GitHub", 1500, true); // Fails
    const mockJira_Slow = new MockAPI("Jira", 2500);       // Succeeds

    const service2 = new DualPollingSandbox(mockGH_Fail, mockJira_Slow);
    service2.start();
}

runScenario();
