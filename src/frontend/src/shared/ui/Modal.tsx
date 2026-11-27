import { useEffect, useRef, type ReactNode } from "react";

type Props = {
  aberto: boolean;
  titulo: string;
  aoFechar: () => void;
  acoes?: ReactNode;
  children: ReactNode;
};

const FOCAVEIS =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Modal acessível: role="dialog", aria-modal, foco aprisionado, Escape e
 * backdrop fecham, e o foco retorna ao disparador ao fechar. */
export default function Modal({ aberto, titulo, aoFechar, acoes, children }: Props) {
  const dialogoRef = useRef<HTMLDivElement>(null);
  const disparadorRef = useRef<HTMLElement | null>(null);
  const aoFecharRef = useRef(aoFechar);
  aoFecharRef.current = aoFechar;

  useEffect(() => {
    if (!aberto) return;
    disparadorRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialogoRef.current?.focus();

    function prenderFoco(e: KeyboardEvent) {
      const dialogo = dialogoRef.current;
      if (!dialogo) return;
      const focaveis = Array.from(dialogo.querySelectorAll<HTMLElement>(FOCAVEIS));
      if (focaveis.length === 0) {
        e.preventDefault();
        dialogo.focus();
        return;
      }
      const primeiro = focaveis[0];
      const ultimo = focaveis[focaveis.length - 1];
      const ativo = document.activeElement;
      if (!(ativo instanceof HTMLElement) || !dialogo.contains(ativo)) {
        e.preventDefault();
        primeiro.focus();
        return;
      }
      if (e.shiftKey && (ativo === primeiro || ativo === dialogo)) {
        e.preventDefault();
        ultimo.focus();
      } else if (!e.shiftKey && ativo === ultimo) {
        e.preventDefault();
        primeiro.focus();
      }
    }

    function aoTeclar(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        aoFecharRef.current();
      } else if (e.key === "Tab") {
        prenderFoco(e);
      }
    }

    document.addEventListener("keydown", aoTeclar);
    return () => {
      document.removeEventListener("keydown", aoTeclar);
      disparadorRef.current?.focus();
    };
  }, [aberto]);

  if (!aberto) return null;

  return (
    <div className="modal-fundo" onClick={aoFechar}>
      <div
        ref={dialogoRef}
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label={titulo}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
      >
        <h2>{titulo}</h2>
        {children}
        {acoes && <div className="acoes modal-acoes">{acoes}</div>}
      </div>
    </div>
  );
}
