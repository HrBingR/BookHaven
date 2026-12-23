import { createContext } from 'react';

export interface KindleSettings {
    host: string;
    username: string;
    port: number;
    starttls: boolean;
    from_address: string;
    kindle_address: string;
}

export const KindleContext = createContext<{
    settings: KindleSettings | null;
    update: (settings: KindleSettings | null) => void;
}>({ settings: null, update: () => {} });
