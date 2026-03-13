/**
 * Polling Utilities
 * Provides backoff strategies for efficient polling
 */

/**
 * Calculate next polling interval using linear backoff
 * @param {number} attemptCount - Current polling attempt (0-indexed)
 * @param {Object} options - Configuration options
 * @param {number} options.initialInterval - Starting interval in ms (default: 1000)
 * @param {number} options.maxInterval - Maximum interval in ms (default: 5000)
 * @param {number} options.increment - Increment per attempt in ms (default: 1000)
 * @returns {number} Next polling interval in ms
 */
export function calculateLinearBackoff(attemptCount, options = {}) {
  const {
    initialInterval = 1000,
    maxInterval = 5000,
    increment = 1000,
  } = options;

  const nextInterval = initialInterval + attemptCount * increment;
  return Math.min(nextInterval, maxInterval);
}

/**
 * Calculate next polling interval using exponential backoff
 * @param {number} attemptCount - Current polling attempt (0-indexed)
 * @param {Object} options - Configuration options
 * @param {number} options.initialInterval - Starting interval in ms (default: 1000)
 * @param {number} options.maxInterval - Maximum interval in ms (default: 10000)
 * @param {number} options.multiplier - Exponential multiplier (default: 2)
 * @returns {number} Next polling interval in ms
 */
export function calculateExponentialBackoff(attemptCount, options = {}) {
  const {
    initialInterval = 1000,
    maxInterval = 10000,
    multiplier = 2,
  } = options;

  const nextInterval = initialInterval * Math.pow(multiplier, attemptCount);
  return Math.min(nextInterval, maxInterval);
}

/**
 * Polling strategy factory
 * @param {string} strategy - 'linear' or 'exponential'
 * @param {Object} options - Strategy-specific options
 * @returns {Function} Function that takes attemptCount and returns interval
 */
export function createPollingStrategy(strategy = "linear", options = {}) {
  switch (strategy) {
    case "exponential":
      return (attemptCount) =>
        calculateExponentialBackoff(attemptCount, options);
    case "linear":
    default:
      return (attemptCount) => calculateLinearBackoff(attemptCount, options);
  }
}

/**
 * Adaptive polling strategy selector
 * Chooses strategy based on task characteristics
 * @param {Object} taskInfo - Information about the task
 * @param {number} taskInfo.estimatedDuration - Estimated duration in ms
 * @param {string} taskInfo.priority - 'high', 'medium', 'low'
 * @returns {Object} Strategy configuration
 */
export function selectAdaptiveStrategy(taskInfo = {}) {
  const { estimatedDuration = 0, priority = "medium" } = taskInfo;

  // For quick tasks (< 30s), use fixed interval
  if (estimatedDuration < 30000) {
    return {
      strategy: "linear",
      options: {
        initialInterval: 1000,
        maxInterval: 1000,
        increment: 0,
      },
    };
  }

  // For medium tasks (30s - 2min), use linear backoff
  if (estimatedDuration < 120000) {
    return {
      strategy: "linear",
      options: {
        initialInterval: 1000,
        maxInterval: 3000,
        increment: 500,
      },
    };
  }

  // For long tasks (> 2min), use exponential backoff
  return {
    strategy: "exponential",
    options: {
      initialInterval: 1000,
      maxInterval: 10000,
      multiplier: 1.5,
    },
  };
}
