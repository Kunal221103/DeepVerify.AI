import api from "./api";

export function downloadReport(scanId) {
    const baseUrl = String(api.defaults.baseURL || "").replace(/\/+$/, "");
    return `${baseUrl}/report/${encodeURIComponent(scanId)}`;
}
