import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { ApiError, api, mediaUrl } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { CLE_LOGOTYPE, logotypeParDefaut } from "../../ui/logotype";
import { BOUTON_DANGER, BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../../ui/Modale";

type Etat = { logotype_url: string; peut_modifier: boolean };

const TAILLE_MAX = 2 * 1024 * 1024;

/** Logotype du ministère : affiché à la connexion, dans la barre du haut et en tête des exports Excel. Remplaçable si le ministère évolue. */
export function CarteLogotype() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const champ = useRef<HTMLInputElement>(null);
  const page = useQuery({ queryKey: ["parametres"], queryFn: () => api<Etat>("/api/v1/parametres/") });
  const [fichier, setFichier] = useState<File | null>(null);
  const [apercu, setApercu] = useState("");
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const apercuRef = useRef("");

  useEffect(() => {
    apercuRef.current = apercu;
  }, [apercu]);
  useEffect(
    () => () => {
      if (apercuRef.current.startsWith("blob:")) URL.revokeObjectURL(apercuRef.current);
    },
    [],
  );

  const personnalise = mediaUrl(page.data?.logotype_url);
  const visible = apercu || personnalise || logotypeParDefaut();
  const peutModifier = Boolean(page.data?.peut_modifier);

  function choisir(choisi: File | null) {
    setErreur("");
    if (!choisi) return;
    if (!/\.(png|jpe?g|webp)$/i.test(choisi.name) || (choisi.type && !/^image\/(png|jpeg|webp)$/.test(choisi.type))) {
      setFichier(null);
      setApercu("");
      setErreur("Choisissez une image PNG, JPG ou WEBP.");
      return;
    }
    if (choisi.size > TAILLE_MAX) {
      setFichier(null);
      setApercu("");
      setErreur("Le logotype dépasse 2 Mo.");
      return;
    }
    setFichier(choisi);
    setApercu((precedent) => {
      if (precedent.startsWith("blob:")) URL.revokeObjectURL(precedent);
      return URL.createObjectURL(choisi);
    });
  }

  async function actualiser(reponse: Etat) {
    client.setQueryData(["parametres"], (ancien: Etat | undefined) => ({ ...(ancien ?? reponse), ...reponse }));
    // Le logotype se relit partout : connexion, barre du haut, prochains exports.
    await client.invalidateQueries({ queryKey: CLE_LOGOTYPE });
    setFichier(null);
    setApercu("");
  }

  async function enregistrer() {
    if (!fichier) return;
    setEnCours(true);
    setErreur("");
    const corps = new FormData();
    corps.append("fichier", fichier);
    try {
      const reponse = await feedback.run("Enregistrement du logotype…", () => api<Etat>("/api/v1/parametres/logotype/", { method: "POST", body: corps }), {
        success: { title: "Logotype enregistré", message: "Il remplace l'ancien partout dans l'application et dans les prochains exports." },
      });
      await actualiser(reponse);
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "Le logotype n'a pas pu être enregistré.");
    } finally {
      setEnCours(false);
    }
  }

  async function retablir() {
    setEnCours(true);
    setErreur("");
    try {
      const reponse = await feedback.run("Rétablissement du logotype d'origine…", () => api<Etat>("/api/v1/parametres/logotype/retirer/", { method: "DELETE" }), {
        success: { title: "Logotype d'origine rétabli" },
      });
      await actualiser(reponse);
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "Le logotype n'a pas pu être rétabli.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <section className="motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6" style={{ "--delay": "100ms" } as CSSProperties} aria-labelledby="titre-logotype">
      <h2 id="titre-logotype" className="font-headline-sm text-headline-sm text-on-surface">Logotype du ministère</h2>
      <p className="mt-1 font-body-md text-body-md text-on-surface-variant">
        Il s'affiche à la connexion, dans la barre du haut et en tête des exports Excel. Sur un petit écran, la barre du haut garde les armoiries seules.
      </p>

      <div className="mt-5 flex flex-col gap-5 sm:flex-row sm:items-center">
        <div className="flex h-28 w-full max-w-md shrink-0 items-center justify-center rounded-lg border border-hairline bg-white p-3">
          <img src={visible} alt="Logotype du ministère en vigueur" className="max-h-full max-w-full object-contain" />
        </div>
        <div className="min-w-0 flex-1 space-y-3">
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            {personnalise || apercu ? "Logotype personnalisé." : "Logotype d'origine, livré avec l'application."}
            {" "}Image PNG, JPG ou WEBP de 2 Mo au plus, de préférence horizontale (environ 4 de large pour 1 de haut), sur fond transparent ou blanc.
          </p>
          {peutModifier ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" className={BOUTON_SECONDAIRE} disabled={enCours} onClick={() => champ.current?.click()}>
                  <Icone nom="upload" className="text-lg" />
                  Choisir un logotype
                </button>
                <button type="button" className={BOUTON_PRIMAIRE} disabled={enCours || !fichier} onClick={() => void enregistrer()}>
                  Enregistrer le logotype
                </button>
                {personnalise && !fichier ? (
                  <button type="button" className={BOUTON_DANGER} disabled={enCours} onClick={() => void retablir()}>
                    Rétablir celui d'origine
                  </button>
                ) : null}
              </div>
              <input
                ref={champ}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="sr-only"
                onChange={(event) => {
                  choisir(event.target.files?.[0] ?? null);
                  event.target.value = "";
                }}
              />
              {fichier ? <p className="font-body-sm text-body-sm text-on-surface-variant">{fichier.name}</p> : null}
              {erreur ? <p className="font-body-sm text-body-sm text-error" role="alert">{erreur}</p> : null}
            </div>
          ) : (
            <p className="font-body-sm text-body-sm text-on-surface-variant">La modification est réservée aux comptes habilités à saisir ces paramètres.</p>
          )}
        </div>
      </div>
    </section>
  );
}
