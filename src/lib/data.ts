import { useEffect, useState } from 'react';

const cache = new Map<string, Promise<unknown>>();

export function loadJson<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    cache.set(
      file,
      fetch(`./data/${file}`)
        .then((r) => {
          if (!r.ok) throw new Error(`data ${file} unavailable (${r.status})`);
          return r.json();
        })
        .catch((err) => {
          cache.delete(file);
          throw err;
        }),
    );
  }
  return cache.get(file) as Promise<T>;
}

export function useJson<T>(file: string | null): { data: T | null; error: string | null; loading: boolean } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!!file);

  useEffect(() => {
    let alive = true;
    if (!file) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    loadJson<T>(file)
      .then((d) => {
        if (alive) {
          setData(d);
          setLoading(false);
        }
      })
      .catch((e) => {
        if (alive) {
          setError(String(e.message || e));
          setLoading(false);
        }
      });
    return () => {
      alive = false;
    };
  }, [file]);

  return { data, error, loading };
}
