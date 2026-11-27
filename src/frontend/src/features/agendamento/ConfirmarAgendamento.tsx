import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import SeletorHorarios, { type HorarioLivre } from "@/features/agenda/SeletorHorarios";
import type { ProfissionalPublico } from "@/features/clinicas/PaginaProfissional";
import { api, ErroApi } from "@/shared/api";
import { formatarDataHora, formatarPreco } from "@/shared/datas";
import { lerIntencao } from "@/shared/intencao";
import Spinner from "@/shared/ui/Spinner";
import type { Consulta } from "./tipos";

const MSG_OCUPADO = "Este horário acabou de ser ocupado. Escolha outro horário disponível.";

export default function ConfirmarAgendamento() {
  const local = useLocation();
  const leitura = lerIntencao(local.search);
  const intencao = leitura.valida ? leitura.intencao : null;
  const [novoHorario, setNovoHorario] = useState<HorarioLivre | null>(null);

  const { data: prof, isLoading, error } = useQuery({
    queryKey: ["profissional", String(intencao?.profissionalId ?? "")],
    queryFn: () => api<ProfissionalPublico>(`/publico/profissionais/${intencao!.profissionalId}`),
    enabled: Boolean(intencao),
  });

  const tipos = prof?.especialidades.flatMap((e) => e.tipos.map((t) => ({ ...t, especialidade: e.nome }))) ?? [];
  const tipo = intencao ? (tipos.find((t) => t.id === intencao.tipoConsultaId) ?? null) : null;
  const unidade = intencao ? (prof?.unidades.find((u) => u.id === intencao.unidadeId) ?? null) : null;
  const inicio = novoHorario?.inicio ?? intencao?.inicio ?? "";

  const marcar = useMutation({
    mutationFn: () =>
      api<Consulta>("/consultas", {
        method: "POST",
        body: JSON.stringify({
          profissional_id: intencao!.profissionalId,
          tipo_consulta_id: intencao!.tipoConsultaId,
          unidade_id: novoHorario?.unidade_id ?? intencao!.unidadeId,
          inicio,
          forma_pagamento: "particular",
        }),
      }),
  });

  if (!intencao) {
    return (
      <section className="cartao">
        <h1>Não foi possível continuar o agendamento</h1>
        <p role="alert" className="erro">
          {leitura.valida ? "Seleção inválida." : leitura.mensagem}
        </p>
        <Link to="/busca" className="botao-secundario">
          Voltar à busca
        </Link>
      </section>
    );
  }

  if (error) {
    return (
      <section className="cartao">
        <h1>Não foi possível carregar o profissional</h1>
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
        <Link to="/busca" className="botao-secundario">
          Voltar à busca
        </Link>
      </section>
    );
  }
  if (isLoading || !prof) return <Spinner />;

  const problema = !tipo
    ? "Este tipo de consulta não é atendido por este profissional."
    : !unidade
      ? "Este profissional não atende nesta unidade."
      : null;
  if (problema) {
    return (
      <section className="cartao">
        <h1>Seleção indisponível</h1>
        <p role="alert" className="erro">
          {problema}
        </p>
        <Link to={`/profissionais/${prof.id}`} className="botao-secundario">
          Escolher outro horário
        </Link>
      </section>
    );
  }

  function aoEscolher(h: HorarioLivre) {
    // mantém o aviso de conflito e o seletor visíveis até a nova confirmação
    setNovoHorario(h);
  }

  if (marcar.isSuccess) {
    return (
      <section className="cartao">
        <h1 className="sucesso">Consulta marcada!</h1>
        <p>
          {marcar.data.profissional.nome} — {formatarDataHora(marcar.data.inicio)} na {marcar.data.unidade.nome}.
        </p>
        <Link className="botao" to="/minhas-consultas">
          Ver minhas consultas
        </Link>
      </section>
    );
  }

  const erro = marcar.error as ErroApi | null;
  const ocupado = erro?.status === 409;

  return (
    <section className="cartao">
      <h1>Confirmar consulta</h1>
      <dl className="resumo-consulta">
        <div>
          <dt>Profissional</dt>
          <dd>{prof.nome}</dd>
        </div>
        <div>
          <dt>Especialidade</dt>
          <dd>{tipo!.especialidade}</dd>
        </div>
        <div>
          <dt>Tipo de consulta</dt>
          <dd>
            {tipo!.nome} ({tipo!.duracao_min} min)
          </dd>
        </div>
        <div>
          <dt>Unidade</dt>
          <dd>
            {unidade!.nome} — {unidade!.endereco}
          </dd>
        </div>
        <div>
          <dt>Data e horário</dt>
          <dd>{formatarDataHora(inicio)}</dd>
        </div>
        <div>
          <dt>Valor (particular)</dt>
          <dd>{formatarPreco(tipo!.preco_centavos)}</dd>
        </div>
      </dl>
      {erro && (
        <>
          <p role="alert" className="alerta alerta-erro">
            {ocupado ? MSG_OCUPADO : erro.message}
          </p>
          {ocupado && (
            <div className="cartao">
              <h2>Escolha outro horário</h2>
              <SeletorHorarios
                profissionalId={prof.id}
                tipoConsultaId={tipo!.id}
                unidades={prof.unidades}
                unidadeId={unidade!.id}
                selecionado={novoHorario}
                aoSelecionar={aoEscolher}
              />
              {novoHorario && <p className="suave">Novo horário: {formatarDataHora(novoHorario.inicio)}</p>}
            </div>
          )}
        </>
      )}
      <div className="acoes">
        <button className="botao" onClick={() => marcar.mutate()} disabled={marcar.isPending}>
          {marcar.isPending ? "Marcando…" : "Confirmar consulta"}
        </button>
        <Link to={`/profissionais/${prof.id}`}>Voltar</Link>
      </div>
    </section>
  );
}
