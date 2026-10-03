import {
    Activity,
    ShieldCheck,
} from "lucide-react";

import { Link } from "react-router-dom";
import useSystemHealth from "../../hooks/useSystemHealth";


export default function Navbar() {
    const { health, loading } = useSystemHealth();
    const apiOnline = health?.status === "healthy";
    const statusText = loading
        ? "Checking API"
        : apiOnline
            ? "API Connected"
            : "API Unavailable";
    const statusTone = loading
        ? "border-blue-500/10 bg-blue-500/5"
        : apiOnline
            ? "border-emerald-500/10 bg-emerald-500/5"
            : "border-rose-500/10 bg-rose-500/5";
    const labelTone = loading
        ? "text-blue-400"
        : apiOnline
            ? "text-emerald-400"
            : "text-rose-400";

    return (

        <header className="
            sticky
            top-0
            z-40
            h-16
            border-b
            border-slate-800
            bg-slate-950/95
            backdrop-blur
        ">

            <div className="
                flex
                h-full
                items-center
                justify-between
                px-5
                sm:px-6
            ">


                {/* ==================================================
                    BRAND
                ================================================== */}

                <Link
                    to="/"
                    className="
                        flex
                        items-center
                        gap-3
                        no-underline
                    "
                >

                    <div className="
                        flex
                        h-9
                        w-9
                        items-center
                        justify-center
                        rounded-xl
                        border
                        border-blue-500/20
                        bg-blue-500/10
                    ">

                        <ShieldCheck
                            size={20}
                            className="text-blue-400"
                        />

                    </div>


                    <div>

                        <h1 className="
                            text-base
                            font-bold
                            tracking-tight
                            text-slate-100
                        ">
                            DeepVerify AI
                        </h1>


                        <p className="
                            hidden
                            text-[9px]
                            uppercase
                            tracking-[0.16em]
                            text-slate-600
                            sm:block
                        ">
                            Deepfake Detection
                        </p>

                    </div>

                </Link>


                {/* ==================================================
                    STATUS
                ================================================== */}

                <div className="
                    flex
                    items-center
                    gap-3
                ">

                    <div className={`
                        hidden
                        items-center
                        gap-2
                        rounded-xl
                        border
                        px-3
                        py-2
                        sm:flex
                        ${statusTone}
                    `}>

                        <Activity
                            size={14}
                            className={loading ? "animate-pulse" : ""}
                        />


                        <span className={`
                            text-[10px]
                            font-semibold
                            uppercase
                            tracking-wider
                            ${labelTone}
                        `}>
                            {statusText}
                        </span>

                    </div>

                </div>

            </div>

        </header>

    );
}
