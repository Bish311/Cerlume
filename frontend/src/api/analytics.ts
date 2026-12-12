import { useQuery } from "@tanstack/react-query";
import { requireToken } from "./auth";
import { apiFetch } from "./client";
import type { AnalyticsSummary } from "./types";

export function useAnalyticsSummary() {
  return useQuery({
    queryKey: ["analytics", "summary"],
    queryFn: async () =>
      apiFetch<AnalyticsSummary>(
        "/api/analytics/summary",
        {},
        await requireToken(),
      ),
  });
}
