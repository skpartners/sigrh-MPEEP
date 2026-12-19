import qrcode from "qrcode-generator";
import { useMemo } from "react";
import { Modale } from "./Modale";

/** QR code de la page en cours : le scanner avec un téléphone ou une tablette ouvre la même page, sans rien recopier. */
export function OuvrirSurMobile({ onClose }: { onClose: () => void }) {
  const adresse = window.location.href;
  const dessin = useMemo(() => {
    const code = qrcode(0, "M");
    code.addData(adresse);
    code.make();
    return code.createSvgTag({ cellSize: 6, margin: 2, scalable: true });
  }, [adresse]);

  return (
    <Modale
      titre="Ouvrir sur mobile"
      sousTitre="Téléphone ou tablette"
      icone="qr_code_2"
      onClose={onClose}
      pied={<button type="button" onClick={onClose} className="rounded-lg border border-hairline px-4 py-2 font-label-md text-label-md">Fermer</button>}
    >
      <div className="flex flex-col items-center gap-3 text-center">
        <div
          role="img"
          aria-label="QR code de la page en cours"
          className="h-56 w-56 rounded-lg border border-hairline bg-white p-2"
          dangerouslySetInnerHTML={{ __html: dessin }}
        />
        <p className="font-body-md text-body-md text-on-surface">Scannez ce code avec l'appareil photo de votre téléphone ou de votre tablette.</p>
        <p className="font-label-sm text-label-sm text-on-surface-variant">
          La page s'ouvre dans le navigateur de l'appareil ; connectez-vous avec votre compte si on vous le demande. Pour l'installer comme une application, utilisez « Ajouter à l'écran d'accueil ».
        </p>
      </div>
    </Modale>
  );
}
