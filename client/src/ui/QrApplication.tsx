import qrcode from "qrcode-generator";
import { useMemo } from "react";

/** QR code qui ouvre l'application web : on le scanne avec un téléphone ou une tablette. */
export function QrApplication({ taille = "7.5rem" }: { taille?: string }) {
  const adresse = `${window.location.origin}${import.meta.env.BASE_URL}`;
  const dessin = useMemo(() => {
    const code = qrcode(0, "M");
    code.addData(adresse);
    code.make();
    return code.createSvgTag({ cellSize: 6, margin: 2, scalable: true });
  }, [adresse]);
  return (
    <div
      role="img"
      aria-label="QR code pour ouvrir le SIGRH sur mobile ou tablette"
      className="shrink-0 rounded-lg border border-hairline bg-white p-1.5"
      style={{ width: taille, height: taille }}
      dangerouslySetInnerHTML={{ __html: dessin }}
    />
  );
}
