import { describe, expect, it } from "vitest";

import { formatDecimal, formatPercent, inputLabel, reasonText, sourceLabel } from "./prediction";

describe("prediction helpers", () => {
  it("keeps missing metrics missing instead of 0", () => {
    expect(formatPercent(null)).toBeNull();
    expect(formatPercent(undefined)).toBeNull();
    expect(formatPercent(0.253)).toBe("25.3%");
    expect(formatDecimal(null)).toBeNull();
    expect(formatDecimal(0.43219)).toBe("0.432");
  });

  it("explains known reason codes and falls back to the API message", () => {
    expect(reasonText("PROMOTION_GATE_NOT_PASSED", "x")).toMatch(/baseline/);
    expect(reasonText("SOMETHING_NEW", "API says why")).toBe("API says why");
    expect(reasonText(null, null)).toBe("Alasan tidak diketahui.");
  });

  it("labels inputs and sources", () => {
    expect(inputLabel("prev_log_sales")).toBe("Penjualan album sebelumnya");
    expect(inputLabel("unknown_feature")).toBe("unknown_feature");
    expect(sourceLabel("circle")).toBe("Circle Chart");
    expect(sourceLabel(null)).toBeNull();
  });
});
