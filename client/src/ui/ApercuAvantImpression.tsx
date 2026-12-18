import { useEffect, useRef, useState } from "react";
import { ApiError, enregistrerFichier, recupererFichier } from "../api/client";
import { Icone } from "./Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "./Modale";

/** Aperçu d'un document de l'API (PDF ou image, avec jeton) avant impression, avec impression et téléchargement. */
export function ApercuAvantImpression({ titre, sousTitre, chemin, nom, onClose }: { titre: string; sousTitre?: string; chemin: string; nom: string; onClose: () => void }) {
  const [fichier, setFichier] = useState<{ blob: Blob; nom: string; url: string } | null>(null);
  const [erreur, setErreur] = useState("");
  const cadre = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    let actif = true;
    let url = "";
    recupererFichier(chemin, nom)
      .then((recu) => {
        if (!actif) return;
        url = URL.createObjectURL(recu.blob);
        setFichier({ ...recu, url });
      })
      .catch((cause) => {
        if (actif) setErreur(cause instanceof ApiError ? cause.message : "Le document n'a pas pu être chargé.");
      });
    return () => {
      actif = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [chemin, nom]);

  const image = Boolean(fichier && fichier.blob.type.startsWith("image/"));

  function imprimer() {
    if (!fichier) return;
    if (image) {
      const fenetre = window.open("", "_blank");
      if (!fenetre) {
        setErreur("Le navigateur a bloqué la fenêtre d'impression : autorisez les fenêtres surgissantes pour ce site.");
        return;
      }
      fenetre.document.write(`<!doctype html><title>${nom}</title><style>@page{margin:10mm}body{margin:0}img{max-width:100%;display:block;margin:auto}</style><img src="${fichier.url}" onload="window.focus();window.print()">`);
      fenetre.document.close();
      return;
    }
    cadre.current?.contentWindow?.focus();
    cadre.current?.contentWindow?.print();
  }

  return (
    <Modale
      titre={titre}
      sousTitre={sousTitre}
      icone="print"
      taille="2xl"
      onClose={onClose}
      pied={
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Fermer</button>
          <button type="button" className={BOUTON_SECONDAIRE} disabled={!fichier} onClick={() => fichier && enregistrerFichier(fichier.blob, fichier.nom)}>
            <Icone nom="download" className="text-lg" />Télécharger
          </button>
          <button type="button" className={BOUTON_PRIMAIRE} disabled={!fichier} onClick={imprimer}>
            <Icone nom="print" className="text-lg" />Imprimer
          </button>
        </>
      }
    >
      {erreur ? (
        <p role="alert" className="text-sm text-error">{erreur}</p>
      ) : !fichier ? (
        <p role="status" className="py-12 text-center font-body-md text-body-md text-on-surface-variant">Chargement de l'aperçu…</p>
      ) : image ? (
        <img src={fichier.url} alt={titre} className="mx-auto max-h-[70vh] w-auto rounded border border-outline-variant bg-white" />
      ) : (
        <iframe ref={cadre} src={fichier.url} title={titre} className="h-[70vh] w-full rounded border border-outline-variant bg-white" />
      )}
    </Modale>
  );
}
