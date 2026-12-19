import { describe, expect, it } from "vitest";
import { nomFeuille, plage } from "./classeurXlsx";
import { couvrirLargeurs, LARGEUR_VISIBLE } from "./logosClasseur";

describe("classeur Excel", () => {
  it("rend les noms de feuille valides et uniques", () => {
    const pris = new Set<string>();
    expect(nomFeuille("Effectifs: [2026]", pris)).toBe("Effectifs 2026");
    expect(nomFeuille("Effectifs: [2026]", pris)).toBe("Effectifs 2026 (2)");
    expect(nomFeuille("x".repeat(60), new Set()).length).toBe(31);
    expect(nomFeuille("   ", new Set())).toBe("Feuille");
  });

  it("écrit une plage absolue avec apostrophes protégées", () => {
    expect(plage("Agent's", 1, 1)).toBe("'Agent''s'!$A$1");
    expect(plage("Données", 1, 2, 3, 9)).toBe("'Données'!$A$2:$C$9");
  });

  it("étend les colonnes pour couvrir la largeur du bandeau", () => {
    const largeurs = couvrirLargeurs([10, 10]);
    expect(largeurs.reduce((a, b) => a + b, 0)).toBeGreaterThanOrEqual(LARGEUR_VISIBLE);
  });
});
