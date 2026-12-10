/** Client for KHAGOLANVESH Intelligence. */

export type IntelligenceMode = "simple" | "scientific" | "research";

export interface Citation {
  label: string;
  href: string;
  kind?: string;
}

export interface IntelligenceAnswer {
  mode: IntelligenceMode;
  intent: string;
  answer: string[];
  citations: Citation[];
  data: Record<string, unknown>;
  engine: string;
  disclaimer: string;
}

export interface IntelligenceMeta {
  name: string;
  engine: string;
  engine_kind: string;
  modes: IntelligenceMode[];
  limits: string;
  registries: { concepts: number; calculations: number };
  suggested_questions: string[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep status text */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const intelligence = {
  meta: () => request<IntelligenceMeta>("/intelligence/meta"),
  ask: (question: string, mode: IntelligenceMode) =>
    request<IntelligenceAnswer>("/intelligence/ask", {
      method: "POST",
      body: JSON.stringify({ question, mode }),
    }),
};
