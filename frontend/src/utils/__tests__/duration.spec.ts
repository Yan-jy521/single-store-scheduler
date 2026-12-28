import { describe, expect, it } from "vitest";

import { calculateShiftDuration, formatDuration } from "../duration";

describe("duration helpers", () => {
  it("formats whole, partial and sub-hour durations", () => {
    expect(formatDuration(480)).toBe("8 小时");
    expect(formatDuration(270)).toBe("4 小时 30 分钟");
    expect(formatDuration(45)).toBe("45 分钟");
  });

  it("calculates same-day and overnight durations", () => {
    expect(calculateShiftDuration("08:00", "16:00", false)).toBe(480);
    expect(calculateShiftDuration("22:00", "02:00", true)).toBe(240);
    expect(calculateShiftDuration("22:00", "23:00", true)).toBeNull();
    expect(calculateShiftDuration("16:00", "08:00", false)).toBeNull();
  });
});
