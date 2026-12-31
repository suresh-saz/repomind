export async function api<T = any>(path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const token = sessionStorage.getItem("token");
  if (token) headers.Authorization = `Bearer ${token}`;
  const isForm = body instanceof FormData;
  if (body && !isForm) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: body ? "POST" : "GET",
      headers,
      body: body ? (isForm ? (body as FormData) : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  const data = await res.json().catch(() => null);
  if (res.status === 401 && token) window.dispatchEvent(new Event("signed-out"));
  if (!res.ok) {
    const detail = Array.isArray(data?.detail)
      ? data.detail.map((d: any) => `${d.loc?.at(-1)}: ${d.msg}`).join(", ")
      : data?.detail;
    throw new Error(detail || `Request failed (${res.status}). Check that the backend is running.`);
  }
  return data as T;
}

export async function download(path: string, fallback: string) {
  const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${sessionStorage.getItem("token")}` } });
  if (!res.ok) throw new Error(`Download failed (${res.status})`);
  const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? fallback;
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
}
