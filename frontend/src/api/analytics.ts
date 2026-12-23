import { useQuery } from "@tanstack/react-query";
import { requireToken } from "./auth";
import { apiFetch } from "./client";
import { isAnalyticsSummary } from "./analytics-guards";

export function useAnalyticsSummary() {
  return useQuery({
    queryKey: ["analytics", "summary"],
    queryFn: async () =>
      apiFetch(
        "/api/analytics/summary",
        {},
        isAnalyticsSummary,
        await requireToken(),
      ),
  });
}
