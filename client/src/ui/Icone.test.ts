import { describe, expect, it } from "vitest";
import { NOMS_ICONES } from "./Icone";

// Tous les fichiers sources, lus en texte brut (Vite), tests exceptés.
const sources = import.meta.glob(["../**/*.ts", "../**/*.tsx", "!../**/*.test.ts", "!../**/*.test.tsx"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

describe("Icone", () => {
  it("connaît chaque nom d'icône écrit en dur dans le code (sinon un cercle anonyme s'affiche)", () => {
    const motifs = [/<Icone[^>]*?\snom=["']([a-z0-9_]+)["']/g, /\bicone:\s*["']([a-z0-9_]+)["']/g];
    const inconnus = new Set<string>();
    for (const [fichier, source] of Object.entries(sources)) {
      for (const motif of motifs) {
        for (const trouve of source.matchAll(motif)) {
          if (!NOMS_ICONES.has(trouve[1])) inconnus.add(`${trouve[1]} (${fichier.split("/").pop()})`);
        }
      }
    }
    expect(Object.keys(sources).length).toBeGreaterThan(50); // la lecture des sources a bien eu lieu
    expect([...inconnus]).toEqual([]);
  });
});
