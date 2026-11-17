import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import type { OpcoesEspera, Ref } from "./tipos";

type BuscaProfissionais = { itens: { id: number; nome: string }[] };

/** Formulário de inscrição na lista de espera (limite de 5 ativas; não garante agendamento). */
export default function InscricaoForm({ aoCriar }: { aoCriar: () => void }) {
  const { data: opcoes, error } = useQuery({
    queryKey: ["espera-opcoes"],
    queryFn: () => api<OpcoesEspera>("/espera/opcoes"),
  });
  const [especialidadeId, setEspecialidadeId] = useState("");
  const [tipoId, setTipoId] = useState("");
  const [profissionalId, setProfissionalId] = useState("");
  const [unidadeId, setUnidadeId] = useState("");
  const [dataInicio, setDataInicio] = useState("");
  const [dataFim, setDataFim] = useState("");
  const [periodo, setPeriodo] = useState("");
  const [erroLocal, setErroLocal] = useState<string | null>(null);

  const { data: profissionais } = useQuery({
    queryKey: ["espera-profissionais", especialidadeId],
    queryFn: () => api<BuscaProfissionais>(`/publico/profissionais?especialidade_id=${especialidadeId}&pagina=1`),
    enabled: Boolean(especialidadeId),
  });

  const criar = useMutation({
    mutationFn: () =>
      api("/espera/inscricoes", {
        method: "POST",
        body: JSON.stringify({
          especialidade_id: Number(especialidadeId),
          tipo_consulta_id: tipoId ? Number(tipoId) : null,
          profissional_id: profissionalId ? Number(profissionalId) : null,
          unidade_id: unidadeId ? Number(unidadeId) : null,
          data_inicio: dataInicio,
          data_fim: dataFim,
          periodo: periodo || null,
        }),
      }),
    onSuccess: () => {
      setErroLocal(null);
      setDataInicio("");
      setDataFim("");
      aoCriar();
    },
  });

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (!especialidadeId) {
      setErroLocal("Escolha uma especialidade.");
      return;
    }
    if (!dataInicio || !dataFim) {
      setErroLocal("Informe a data inicial e a data final.");
      return;
    }
    if (dataInicio > dataFim) {
      setErroLocal("A data inicial deve ser igual ou anterior à final.");
      return;
    }
    setErroLocal(null);
    criar.mutate();
  }

  if (error) return <p className="erro">{(error as Error).message}</p>;
  if (!opcoes) return <p className="suave">Carregando…</p>;

  const especialidadeAtual = opcoes.especialidades.find((e) => e.id === Number(especialidadeId));
  const tipos = especialidadeAtual?.tipos ?? [];

  return (
    <form className="formulario linha cartao" onSubmit={enviar} aria-label="Inscrição na lista de espera">
      <label>
        Especialidade
        <select value={especialidadeId} onChange={(e) => { setEspecialidadeId(e.target.value); setTipoId(""); setProfissionalId(""); }}>
          <option value="">Escolha…</option>
          {opcoes.especialidades.map((e) => (
            <option key={e.id} value={e.id}>{e.nome}</option>
          ))}
        </select>
      </label>
      <label>
        Tipo de consulta
        <select value={tipoId} onChange={(e) => setTipoId(e.target.value)} disabled={!especialidadeId}>
          <option value="">Qualquer compatível</option>
          {tipos.map((t: Ref) => (
            <option key={t.id} value={t.id}>{t.nome}</option>
          ))}
        </select>
      </label>
      <label>
        Profissional
        <select value={profissionalId} onChange={(e) => setProfissionalId(e.target.value)} disabled={!especialidadeId}>
          <option value="">Qualquer compatível</option>
          {(profissionais?.itens ?? []).map((p) => (
            <option key={p.id} value={p.id}>{p.nome}</option>
          ))}
        </select>
      </label>
      <label>
        Unidade
        <select value={unidadeId} onChange={(e) => setUnidadeId(e.target.value)}>
          <option value="">Qualquer compatível</option>
          {opcoes.unidades.map((u) => (
            <option key={u.id} value={u.id}>{u.nome}</option>
          ))}
        </select>
      </label>
      <label>
        Data inicial
        <input type="date" value={dataInicio} onChange={(e) => setDataInicio(e.target.value)} />
      </label>
      <label>
        Data final
        <input type="date" value={dataFim} onChange={(e) => setDataFim(e.target.value)} />
      </label>
      <label>
        Período
        <select value={periodo} onChange={(e) => setPeriodo(e.target.value)}>
          <option value="">Qualquer</option>
          <option value="manha">Manhã</option>
          <option value="tarde">Tarde</option>
          <option value="noite">Noite</option>
        </select>
      </label>
      {erroLocal && (
        <p role="alert" className="erro">
          {erroLocal}
        </p>
      )}
      {criar.error && (
        <p role="alert" className="erro">
          {(criar.error as Error).message}
        </p>
      )}
      <button type="submit" disabled={criar.isPending}>
        {criar.isPending ? "Inscrevendo…" : "Entrar na lista de espera"}
      </button>
      <p className="suave" style={{ gridColumn: "1 / -1" }}>
        Limite de 5 inscrições ativas. A inscrição não garante o agendamento: você será avisado quando surgir um horário compatível.
      </p>
    </form>
  );
}
