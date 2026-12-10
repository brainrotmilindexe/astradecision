/** Client for the knowledge endpoints (concepts, tree, unified search). */

const BASE = "/api";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${BASE}${path}`);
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

export interface Concept {
  id: string;
  term: string;
  aliases: string[];
  category: string;
  plain: string;
  technical: string;
  formula: string | null;
  source: string;
  page: string;
}

export interface ConceptsResponse {
  count: number;
  concepts: Concept[];
  note: string;
}

export interface KnowledgeLink {
  label: string;
  href: string;
}

export interface KnowledgeNode {
  id: string;
  label: string;
  level: number;
  summary: string;
  value: string | number | boolean | null;
  unit: string;
  status: string | null;
  detail: string | null;
  formula: string | null;
  source: string | null;
  concept_id: string | null;
  links: KnowledgeLink[];
  children: KnowledgeNode[];
}

export interface KnowledgeTreeResponse {
  object: string;
  identity: {
    designation: string;
    full_name?: string | null;
    classification?: string | null;
    calculation_version: string;
    domains?: string[];
  };
  status_summary: Record<string, number>;
  input_digest: string;
  tree: KnowledgeNode;
  note: string;
}

export interface SearchHit {
  id: string;
  title: string;
  category: string;
  summary: string;
  href: string;
  match: "concept" | "calculation" | "experiment" | "page" | "asteroid";
}

export interface SearchResponse {
  query: string;
  counts: Record<string, number>;
  total: number;
  results: {
    concepts: SearchHit[];
    asteroids: SearchHit[];
    calculations: SearchHit[];
    experiments: SearchHit[];
    pages: SearchHit[];
  };
  note: string;
}

export const knowledge = {
  concepts: () => request<ConceptsResponse>("/knowledge/concepts"),
  concept: (id: string) => request<Concept>(`/knowledge/concepts/${encodeURIComponent(id)}`),
  tree: (identifier: string) =>
    request<KnowledgeTreeResponse>(`/knowledge/tree/${encodeURIComponent(identifier)}`),
  search: (query: string, limit = 8) =>
    request<SearchResponse>(`/knowledge/search?q=${encodeURIComponent(query)}&limit=${limit}`),
};
