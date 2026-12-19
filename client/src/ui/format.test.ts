import { describe, expect, it } from "vitest";
import { dateCourte, fcfa, nombre, pluriel } from "./format";

describe("format", () => {
  it("met les nombres au format français", () => {
    expect(nombre(1234567).replace(/\s/g, " ")).toBe("1 234 567");
    expect(nombre(12.5, 1)).toBe("12,5");
  });

  it("accorde le pluriel", () => {
    expect(pluriel(1, "agent")).toBe("1 agent");
    expect(pluriel(3, "agent")).toBe("3 agents");
  });

  it("affiche un montant en francs CFA", () => {
    expect(fcfa(1500)).toContain("1");
    expect(fcfa(1500)).toMatch(/F\s?CFA|FCFA/);
  });

  it("garde un tiret quand la date manque", () => {
    expect(dateCourte(null)).toBe("—");
    expect(dateCourte("2026-12-19")).toMatch(/19/);
  });
});
