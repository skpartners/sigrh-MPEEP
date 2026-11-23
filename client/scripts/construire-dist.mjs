// Construit le front dans un dossier neuf, le compresse, puis le recopie dans client/dist.
// Un nom neuf évite de supprimer un transit précédent encore tenu (EBUSY au unlink).
// Le dossier servi n'est pas vidé par Vite : le service Windows peut tenir sw.js.br.
import { spawnSync } from "node:child_process";
import { readdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const client = fileURLToPath(new URL("..", import.meta.url));
const vite = join(client, "node_modules", "vite", "bin", "vite.js");
const transit = join(client, `dist-transit-${Date.now()}`);

function oublier(chemin) {
  try {
    rmSync(chemin, { recursive: true, force: true, maxRetries: 2, retryDelay: 150 });
  } catch {
    // Encore tenu. Ce build écrit dans un autre dossier.
  }
}

for (const nom of readdirSync(client)) {
  if (nom.startsWith("dist-transit") || nom.startsWith("dist-retrait")) oublier(join(client, nom));
}

function lancer(args) {
  const resultat = spawnSync(process.execPath, args, { cwd: client, stdio: "inherit" });
  if (resultat.status !== 0) process.exit(resultat.status ?? 1);
}

lancer([vite, "build", "--outDir", transit]);
lancer([join(client, "scripts", "compresser-dist.mjs"), transit]);
lancer([join(client, "scripts", "publier-dist.mjs"), transit]);
