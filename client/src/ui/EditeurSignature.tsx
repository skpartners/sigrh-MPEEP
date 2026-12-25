import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { api, mediaUrl } from "../api/client";
import type { SessionUser } from "../api/types";
import { useFeedback } from "./Feedback";
import { Icone } from "./Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "./Modale";
import { PlancheEncre } from "./signature/PlancheEncre";
import { cleanPhoto, fitStrokes, INKS, strokesImage, type Ink, type Nib, type Stroke } from "./signature/trace";

/** Proportion de la feuille (hauteur / largeur), la même à l'écran et à l'export. */
const RATIO = 0.42;
const PLUMES: { cle: Nib; libelle: string }[] = [
  { cle: "fine", libelle: "Trait fin" },
  { cle: "medium", libelle: "Trait moyen" },
  { cle: "broad", libelle: "Trait épais" },
];
const ENCRES: { cle: Ink; libelle: string }[] = [
  { cle: "black", libelle: "Encre noire" },
  { cle: "blue", libelle: "Encre bleue" },
];

/** Bas d'un acte, avec la signature à sa vraie place. */
function ApercuActe({ user, children }: { user: SessionUser | undefined; children?: ReactNode }) {
  return (
    <figure className="sg-extract">
      <div className="sg-extract__page">
        <span className="sg-extract__line" />
        <span className="sg-extract__line" />
        <span className="sg-extract__line is-short" />
        <div className="sg-extract__sign">
          <strong>Pour le ministère</strong>
          <u>{user?.nom_complet ?? ""}</u>
          <small>{user?.fonction ?? ""}</small>
          <div className="sg-extract__ink">{children}</div>
        </div>
      </div>
      <figcaption>Aperçu au bas d'un acte</figcaption>
    </figure>
  );
}

function fichierDepuis(canvas: HTMLCanvasElement): Promise<File> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(new File([blob], "signature.png", { type: "image/png" })) : reject(new Error("encodage"))), "image/png"),
  );
}

/** Ma signature manuscrite : dessinée sur la feuille ou reprise d'une photo, apposée ensuite à chaque visa. */
export function EditeurSignature({ user, onClose }: { user: SessionUser | undefined; onClose: () => void }) {
  const id = useId();
  const client = useQueryClient();
  const feedback = useFeedback();
  const enregistree = user?.signature_url ?? "";
  const [modification, setModification] = useState(false);
  // Sans signature enregistrée, on est toujours en saisie.
  const saisie = modification || !enregistree;
  const [mode, setMode] = useState<"draw" | "photo">("draw");
  const [traits, setTraits] = useState<Stroke[]>([]);
  const [encre, setEncre] = useState<Ink>("blue");
  const [plume, setPlume] = useState<Nib>("medium");
  const [photo, setPhoto] = useState<ImageBitmap | null>(null);
  const [nettoyage, setNettoyage] = useState(35);
  const [survol, setSurvol] = useState(false);
  const [occupe, setOccupe] = useState(false);
  const [retrait, setRetrait] = useState(false);
  const plein = useRef<HTMLDialogElement>(null);
  const [large, setLarge] = useState(false);

  useEffect(() => () => photo?.close(), [photo]);

  const resultat = useMemo(() => {
    if (typeof document === "undefined" || !saisie) return null;
    if (mode === "photo") return photo ? cleanPhoto(photo, nettoyage / 100, encre) : null;
    return strokesImage(fitStrokes(traits, RATIO), RATIO, plume, encre);
  }, [saisie, mode, photo, nettoyage, encre, plume, traits]);
  const apercu = useMemo(() => resultat?.toDataURL("image/png") ?? null, [resultat]);

  async function choisir(fichier: File | undefined) {
    if (!fichier) return;
    try {
      if (fichier.size > 15 * 1024 * 1024) throw new Error("taille");
      setPhoto(await createImageBitmap(fichier));
    } catch {
      feedback.toast("Image illisible", "Choisissez un PNG, un JPEG ou un WebP de 15 Mo au plus.", "error");
    }
  }

  async function enregistrer() {
    if (!resultat) return;
    setOccupe(true);
    try {
      const corps = new FormData();
      corps.append("fichier", await fichierDepuis(resultat));
      const moi = await feedback.run("Enregistrement de la signature…", () => api<SessionUser>("/api/v1/me/signature/", { method: "POST", body: corps }), {
        success: { title: "Signature enregistrée", message: "Elle sera apposée à chaque visa." },
      });
      client.setQueryData(["me"], moi);
      onClose();
    } catch {
      // Le message d'erreur de l'API est déjà affiché en toast.
    } finally {
      setOccupe(false);
    }
  }

  async function retirer() {
    if (!retrait) {
      setRetrait(true);
      return;
    }
    setOccupe(true);
    try {
      const moi = await feedback.run("Suppression de la signature…", () => api<SessionUser>("/api/v1/me/signature/", { method: "DELETE" }), {
        success: { title: "Signature supprimée" },
      });
      client.setQueryData(["me"], moi);
    } catch {
      // Toast déjà affiché.
    } finally {
      setOccupe(false);
      setRetrait(false);
    }
  }

  function ouvrirPleinEcran() {
    setLarge(true);
    plein.current?.showModal();
  }
  function fermerPleinEcran() {
    plein.current?.close();
    setLarge(false);
    setTraits((tous) => fitStrokes(tous, RATIO));
  }

  const outils = (
    <div className="sg-tools">
      <div className="sg-set" role="group" aria-label="Encre">
        {ENCRES.map((e) => (
          <button key={e.cle} type="button" className="sg-ink" aria-pressed={encre === e.cle} aria-label={e.libelle} title={e.libelle} onClick={() => setEncre(e.cle)}>
            <span style={{ background: INKS[e.cle] }} />
          </button>
        ))}
      </div>
      {mode === "draw" ? (
        <>
          <div className="sg-set" role="group" aria-label="Épaisseur du trait">
            {PLUMES.map((p, rang) => (
              <button key={p.cle} type="button" className="sg-nib" aria-pressed={plume === p.cle} aria-label={p.libelle} title={p.libelle} onClick={() => setPlume(p.cle)}>
                <span style={{ height: `${2 + rang * 2}px` }} />
              </button>
            ))}
          </div>
          <div className="sg-set sg-set--end">
            <button type="button" className="sg-tool" disabled={!traits.length} aria-label="Annuler le dernier trait" title="Annuler le dernier trait" onClick={() => setTraits((tous) => tous.slice(0, -1))}>
              <Icone nom="undo" />
            </button>
            <button type="button" className="sg-tool" disabled={!traits.length} aria-label="Tout effacer" title="Tout effacer" onClick={() => setTraits([])}>
              <Icone nom="delete" />
            </button>
            {large ? null : (
              <button type="button" className="sg-tool" aria-label="Signer en plein écran" title="Signer en plein écran" onClick={ouvrirPleinEcran}>
                <Icone nom="fullscreen" />
              </button>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
  const planche = (
    <>
      <PlancheEncre strokes={traits} onChange={setTraits} ink={encre} nib={plume} label="Zone de signature" />
      <span className="sg-paper__base" aria-hidden="true" />
      <span className={`sg-paper__hint${traits.length ? " is-off" : ""}`} aria-hidden="true">
        <Icone nom="draw" />
        Signez ici, au doigt, au stylet ou à la souris
      </span>
    </>
  );

  if (!saisie) {
    return (
      <Modale titre="Ma signature" sousTitre="Vous seul pouvez la voir et la modifier. Elle est apposée sur chaque visa que vous donnez." icone="draw" taille="lg" onClose={onClose}
        pied={<button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Fermer</button>}>
        <div className="sg-host">
          <div className="sg">
            <div className="sg-main">
              <div className="sg-paper sg-paper--saved">
                <img key={enregistree} src={mediaUrl(enregistree)} alt="Ma signature manuscrite" className="sg-reveal" />
              </div>
              <div className="sg-actions">
                <button type="button" className={BOUTON_PRIMAIRE} onClick={() => setModification(true)}>
                  <Icone nom="edit" />Modifier
                </button>
                <button type="button" className={BOUTON_SECONDAIRE} disabled={occupe} onClick={() => void retirer()} onBlur={() => setRetrait(false)}>
                  <Icone nom="delete" />{retrait ? "Confirmer la suppression" : "Supprimer"}
                </button>
              </div>
            </div>
            <ApercuActe user={user}>
              <img key={enregistree} src={mediaUrl(enregistree)} alt="" className="sg-reveal" />
            </ApercuActe>
          </div>
        </div>
      </Modale>
    );
  }

  return (
    <Modale titre="Dessiner votre signature" sousTitre="Dessinez-la ou chargez une photo : c'est ce tracé qui sera apposé à chaque visa." icone="draw" taille="lg" onClose={onClose}
      pied={
        <>
          {enregistree ? <button type="button" className={`${BOUTON_SECONDAIRE} mr-auto`} onClick={() => setModification(false)}>Revenir à l'actuelle</button> : null}
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Annuler</button>
          <button type="button" className={BOUTON_PRIMAIRE} disabled={!resultat || occupe} onClick={() => void enregistrer()}>
            <Icone nom="check" />Enregistrer ma signature
          </button>
        </>
      }>
      <div className="sg-host">
        <div className="sg">
          <div className="sg-main">
            <div className="sg-modes" role="tablist" aria-label="Ma signature">
              {([["draw", "Dessiner", "draw"], ["photo", "Charger une image", "photo_camera"]] as const).map(([cle, libelle, icone]) => (
                <button key={cle} type="button" role="tab" aria-selected={mode === cle} onClick={() => setMode(cle)}>
                  <Icone nom={icone} />{libelle}
                </button>
              ))}
            </div>

            {mode === "draw" ? (
              <div className="sg-paper">{large ? null : planche}</div>
            ) : photo ? (
              <div className="sg-paper sg-paper--saved">
                {apercu ? <img src={apercu} alt="Ma signature manuscrite" /> : <p className="sg-none">Aucun trait trouvé. Réduisez le nettoyage ou choisissez une image plus nette.</p>}
              </div>
            ) : (
              <label
                className={`sg-paper sg-drop${survol ? " is-over" : ""}`}
                htmlFor={`${id}-fichier`}
                onDragOver={(event) => {
                  event.preventDefault();
                  setSurvol(true);
                }}
                onDragLeave={() => setSurvol(false)}
                onDrop={(event) => {
                  event.preventDefault();
                  setSurvol(false);
                  void choisir(event.dataTransfer.files[0]);
                }}
              >
                <Icone nom="upload_file" />
                <strong>Déposez ou choisissez une image</strong>
                <span>Une photo de votre signature sur papier blanc suffit : le fond est retiré automatiquement.</span>
              </label>
            )}
            <input
              id={`${id}-fichier`}
              className="sg-file"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              tabIndex={mode === "photo" ? 0 : -1}
              onChange={(event) => {
                void choisir(event.target.files?.[0]);
                event.target.value = "";
              }}
            />

            {outils}
            {mode === "photo" && photo ? (
              <div className="sg-photo">
                <label htmlFor={`${id}-nettoyage`}>Nettoyage du fond</label>
                <input id={`${id}-nettoyage`} type="range" min={0} max={100} value={nettoyage} onChange={(event) => setNettoyage(Number(event.target.value))} />
                <label className={BOUTON_SECONDAIRE} htmlFor={`${id}-fichier`}>
                  <Icone nom="upload" />Autre image
                </label>
              </div>
            ) : null}
          </div>

          <ApercuActe user={user}>{apercu ? <img src={apercu} alt="" /> : null}</ApercuActe>
        </div>

        <dialog
          ref={plein}
          className="sg-full"
          aria-label="Ma signature"
          onCancel={(event) => {
            event.preventDefault();
            event.stopPropagation();
            fermerPleinEcran();
          }}
        >
          {large ? (
            <>
              <div className="sg-paper">{planche}</div>
              <div className="sg-full__bar">
                {outils}
                <button type="button" className={BOUTON_PRIMAIRE} onClick={fermerPleinEcran}>
                  <Icone nom="check" />Terminé
                </button>
              </div>
            </>
          ) : null}
        </dialog>
      </div>
    </Modale>
  );
}
