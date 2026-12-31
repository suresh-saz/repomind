export type Ref = { id: string; kind: string; path: string; start: number; end: number; route: string; model: boolean; tag: string; lang: string };
export type Step = Ref & { via: string; depth: number; confidence: "resolved" | "inferred"; relation: string; call_site: string };
export type Risk = { score: number; level: string; uses_history: boolean; note: string; coupled_files: { path: string; together: number }[]; factors: { name: string; value: number; weight: number; detail: string }[] };
export type Evidence = Ref & { ref: string; why: string; source: string };
export type Repo = { id: number; name: string; status: string; detail: Record<string, any> };
export type Settings = { ai: boolean; model: string; provider?: string; embeddings: { mode: string; note: string }; local_runner: boolean };

export type Preset = { label: string; provider: string; base_url: string; model: string; needs_key: boolean; help: string };
export type AIConfig = { provider: string; base_url: string; model: string; key_set: boolean; presets: Record<string, Preset>; can_edit: boolean; ai: boolean };
export type ReviewSymbol = { id: string; path: string; score: number; level: string; affected: number; routes: string[]; test_files: string[]; top_factor: string };
export type ReviewResult = { files: string[]; symbols: ReviewSymbol[]; findings: string[]; tests_to_run: string[]; level: string; summary: string; mode: string; warning?: string; note: string };
