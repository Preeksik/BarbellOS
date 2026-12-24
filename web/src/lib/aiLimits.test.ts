import { describe, expect, it } from "vitest";
import { limitShare, limitState, limitText, planAiLocked } from "./aiLimits";

const bucket = (used: number, limit: number) => ({ used, limit, remaining: Math.max(0, limit - used) });

describe("limity AI", () => {
  it("pokazuje zużycie względem limitu", () => {
    expect(limitText(bucket(0, 10))).toBe("0 / 10");
    expect(limitText(bucket(3, 300))).toBe("3 / 300");
    expect(limitState(bucket(9, 10))).toBe("ok");
    expect(limitState(bucket(10, 10))).toBe("full");
  });

  it("limit 0 to funkcja tylko w Pro, a nie wykorzystany limit", () => {
    expect(limitState(bucket(0, 0))).toBe("locked");
    expect(limitText(bucket(0, 0))).toBe("tylko Pro");
    expect(limitText(bucket(4, 0))).toBe("tylko Pro"); // po zmianie planu z Pro na Free
    expect(limitShare(bucket(0, 0))).toBe(0);
  });

  it("pasek nie wychodzi poza kartę", () => {
    expect(limitShare(bucket(5, 10))).toBe(0.5);
    expect(limitShare(bucket(40, 10))).toBe(1);
    expect(limitText(bucket(40, 10))).toBe("40 / 10");
  });

  it("AI w kreatorze blokuje tylko znany plan Free", () => {
    expect(planAiLocked("free")).toBe(true);
    expect(planAiLocked("pro")).toBe(false);
    expect(planAiLocked(undefined)).toBe(false);
  });
});
