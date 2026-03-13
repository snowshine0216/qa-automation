import {
  calculateLinearBackoff,
  calculateExponentialBackoff,
  createPollingStrategy,
  selectAdaptiveStrategy,
} from "../polling-utils.js";

function assert(condition, message) {
  if (!condition) {
    console.error(`❌ FAIL: ${message}`);
    process.exit(1);
  } else {
    console.log(`✅ PASS: ${message}`);
  }
}

console.log("Running Polling Utils Tests...");

// Test calculateLinearBackoff
assert(
  calculateLinearBackoff(0, { initialInterval: 1000 }) === 1000,
  "Linear backoff attempt 0"
);
assert(
  calculateLinearBackoff(2, { initialInterval: 1000, increment: 1000 }) === 3000,
  "Linear backoff attempt 2"
);
assert(
  calculateLinearBackoff(10, { initialInterval: 1000, increment: 1000, maxInterval: 5000 }) === 5000,
  "Linear backoff max cap"
);

// Test calculateExponentialBackoff
assert(
  calculateExponentialBackoff(0, { initialInterval: 1000 }) === 1000,
  "Exponential backoff attempt 0"
);
assert(
  calculateExponentialBackoff(3, { initialInterval: 1000, multiplier: 2 }) === 8000,
  "Exponential backoff attempt 3 (1000 * 2^3)"
);
assert(
  calculateExponentialBackoff(10, { initialInterval: 1000, maxInterval: 10000 }) === 10000,
  "Exponential backoff max cap"
);

// Test createPollingStrategy
const linearStrategy = createPollingStrategy("linear", { initialInterval: 1000, increment: 500 });
assert(linearStrategy(0) === 1000, "Created linear strategy attempt 0");
assert(linearStrategy(1) === 1500, "Created linear strategy attempt 1");

// Test selectAdaptiveStrategy
const quickTask = selectAdaptiveStrategy({ estimatedDuration: 10000 });
assert(quickTask.strategy === "linear", "Quick task uses linear strategy");
assert(quickTask.options.increment === 0, "Quick task has 0 increment");

const mediumTask = selectAdaptiveStrategy({ estimatedDuration: 60000 });
assert(mediumTask.strategy === "linear", "Medium task uses linear strategy");
assert(mediumTask.options.increment > 0, "Medium task has +ve increment");

const longTask = selectAdaptiveStrategy({ estimatedDuration: 300000 });
assert(longTask.strategy === "exponential", "Long task uses exponential strategy");

console.log("All tests passed!");
