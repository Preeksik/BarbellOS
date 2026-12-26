import { useQuery } from "@tanstack/react-query";
import {
  type DiaryDay,
  type HealthRecovery,
  type HealthTypeSummary,
  type Targets,
  type TrainingSeason,
  type Weight,
  api,
} from "../../lib/api";
import { WEIGHT_KEY, diaryQueryKey, targetsQueryKey, trainingSeasonKey } from "../../lib/offline";

/**
 * Dane plakietek: te same klucze co na ekranach, więc nic nie pobiera się dwa razy, a bez sieci
 * widać kopię z telefonu. `load: false` tylko czyta pamięć, bez żadnego zapytania.
 */
export function useShellData({ today, day = today, load }: { today: string; day?: string; load: boolean }) {
  const enabled = load;
  const season = useQuery({
    queryKey: trainingSeasonKey(today),
    queryFn: () => api.get<TrainingSeason>(`/api/training/season?today=${today}`),
    enabled,
  });
  const diary = useQuery({
    queryKey: diaryQueryKey(day),
    queryFn: () => api.get<DiaryDay>(`/api/diary/${day}`),
    enabled,
  });
  const targets = useQuery({
    queryKey: targetsQueryKey(day),
    queryFn: () => api.get<Targets>(`/api/targets/${day}`),
    enabled,
  });
  const recovery = useQuery({
    queryKey: ["health-recovery", today],
    queryFn: () => api.get<HealthRecovery>(`/api/health/recovery?today=${today}`),
    enabled,
  });
  const weight = useQuery({
    queryKey: WEIGHT_KEY,
    queryFn: () => api.get<Weight>(`/api/weight?today=${today}`),
    enabled,
  });
  const health = useQuery({
    queryKey: ["health-summary"],
    queryFn: () => api.get<HealthTypeSummary[]>("/api/health/summary"),
    enabled,
  });
  return {
    season: season.data,
    diary: diary.data,
    targets: targets.data,
    recovery: recovery.data,
    weight: weight.data,
    health: health.data,
  };
}
