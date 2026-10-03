import { useCallback, useEffect, useState } from "react";
import api from "../services/api";


export default function useSystemHealth() {
    const [health, setHealth] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(false);

    const refresh = useCallback(async () => {
        setLoading(true);
        try {
            const response = await api.get("/health", { timeout: 8000 });
            setHealth(response.data);
            setError(false);
        } catch {
            setHealth(null);
            setError(true);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        refresh();
    }, [refresh]);

    return { health, loading, error, refresh };
}
