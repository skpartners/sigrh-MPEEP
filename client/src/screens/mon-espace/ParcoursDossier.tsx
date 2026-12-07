import { Icone } from "../../ui/Icone";

/** Une ligne du journal d'un dossier, telle que le serveur la donne (la date est déjà mise en forme : « 04/12/2026 à 11:12 »). */
export type LigneJournal = { auteur: string; nature: string; nature_libelle: string; texte: string; cree_le: string };
type Statut = "en_attente" | "en_cours" | "traite_provisoire" | "traite";

const CARTE = "rounded-xl border border-hairline bg-surface-container-lowest";

/** La date mise en forme par le serveur redevient un instant, ou rien si elle ne se lit pas. */
function instant(texte: string): Date | null {
  const lu = /^(\d{2})\/(\d{2})\/(\d{4}) à (\d{2}):(\d{2})$/.exec(texte);
  return lu ? new Date(Number(lu[3]), Number(lu[2]) - 1, Number(lu[1]), Number(lu[4]), Number(lu[5])) : null;
}

/** Le temps écoulé entre deux étapes, dit comme on le dirait : « le lendemain », « 3 jours plus tard », « 2 h plus tard ». */
function ecart(avant: string, apres: string): string {
  const debut = instant(avant);
  const fin = instant(apres);
  if (!debut || !fin) return "";
  const jourDebut = new Date(debut.getFullYear(), debut.getMonth(), debut.getDate()).getTime();
  const jourFin = new Date(fin.getFullYear(), fin.getMonth(), fin.getDate()).getTime();
  const jours = Math.round((jourFin - jourDebut) / 86_400_000);
  if (jours === 1) return "le lendemain";
  if (jours > 1) return `${jours} jours plus tard`;
  const minutes = Math.max(0, Math.round((fin.getTime() - debut.getTime()) / 60_000));
  if (minutes < 5) return "aussitôt après";
  if (minutes < 60) return `${minutes} min plus tard`;
  return `${Math.round(minutes / 60)} h plus tard`;
}

type Etat = "fait" | "courant" | "avenir";

/**
 * Le parcours d'un dossier en quatre étapes fléchées : enregistré, imputé, en cours, traité. Les étapes passées sont
 * pleines et vertes, l'étape où il en est est orange, celles qui restent sont en pointillé.
 */
export function ParcoursEtapes({ statut, tache, imputations, journal }: { statut: Statut; tache: boolean; imputations: number; journal: LigneJournal[] }) {
  const rang = statut === "traite" || statut === "traite_provisoire" ? 3 : statut === "en_cours" ? 2 : imputations > 0 ? 1 : 0;
  const premier = (nature: string) => journal.find((ligne) => ligne.nature === nature)?.cree_le;
  // Le dernier changement de statut est celui qui a mis le dossier où il en est.
  const dernierStatut = [...journal].reverse().find((ligne) => ligne.nature === "statut")?.cree_le;
  const etapes: { libelle: string; icone: string; date?: string }[] = [
    { libelle: tache ? "Créée" : "Enregistré", icone: "inbox", date: premier("enregistrement") },
    { libelle: tache ? "Confiée" : "Imputé", icone: "forward_to_inbox", date: premier("imputation") },
    { libelle: "En cours", icone: "hourglass_top", date: rang === 2 ? dernierStatut : undefined },
    { libelle: statut === "traite_provisoire" ? "Traité, suite attendue" : "Traité", icone: "task_alt", date: rang === 3 ? dernierStatut : undefined },
  ];
  const etat = (index: number): Etat => (index < rang ? "fait" : index === rang ? (statut === "traite" ? "fait" : "courant") : "avenir");

  return (
    <ol className={`${CARTE} flex items-start px-4 py-4`} aria-label="Parcours du dossier">
      {etapes.map((etape, index) => {
        const situation = etat(index);
        return (
          <li key={etape.libelle} className="contents">
            {index > 0 ? (
              <span className="mt-2 flex min-w-3 flex-1 items-center" aria-hidden="true">
                <span className={`h-0.5 flex-1 rounded-full ${etat(index - 1) === "fait" ? "bg-succes" : "bg-outline-variant"}`} />
                <Icone nom="chevron_right" className={`-ml-2.5 text-xl ${etat(index - 1) === "fait" ? "text-succes" : "text-outline-variant"}`} />
              </span>
            ) : null}
            <div className="flex w-[5.5rem] shrink-0 flex-col items-center text-center" aria-current={situation === "courant" ? "step" : undefined}>
              <span
                className={`flex size-9 items-center justify-center rounded-full text-lg ${
                  situation === "fait"
                    ? "bg-succes text-white"
                    : situation === "courant"
                      ? "bg-primary text-on-primary ring-4 ring-primary/25"
                      : "border-2 border-dashed border-outline-variant bg-surface-container-lowest text-outline"
                }`}
              >
                <Icone nom={situation === "fait" ? "check" : etape.icone} />
              </span>
              <span className={`mt-1.5 font-label-md text-label-md leading-tight ${situation === "avenir" ? "text-on-surface-variant" : "font-bold text-on-surface"}`}>{etape.libelle}</span>
              {etape.date ? <span className="mt-0.5 font-label-sm text-label-sm leading-tight text-on-surface-variant">{etape.date.split(" à ")[0]}</span> : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

/** Ce que chaque sorte de ligne du journal montre : une pastille colorée et son icône. */
const TON_NATURE: Record<string, { icone: string; pastille: string }> = {
  enregistrement: { icone: "inbox", pastille: "bg-succes text-white" },
  imputation: { icone: "forward_to_inbox", pastille: "bg-primary text-on-primary" },
  avancement: { icone: "edit_note", pastille: "bg-surface-container-high text-on-surface" },
  modification: { icone: "edit", pastille: "bg-surface-container-high text-on-surface" },
  statut: { icone: "flag", pastille: "bg-on-surface text-surface-container-lowest" },
  relance: { icone: "notifications_active", pastille: "bg-tertiary-fixed text-on-tertiary-fixed-variant" },
  rappel: { icone: "schedule", pastille: "bg-tertiary-fixed text-on-tertiary-fixed-variant" },
};
const TON_PAR_DEFAUT = { icone: "history", pastille: "bg-surface-container-high text-on-surface" };

/**
 * Le journal en fil fléché : de la première ligne à la dernière, chaque étape reliée à la suivante par une flèche qui dit
 * combien de temps s'est écoulé. La dernière ligne, celle où le dossier en est, est cernée d'orange.
 */
export function FilJournal({ journal }: { journal: LigneJournal[] }) {
  return (
    <ol aria-label="Historique">
      {journal.map((ligne, index) => {
        const dernier = index === journal.length - 1;
        // Un dossier clos se reconnaît à sa ligne : la pastille passe au vert.
        const clos = ligne.nature === "statut" && ligne.texte.startsWith("Traité définitivement");
        const ton = clos ? { icone: "task_alt", pastille: "bg-succes text-white" } : (TON_NATURE[ligne.nature] ?? TON_PAR_DEFAUT);
        const suivante = journal[index + 1];
        return (
          <li key={index} className="grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-3">
            <span className={`flex size-9 items-center justify-center rounded-full text-lg ${ton.pastille}`}>
              <Icone nom={ton.icone} />
            </span>
            <div className={`rounded-xl border p-3 ${dernier ? "border-primary bg-surface-container-lowest ring-1 ring-primary" : "border-hairline bg-surface-container-lowest"}`}>
              <p className="flex flex-wrap items-center gap-x-2 gap-y-1 font-label-sm text-label-sm text-on-surface-variant">
                <span className="rounded bg-surface-container px-2 py-0.5 font-bold text-on-surface">{ligne.nature_libelle}</span>
                <span>{ligne.cree_le}</span>
                {ligne.auteur ? <span>· {ligne.auteur}</span> : null}
                {dernier ? <span className="ml-auto rounded-full bg-primary px-2 py-0.5 font-bold text-on-primary">Dernière étape</span> : null}
              </p>
              {ligne.texte ? <p className="mt-1.5 whitespace-pre-line font-body-md text-body-md text-on-surface">{ligne.texte}</p> : null}
            </div>
            {suivante ? (
              <>
                <span className="flex min-h-9 flex-col items-center py-0.5" aria-hidden="true">
                  <span className="w-0.5 flex-1 rounded-full bg-outline/50" />
                  <Icone nom="arrow_downward" className="-mt-1 text-lg text-outline" />
                </span>
                <p className="self-center py-1 font-label-sm text-label-sm italic text-on-surface-variant">{ecart(ligne.cree_le, suivante.cree_le)}</p>
              </>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
