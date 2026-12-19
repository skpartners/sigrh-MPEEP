// Extrait du front le contrat de chaque lecture de l'API : pour tout appel `api<Type>("/api/v1/…")` à adresse fixe (lecture,
// sans options), la forme attendue de la réponse, telle que TypeScript la résout (alias, intersections, tableaux, champs
// facultatifs). Le résultat, `api/personnel/tests/contrats_front.json`, est lu par le test de contrat de l'API, qui compare
// ces formes aux réponses réelles. À relancer après un changement de type : `npm run contrats`.
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const racine = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const sortie = resolve(racine, "..", "api", "personnel", "tests", "contrats_front.json");
const config = ts.readConfigFile(resolve(racine, "tsconfig.json"), ts.sys.readFile);
const analyse = ts.parseJsonConfigFileContent(config.config, ts.sys, racine);
const programme = ts.createProgram(analyse.fileNames, analyse.options);
const verificateur = programme.getTypeChecker();

const PROFONDEUR_MAX = 7;

function forme(type, profondeur, vus) {
  if (profondeur > PROFONDEUR_MAX) return { genre: "libre" };
  const f = type.flags;
  if (f & ts.TypeFlags.Any || f & ts.TypeFlags.Unknown) return { genre: "libre" };
  if (type.isUnion()) {
    const parts = type.types;
    const nul = parts.some((t) => t.flags & (ts.TypeFlags.Null | ts.TypeFlags.Undefined));
    const reste = parts.filter((t) => !(t.flags & (ts.TypeFlags.Null | ts.TypeFlags.Undefined | ts.TypeFlags.Void)));
    // Les littéraux booléens true | false forment une union : on les replie en « boolean ».
    const booleens = reste.filter((t) => t.flags & ts.TypeFlags.BooleanLiteral);
    const autres = reste.filter((t) => !(t.flags & ts.TypeFlags.BooleanLiteral));
    const membres = [...(booleens.length ? [{ genre: "booleen" }] : []), ...autres.map((t) => forme(t, profondeur + 1, vus))];
    const uniques = [];
    for (const m of membres) if (!uniques.some((u) => JSON.stringify(u) === JSON.stringify(m))) uniques.push(m);
    let resultat = uniques.length === 1 ? uniques[0] : { genre: "union", choix: uniques };
    if (uniques.length === 0) resultat = { genre: "nul" };
    if (nul && resultat.genre !== "nul") resultat = { ...resultat, nullable: true };
    return resultat;
  }
  if (f & ts.TypeFlags.StringLike) return { genre: "texte" };
  if (f & ts.TypeFlags.NumberLike) return { genre: "nombre" };
  if (f & ts.TypeFlags.BooleanLike) return { genre: "booleen" };
  if (f & (ts.TypeFlags.Null | ts.TypeFlags.Undefined)) return { genre: "nul" };
  if (verificateur.isArrayType(type)) {
    const [element] = verificateur.getTypeArguments(type);
    return { genre: "liste", element: element ? forme(element, profondeur + 1, vus) : { genre: "libre" } };
  }
  if (verificateur.isTupleType?.(type)) return { genre: "liste", element: { genre: "libre" } };
  if (f & ts.TypeFlags.Object || type.isIntersection()) {
    const signatures = type.getCallSignatures();
    if (signatures.length) return { genre: "libre" };
    const index = verificateur.getIndexInfosOfType?.(type) ?? [];
    const proprietes = verificateur.getPropertiesOfType(type);
    if (vus.includes(type)) return { genre: "libre" };
    const suivants = [...vus, type];
    if (proprietes.length === 0 && index.length) return { genre: "dictionnaire", valeur: forme(index[0].type, profondeur + 1, suivants) };
    const champs = {};
    for (const p of proprietes) {
      const declaration = p.valueDeclaration ?? p.declarations?.[0];
      if (!declaration) continue;
      const t = verificateur.getTypeOfSymbolAtLocation(p, declaration);
      champs[p.getName()] = { facultatif: Boolean(p.flags & ts.SymbolFlags.Optional), ...forme(t, profondeur + 1, suivants) };
    }
    return { genre: "objet", champs };
  }
  return { genre: "libre" };
}

function chaineFixe(noeud) {
  if (ts.isStringLiteral(noeud) || ts.isNoSubstitutionTemplateLiteral(noeud)) return noeud.text;
  return null;
}

const contrats = {};
for (const fichier of programme.getSourceFiles()) {
  if (fichier.isDeclarationFile || !fichier.fileName.includes("/src/") || /\.test\./.test(fichier.fileName)) continue;
  const visiter = (noeud) => {
    if (ts.isCallExpression(noeud) && ts.isIdentifier(noeud.expression) && noeud.expression.text === "api" && noeud.typeArguments?.length === 1 && noeud.arguments.length === 1) {
      const route = chaineFixe(noeud.arguments[0]);
      if (route && route.startsWith("/api/v1/") && !route.includes("?")) {
        const type = verificateur.getTypeFromTypeNode(noeud.typeArguments[0]);
        const nom = noeud.typeArguments[0].getText(fichier);
        const lieu = `${fichier.fileName.split("/src/")[1]}`;
        // Une même route lue avec des types différents : on garde chacun, le test les vérifie tous.
        (contrats[route] ??= []).push({ type: nom, fichier: lieu, forme: forme(type, 0, []) });
      }
    }
    ts.forEachChild(noeud, visiter);
  };
  visiter(fichier);
}

// Dédoublonne les contrats identiques d'une même route.
for (const route of Object.keys(contrats)) {
  const vus = new Set();
  contrats[route] = contrats[route].filter((c) => {
    const cle = JSON.stringify(c.forme);
    if (vus.has(cle)) return false;
    vus.add(cle);
    return true;
  });
}
const ordonne = Object.fromEntries(Object.keys(contrats).sort().map((r) => [r, contrats[r]]));
writeFileSync(sortie, JSON.stringify(ordonne, null, 1) + "\n", "utf-8");
console.log(`${Object.keys(ordonne).length} routes, ${Object.values(ordonne).flat().length} contrats → ${sortie}`);
