/** Disponibilização de termo de consentimento a um paciente.
 *
 * Perfis autorizados: admin, recepcao, profissional.
 * Envia termo_id, paciente_id e data_expiracão. O backend preenche unidade_id.
 * Exibe o token gerado (somente nesta resposta) com botão de copiar.
 * Trata HTTP 409 (solicitação pendente já existente).
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { listarTermos, disponibilizar } from "./service";
import type { SolicitacaoAceiteCreate } from "./tipos";
import { localParaIso } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";

export default function Disponibilizar() {
  const [termoId, setTermoId] = useState("");
  const [pacienteId, setPacienteId] = useState("");
  const [dataExpiracao, setDataExpiracao] = useState("");
  const [tokenGerado, setTokenGerado] = useState<string | null>(null);
  const [erroLocal, setErroLocal] = useState<string | null>(null);

  const { data: termos, isLoading, error } = useQuery({
    queryKey: ["termos-ativos-disponibilizar"],
    queryFn: () => listarTermos({ ativo: true }),
  });

  const disponibilizarMut = useMutation({
    mutationFn: (dados: SolicitacaoAceiteCreate) => disponibilizar(dados),
    onSuccess: (resposta) => {
      setTokenGerado(resposta.token);
      setErroLocal(null);
    },
  });

  function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErroLocal(null);
    if (!termoId.trim()) {
      setErroLocal("Selecione um termo.");
      return;
    }
    if (!pacienteId.trim()) {
      setErroLocal("Informe o ID do paciente.");
      return;
    }
    if (!dataExpiracao) {
      setErroLocal("Informe a data de expiração.");
      return;
    }
    disponibilizarMut.mutate({
      termo_id: Number(termoId),
      paciente_id: Number(pacienteId),
      data_expiracao: localParaIso(dataExpiracao),
    });
  }

  function copiarToken() {
    if (!tokenGerado) return;
    navigator.clipboard.writeText(tokenGerado);
  }

  if (isLoading) return <Spinner rotulo="Carregando termos ativos…" />;
  if (error) {
    return (
      <EstadoVazio
        titulo="Não foi possível carregar os termos."
        descricao={(error as Error).message}
      />
    );
  }

  const termosAtivos = termos?.itens ?? [];

  return (
    <section>
      <h1>Disponibilizar termo a paciente</h1>
      <p className="suave">
        Selecione um modelo ativo, informe o paciente e o prazo de expiração. O token gerado será
        mostrado apenas aqui — copie e entregue ao paciente por meios externos (impresso, WhatsApp,
        e-mail externo).
      </p>

      {disponibilizarMut.isError && (
        <p role="alert" className="erro">
          {(disponibilizarMut.error as Error).message}
        </p>
      )}
      {erroLocal && <p role="alert" className="erro">{erroLocal}</p>}

      <form className="formulario" onSubmit={aoSubmeter}>
        <label className="campo">
          Modelo de termo (ativo)
          <select
            aria-label="Termo"
            value={termoId}
            onChange={(e) => setTermoId(e.target.value)}
            required
          >
            <option value="">Escolha…</option>
            {termosAtivos.map((t) => (
              <option key={t.id} value={String(t.id)}>
                {t.titulo} (v{t.numero_versao}) · {t.categoria}
              </option>
            ))}
          </select>
        </label>
        <label className="campo">
          ID do paciente
          <input
            aria-label="ID do paciente"
            type="number"
            value={pacienteId}
            onChange={(e) => setPacienteId(e.target.value)}
            placeholder="Ex.: 42"
            required
          />
        </label>
        <label className="campo">
          Data de expiração
          <input
            aria-label="Data de expiração"
            type="datetime-local"
            value={dataExpiracao}
            onChange={(e) => setDataExpiracao(e.target.value)}
            required
          />
        </label>
        <p className="acoes">
          <button type="submit" disabled={disponibilizarMut.isPending} className="botao">
            {disponibilizarMut.isPending ? "Disponibilizando…" : "Disponibilizar termo"}
          </button>
        </p>
      </form>

      {tokenGerado && (
        <div className="cartao">
          <h2>Link gerado com sucesso</h2>
          <p className="suave">
            Copie o link abaixo e entregue ao paciente. O link não será mostrado novamente.
          </p>
          <div className="relatorio-filtros">
            <label className="campo">
              Link de aceite
              <input
                aria-label="Link de aceite"
                readOnly
                value={`${window.location.origin}/termo/aceitar/${tokenGerado}`}
              />
            </label>
            <button
              type="button"
              onClick={copiarToken}
              className="secundario"
              disabled={disponibilizarMut.isPending}
            >
              Copiar link
            </button>
          </div>
          <p className="suave">
            O token é de uso único para aceite/recusa. Após o paciente decidir, o link não poderá ser
            reutilizado para alterar a decisão. A leitura do conteúdo permanece acessível até a
            expiração.
          </p>
        </div>
      )}

      {disponibilizarMut.isSuccess && (
        <p role="status" className="sucesso">
          Termo disponibilizado com sucesso.
        </p>
      )}
    </section>
  );
}
