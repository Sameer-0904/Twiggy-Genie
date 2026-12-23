"use client";

import { useState } from "react";
import { AlertCircle, Check, ChevronRight, Code2 } from "lucide-react";

import { cn } from "@/components/ui/primitives";
import { formatToolHumanActivity } from "@/lib/formatters";
import type { GenieToolCallRecord } from "@/types/api";

function getStepTitle(toolName: string): string {
  switch (toolName) {
    case "search_restaurants":
      return "Searched kitchens";
    case "get_menu":
      return "Checked menu & allergens";
    case "add_to_cart":
      return "Updated cart";
    case "view_cart":
      return "Verified cart pricing";
    case "preview_order":
      return "Prepared order preview";
    case "place_order":
      return "Confirmed order";
    case "track_order":
      return "Checked order status";
    case "cancel_order":
      return "Processed cancellation";
    default:
      return toolName.replaceAll("_", " ");
  }
}

export function ToolActivityTrace({
  toolCalls,
  isStreaming = false,
}: {
  toolCalls: GenieToolCallRecord[];
  isStreaming?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const [showRawArgs, setShowRawArgs] = useState(false);

  if ((!toolCalls || toolCalls.length === 0) && !isStreaming) return null;

  if ((!toolCalls || toolCalls.length === 0) && isStreaming) {
    return (
      <div className="mb-1 inline-flex items-center gap-2 py-1 text-xs text-[var(--text-secondary)]">
        <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--accent-gold)]" />
        <span className="italic text-[var(--text-primary)]">Understanding your craving...</span>
      </div>
    );
  }

  const hasRunning = toolCalls.some((t) => t.status === "running");
  const hasFailure = toolCalls.some((t) => t.status === "failed" || t.status === "blocked");
  const totalMs = toolCalls.reduce((sum, item) => sum + (item.duration_ms || 0), 0);
  const activeCall = toolCalls[toolCalls.length - 1];

  return (
    <div className="mb-1.5">
      {/* Whisper-quiet single inline reasoning pill */}
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="group inline-flex items-center gap-2 rounded-full py-1 text-xs text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
      >
        {hasRunning || isStreaming ? (
          <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--accent-gold)]" />
        ) : hasFailure ? (
          <AlertCircle className="h-3.5 w-3.5 text-[#E8B872]" />
        ) : (
          <Check className="h-3.5 w-3.5 text-[var(--diet-veg)]" />
        )}

        <span className={cn((hasRunning || isStreaming) && "italic text-[var(--text-primary)]")}>
          {hasRunning
            ? `${formatToolHumanActivity(activeCall.tool_name)}...`
            : isStreaming
              ? "Selecting best safe options..."
              : `Checked ${toolCalls.length} step${toolCalls.length > 1 ? "s" : ""}${
                  totalMs > 0 ? ` · ${totalMs}ms` : ""
                }`}
        </span>

        <ChevronRight
          className={cn(
            "h-3.5 w-3.5 text-[var(--text-muted)] transition-transform duration-150 group-hover:text-[var(--text-primary)]",
            expanded && "rotate-90",
          )}
        />
      </button>

      {/* Clean Stepped Vertical Reasoning Drawer */}
      {expanded ? (
        <div className="mt-1.5 rounded-2xl border border-[var(--border-subtle)]/80 bg-[#18130F] px-3.5 py-3">
          <div className="mb-2 flex items-center justify-between text-[11px] text-[var(--text-muted)]">
            <span className="font-medium uppercase tracking-wider">Kitchen Tool Activity</span>
            <button
              type="button"
              onClick={() => setShowRawArgs((v) => !v)}
              className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-white/5 hover:text-[var(--text-primary)]"
            >
              <Code2 className="h-3 w-3" />
              {showRawArgs ? "Hide args" : "Raw args"}
            </button>
          </div>

          <div className="relative space-y-2.5 pl-4">
            <div
              aria-hidden="true"
              className="absolute bottom-1.5 left-[5px] top-1.5 w-[1px] bg-[var(--border-subtle)]"
            />
            {toolCalls.map((call) => (
              <div key={call.tool_call_id} className="relative">
                <span
                  className={cn(
                    "absolute -left-4 top-1.5 h-2.5 w-2.5 rounded-full border-2 border-[#18130F]",
                    call.status === "running"
                      ? "bg-[var(--accent-gold)] animate-pulse"
                      : call.status === "completed"
                        ? "bg-[var(--diet-veg)]"
                        : "bg-[#C94A4A]",
                  )}
                />
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-[var(--text-primary)]">
                      {getStepTitle(call.tool_name)}
                    </span>
                    <span className="font-mono-tabular text-[10px] text-[var(--text-muted)]">
                      {call.tool_name}
                    </span>
                  </div>
                  {call.duration_ms > 0 ? (
                    <span className="font-mono-tabular text-[10px] text-[var(--text-muted)]">
                      {call.duration_ms}ms
                    </span>
                  ) : null}
                </div>
                <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                  {call.summary}
                </p>
                {showRawArgs && Object.keys(call.arguments || {}).length > 0 ? (
                  <pre className="font-mono-tabular mt-1 overflow-x-auto rounded bg-[#120E0B] p-2 text-[10px] text-[var(--text-muted)]">
                    {JSON.stringify(call.arguments, null, 2)}
                  </pre>
                ) : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
