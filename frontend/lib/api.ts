const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const APP_NAME = "nexus_agent";

export function getLoginUrl(): string {
  return `${API_URL}/auth/login`;
}

export async function getUser(token: string) {
  try {
    const res = await fetch(`${API_URL}/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function createSession(userId: string): Promise<string> {
  const res = await fetch(
    `${API_URL}/apps/${APP_NAME}/users/${userId}/sessions`,
    { method: "POST", headers: { "Content-Type": "application/json" } }
  );
  if (!res.ok) throw new Error(`Failed to create session: ${res.status}`);
  const session = await res.json();
  return session.id;
}

export async function* streamChat(
  userId: string,
  sessionId: string,
  message: string
): AsyncGenerator<string> {
  const res = await fetch(`${API_URL}/run_sse?user_id=${userId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({
      app_name: APP_NAME,
      user_id: userId,
      session_id: sessionId,
      streaming: true,
      new_message: {
        role: "user",
        parts: [{ text: message }],
      },
    }),
  });

  if (!res.ok || !res.body) {
    throw new Error(`API error: ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let fullText = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("data: ")) {
        const data = line.slice(6);
        if (data === "[DONE]") return;
        try {
          const parsed = JSON.parse(data);
          const parts = parsed?.content?.parts;
          if (!parts) continue;

          if (parsed.partial === true) {
            // Streaming chunk — accumulate for live display
            for (const part of parts) {
              if (part.text) fullText += part.text;
            }
            yield fullText;
          } else {
            // Final complete event — use as definitive (has sources appended)
            let finalText = "";
            for (const part of parts) {
              if (part.text) finalText += part.text;
            }
            if (finalText) {
              fullText = finalText;
              yield fullText;
            }
          }
        } catch {
          // Incomplete JSON, skip
        }
      }
    }
  }
}
