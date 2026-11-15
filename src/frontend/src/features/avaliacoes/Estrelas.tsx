/** Estrelas de exibição (média) e seletor de nota (formulário). */
export function Estrelas({ nota, rotulo = true }: { nota: number; rotulo?: boolean }) {
  const texto = `Nota ${nota.toFixed(1)} de 5`;
  const cheias = Math.round(nota);
  return (
    <span className="estrelas" role="img" aria-label={rotulo ? texto : undefined} title={texto}>
      {[1, 2, 3, 4, 5].map((n) => (
        <span key={n} aria-hidden="true">
          {n <= cheias ? "★" : "☆"}
        </span>
      ))}
    </span>
  );
}

export function SeletorEstrelas({ nota, aoEscolher }: { nota: number | null; aoEscolher: (n: number) => void }) {
  return (
    <div className="estrelas seletor" role="radiogroup" aria-label="Nota de 1 a 5 estrelas">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={nota === n}
          aria-label={`${n} ${n === 1 ? "estrela" : "estrelas"}`}
          className={nota !== null && n <= nota ? "escolhida" : ""}
          onClick={() => aoEscolher(n)}
        >
          {nota !== null && n <= nota ? "★" : "☆"}
        </button>
      ))}
    </div>
  );
}
