import {
    Activity,
    CheckCircle2,
    CircleHelp,
    LoaderCircle,
    Server,
    ShieldCheck,
} from "lucide-react";

import useSystemHealth from "../../hooks/useSystemHealth";


const videoModels = [
    ["image_model_2", "Still-image AI detector"],
    ["image_model_3", "SDXL still-image detector"],
    ["video_model_4", "VideoMAE video detector"],
];


function modelState(model) {
    switch (model?.state) {
        case "loading":
            return { label: "Loading", tone: "text-blue-400", pending: true };
        case "ready":
            return { label: "Ready", tone: "text-emerald-400", pending: false };
        case "unavailable":
            return { label: "Unavailable", tone: "text-rose-400", pending: false };
        case "not_loaded":
            return { label: "On demand", tone: "text-blue-400", pending: false };
        default:
            return { label: "Unknown", tone: "text-slate-500", pending: false };
    }
}


export default function SystemStatus() {
    const { health, loading, error } = useSystemHealth();
    const apiOnline = health?.status === "healthy";
    const overallLabel = loading
        ? "Checking"
        : apiOnline
            ? "API connected"
            : "API unavailable";
    const overallTone = loading
        ? "text-blue-400"
        : apiOnline
            ? "text-emerald-400"
            : "text-rose-400";
    const OverallIcon = loading ? LoaderCircle : apiOnline ? CheckCircle2 : CircleHelp;

    return (
        <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5 shadow-lg sm:p-6">
            <div className="flex items-start justify-between gap-3">
                <div>
                    <div className="flex items-center gap-2">
                        <Activity size={18} className="text-blue-400" />
                        <h2 className="text-lg font-semibold">System Status</h2>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                        Live API health and model loading state
                    </p>
                </div>
                <div className={`flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950/70 px-2.5 py-1.5 ${overallTone}`}>
                    <OverallIcon size={14} className={loading ? "animate-spin" : ""} />
                    <span className="text-[10px] font-bold uppercase tracking-wider">
                        {overallLabel}
                    </span>
                </div>
            </div>

            <div className="mt-6 divide-y divide-slate-800">
                <StatusRow
                    icon={Server}
                    name="Backend API"
                    detail={error ? "Health check failed" : "Analysis service"}
                    status={loading ? "Checking" : apiOnline ? "Connected" : "Unavailable"}
                    tone={overallTone}
                    pending={loading}
                />
                {videoModels.map(([key, label]) => {
                    const model = health?.models?.[key];
                    const state = modelState(model);
                    return (
                        <StatusRow
                            key={key}
                            icon={ShieldCheck}
                            name={label}
                            detail={model?.task === "temporal_video_classification"
                                ? `${model.model} · ${model.frames_per_clip}-frame clips`
                                : model?.model || "Video frame detector"}
                            status={loading ? "Checking" : state.label}
                            tone={loading ? "text-blue-400" : state.tone}
                            pending={loading || state.pending}
                        />
                    );
                })}
            </div>

            <p className="mt-5 rounded-xl border border-slate-800 bg-slate-950/50 px-3 py-2.5 text-[10px] leading-5 text-slate-500">
                Models load when first used. Still-image classifiers are limited to image scans; VideoMAE is reserved for video scans.
            </p>
        </section>
    );
}


function StatusRow({ icon: Icon, name, detail, status, tone, pending }) {
    return (
        <div className="flex items-center gap-3 py-3.5 first:pt-0 last:pb-0">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-950 text-slate-500">
                <Icon size={17} />
            </div>
            <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-slate-300">{name}</p>
                <p className="mt-0.5 truncate text-[10px] text-slate-600">{detail}</p>
            </div>
            <div className={`flex shrink-0 items-center gap-1.5 ${tone}`}>
                {pending ? <LoaderCircle size={14} className="animate-spin" /> : <span className="h-1.5 w-1.5 rounded-full bg-current" />}
                <span className="text-[9px] font-semibold uppercase tracking-wider sm:text-[10px]">
                    {status}
                </span>
            </div>
        </div>
    );
}
