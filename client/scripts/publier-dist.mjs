// Recopie le front de transit dans client/dist, servi par le service Windows.
// dist n'est jamais renommé : un échange de dossier peut réussir à l'enlever puis échouer
// à le recréer tant qu'un fichier (sw.js.br) est tenu, et le service perd alors son front.
// Les fichiers tenus sont réécrits sur place ; s'ils sont verrouillés sans partage d'écriture,
// dist reste comme il était et la commande indique comment finir en console administrateur.
import {
  closeSync,
  existsSync,
  ftruncateSync,
  mkdirSync,
  openSync,
  readdirSync,
  readFileSync,
  renameSync,
  rmSync,
  statSync,
  writeFileSync,
  writeSync,
} from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const depot = fileURLToPath(new URL("../..", import.meta.url)).replace(/[\\/]$/, "");
const transit = process.argv[2] ? resolve(process.argv[2]) : fileURLToPath(new URL("../dist-transit", import.meta.url));
const dist = process.argv[3] ? resolve(process.argv[3]) : fileURLToPath(new URL("../dist", import.meta.url));

function pause(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function estVerrou(err) {
  return !!err && (err.code === "EBUSY" || err.code === "EPERM" || err.code === "EACCES");
}

function lister(racine) {
  const fichiers = [];
  const parcours = (dossier) => {
    for (const nom of readdirSync(dossier)) {
      const chemin = join(dossier, nom);
      if (statSync(chemin).isDirectory()) parcours(chemin);
      else fichiers.push(relative(racine, chemin));
    }
  };
  parcours(racine);
  return fichiers;
}

function retirer(chemin) {
  try {
    rmSync(chemin, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    return true;
  } catch (err) {
    if (estVerrou(err)) return false;
    throw err;
  }
}

function peutReecrire(chemin) {
  if (!existsSync(chemin)) return true;
  try {
    closeSync(openSync(chemin, "r+"));
    return true;
  } catch (err) {
    if (estVerrou(err)) return false;
    throw err;
  }
}

function ecrire(source, cible) {
  const donnees = readFileSync(source);
  mkdirSync(dirname(cible), { recursive: true });
  if (!existsSync(cible)) {
    writeFileSync(cible, donnees);
    return;
  }
  let dernier;
  for (let i = 0; i < 6; i++) {
    let fd;
    try {
      fd = openSync(cible, "r+");
      ftruncateSync(fd, 0);
      let ecrit = 0;
      while (ecrit < donnees.length) ecrit += writeSync(fd, donnees, ecrit);
      closeSync(fd);
      return;
    } catch (err) {
      if (fd !== undefined) {
        try {
          closeSync(fd);
        } catch {
          // Le descripteur est déjà fermé.
        }
      }
      dernier = err;
      if (!estVerrou(err)) throw err;
      pause(200 * (i + 1));
    }
  }
  throw dernier;
}

function expliquer(bloques) {
  console.error("");
  console.error(`Des fichiers de ${dist} sont tenus par un autre processus (souvent le service Windows SIGRH).`);
  console.error(`Le nouveau front est prêt dans ${transit}. La copie servie reste celle de dist :`);
  for (const chemin of bloques) console.error(`  ${chemin}`);
  console.error("");
  console.error("Dans un PowerShell administrateur :");
  console.error(`  cd ${depot}`);
  console.error("  C:\\nssm\\nssm.exe stop SIGRH");
  console.error("  make deploiement");
}

function publierSurPlace(fichiers) {
  for (const relatif of fichiers) ecrire(join(transit, relatif), join(dist, relatif));
  const garde = new Set(fichiers);
  const tenus = [];
  for (const relatif of lister(dist)) {
    if (garde.has(relatif)) continue;
    if (!retirer(join(dist, relatif))) tenus.push(relatif);
  }
  if (tenus.length) {
    console.warn(`Anciens fichiers encore tenus, laissés dans dist : ${tenus.join(", ")}`);
  }
}

function oublierResidus() {
  const parent = dirname(dist);
  for (const nom of readdirSync(parent)) {
    if (!nom.startsWith("dist-transit") && !nom.startsWith("dist-retrait")) continue;
    const chemin = join(parent, nom);
    if (resolve(chemin) === resolve(transit) || resolve(chemin) === resolve(dist)) continue;
    if (!retirer(chemin)) console.warn(`Dossier encore tenu, laissé en place : ${chemin}`);
  }
  if (existsSync(transit) && resolve(transit) !== resolve(dist) && !retirer(transit)) {
    console.warn(`Dossier de transit encore tenu, laissé en place : ${transit}`);
  }
}

if (resolve(transit) === resolve(dist)) {
  console.error("Le dossier de transit et dist sont le même chemin.");
  process.exit(1);
}
if (!existsSync(transit)) {
  console.error(`Dossier de transit absent : ${transit}`);
  process.exit(1);
}
const fichiers = lister(transit);
if (!fichiers.includes("index.html")) {
  console.error(`index.html absent de ${transit} : construction Vite incomplète.`);
  process.exit(1);
}

if (!existsSync(dist)) {
  try {
    renameSync(transit, dist);
    oublierResidus();
    console.log(`Front publié : ${dist}`);
    process.exit(0);
  } catch (err) {
    if (!estVerrou(err)) throw err;
    mkdirSync(dist, { recursive: true });
  }
}

const bloques = fichiers.map((relatif) => join(dist, relatif)).filter((chemin) => !peutReecrire(chemin));
if (bloques.length) {
  expliquer(bloques);
  process.exit(1);
}
publierSurPlace(fichiers);
oublierResidus();
console.log(`Front publié : ${dist}`);
