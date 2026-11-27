/** Indicador de carregamento acessível (role="status"), com rótulo visível. */
export default function Spinner({ rotulo = "Carregando…" }: { rotulo?: string }) {
  return (
    <span className="spinner" role="status">
      <span className="spinner-anel" aria-hidden="true" />
      {rotulo}
    </span>
  );
}
