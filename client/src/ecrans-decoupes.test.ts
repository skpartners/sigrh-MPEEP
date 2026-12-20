import { expect, it } from "vitest";
it("les écrans découpés s'évaluent sans erreur d'import", async () => {
  const mods = await Promise.all([
    import("./screens/mon-espace/DossiersEnCoursScreen"),
    import("./screens/AideScreen"),
    import("./screens/ProfilAgentTroisOnglets"),
    import("./screens/statistiques/TableauCroise"),
  ]);
  expect(typeof mods[0].DossiersEnCoursScreen).toBe("function");
  expect(typeof mods[1].AideScreen).toBe("function");
  expect(typeof mods[2].ProfilAgentTroisOnglets).toBe("function");
  expect(typeof mods[3].TableauCroise).toBe("function");
});
