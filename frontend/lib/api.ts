import { BASE_URL } from "@/lib/constants";

export const fetcher = (path: string) =>
  fetch(`${BASE_URL}${path}`).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });
