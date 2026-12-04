/** Simulated network latency. Remove when real FastAPI endpoints are connected. */
export const delay = <T,>(value: T, ms = 350): Promise<T> => new Promise((r) => setTimeout(() => r(structuredClone(value)), ms));
