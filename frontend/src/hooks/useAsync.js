import { useCallback, useEffect, useState } from 'react';

/**
 * Manage async request lifecycle: loading, data, error, and unauthorized states.
 * @param {Function} asyncFn
 * @param {Array} deps
 */
export function useAsync(asyncFn, deps = []) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [unauthorized, setUnauthorized] = useState(false);

  const execute = useCallback(async (...args) => {
    setLoading(true);
    setError(null);
    setUnauthorized(false);
    try {
      const result = await asyncFn(...args);
      setData(result);
      return result;
    } catch (err) {
      if (err?.isUnauthorized || err?.status === 401) {
        setUnauthorized(true);
      }
      setError(err?.message || 'Failed to load data.');
      return null;
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    execute();
  }, [execute]);

  return { data, setData, loading, error, unauthorized, refetch: execute };
}
