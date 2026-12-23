import { useEffect, useState, type PropsWithChildren } from 'react';
import apiClient from '../utilities/apiClient';
import { KindleContext, type KindleSettings } from './KindleContext';

export default function KindleProvider({ isLoggedIn, children }: PropsWithChildren<{ isLoggedIn: boolean }>) {
  const [kindle, setKindle] = useState<KindleSettings | null>(null);
  useEffect(() => {
    setKindle(null);
    if (!isLoggedIn) return;
    const controller = new AbortController();
    apiClient.get('/api/user/kindle', { signal: controller.signal })
      .then(({ data }) => setKindle(data.settings))
      .catch(() => { /* Keep the action hidden if settings are unavailable. */ });
    return () => controller.abort();
  }, [isLoggedIn]);

  return (
    <KindleContext.Provider value={{ settings: isLoggedIn ? kindle : null, update: setKindle }}>
      {children}
    </KindleContext.Provider>
  );
}
