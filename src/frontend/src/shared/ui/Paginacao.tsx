type Props = {
  pagina: number;
  paginas: number;
  aoMudar: (pagina: number) => void;
  resumo?: string;
};

/** Paginação padronizada; não renderiza nada quando há uma única página. */
export default function Paginacao({ pagina, paginas, aoMudar, resumo }: Props) {
  if (paginas <= 1) return null;
  return (
    <nav className="paginacao" aria-label="Paginação">
      <button className="secundario" disabled={pagina <= 1} onClick={() => aoMudar(pagina - 1)}>
        Anterior
      </button>
      <span className="suave">{resumo ?? `Página ${pagina} de ${paginas}`}</span>
      <button className="secundario" disabled={pagina >= paginas} onClick={() => aoMudar(pagina + 1)}>
        Próxima
      </button>
    </nav>
  );
}
