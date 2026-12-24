import type { AccountTier, AiLimit } from "./api";

/**
 * Limity AI według planu konta (etap 8, krok 4). Liczy i egzekwuje je serwer
 * (`core/ai_limits.py`); tutaj jest tylko sposób pokazania.
 */

export const AI_USAGE_KEY = ["ai-usage"] as const;

export const TIER_LABEL: Record<AccountTier, string> = { free: "Free", pro: "Pro" };

/** „locked”: funkcji nie ma w planie, „full”: limit miesiąca wykorzystany. */
export type LimitState = "locked" | "full" | "ok";

export function limitState(limit: Pick<AiLimit, "limit" | "remaining">): LimitState {
  if (limit.limit === 0) return "locked";
  return limit.remaining === 0 ? "full" : "ok";
}

export function limitText(limit: Pick<AiLimit, "limit" | "used" | "remaining">): string {
  return limitState(limit) === "locked" ? "tylko Pro" : `${limit.used} / ${limit.limit}`;
}

/** Wypełnienie paska od 0 do 1. Po przejściu z Pro na Free zużycie bywa większe niż limit. */
export function limitShare(limit: Pick<AiLimit, "limit" | "used">): number {
  return limit.limit > 0 ? Math.min(1, limit.used / limit.limit) : 0;
}

/**
 * Czy układanie i ocena planu przez AI są poza planem konta. Nieznany plan (brak sesji
 * w pamięci) niczego nie blokuje: decyduje serwer, a jego odmowa trafia na ekran.
 */
export function planAiLocked(tier: AccountTier | undefined): boolean {
  return tier === "free";
}
