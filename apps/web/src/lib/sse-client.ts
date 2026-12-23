import { API_BASE_URL } from "@/config/constants";
import { parseErrorResponse } from "@/lib/api-client";
import { getStoredAccessToken } from "@/lib/auth";
import type { GenieSSEEvent } from "@/types/api";

export function parseSseFrame(rawBlock: string): GenieSSEEvent | null {
  const lines = rawBlock.replace(/\r\n/g, "\n").split("\n");
  let eventName = "";
  const dataParts: string[] = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataParts.push(line.slice(5).trimStart());
    }
  }

  if (!eventName || dataParts.length === 0) {
    return null;
  }

  try {
    const parsedData = JSON.parse(dataParts.join("\n"));
    return { event: eventName, data: parsedData } as GenieSSEEvent;
  } catch {
    return null;
  }
}

export async function streamGenieChat({
  message,
  conversationId,
  signal,
  onEvent,
}: {
  message: string;
  conversationId: string | null;
  signal?: AbortSignal;
  onEvent: (event: GenieSSEEvent) => void;
}): Promise<void> {
  const token = getStoredAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/genie/chat`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
    }),
    signal,
  });

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (!response.body) {
    throw new Error("Streaming response body is unavailable.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (value) {
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
        let boundaryIdx = buffer.indexOf("\n\n");
        while (boundaryIdx !== -1) {
          const block = buffer.slice(0, boundaryIdx);
          buffer = buffer.slice(boundaryIdx + 2);
          const parsed = parseSseFrame(block);
          if (parsed) {
            onEvent(parsed);
          }
          boundaryIdx = buffer.indexOf("\n\n");
        }
      }
      if (done) break;
    }

    if (buffer.trim()) {
      const trailing = parseSseFrame(buffer.trim());
      if (trailing) {
        onEvent(trailing);
      }
    }
  } finally {
    reader.releaseLock();
  }
}
