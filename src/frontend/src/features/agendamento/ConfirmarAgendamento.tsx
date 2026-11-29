import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import SeletorHorarios, { type HorarioLivre } from "@/features/agenda/SeletorHorarios";
import type { ProfissionalPublico } from "@/features/clinicas/PaginaProfissional";
import type { Carteirinha } from "@/features/convenios/tipos";
import { api, ErroApi } from "@/shared/api";
import { formatarData, formatarDataHora, formatarPreco } from "@/shared/datas";
import { lerIntencao } from "@/shared/intencao";
import Spinner from "@/shared/ui/Spinner";
import type { Consulta } from "./tipos";

const MSG_OCUPADO = "Este horário acabou de ser ocupado. Escolha outro horário disponível.";

export default function ConfirmarAgendamento() {
  const local = useLocation();
  const leitura = lerIntencao(local.search);
  const intencao = leitura.valida ? leitura.intencao : null;
  const [novoHorario, setNovoHorario] = useState<HorarioLivre | null>(null);
  const [forma, setForma] = useState<"particular" | "convenio">("particular");
  const [detalhe, setDetalhe] = useState<"cartao" | "pix" | "dinheiro">("cartao");
  const [cartaoFinal, setCartaoFinal] = useState("");
  const [carteirinhaId, setCarteirinhaId] = useState("");

  const { data: prof, isLoading, error } = useQuery({
    queryKey: ["profissional", String(intencao?.profissionalId ?? "")],
    queryFn: () => api<ProfissionalPublico>(`/publico/profissionais/${intencao!.profissionalId}`),
    enabled: Boolean(intencao),
  });
  const carteirinhas = useQuery({
    queryKey: ["carteirinhas"],
    queryFn: () => api<Carteirinha[]>("/carteirinhas"),
    enabled: forma === "convenio",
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
          forma_pagamento: forma,
          detalhe_pagamento: forma === "particular" ? detalhe : undefined,
          cartao_final: forma === "particular" && detalhe === "cartao" ? cartaoFinal : undefined,
          carteirinha_id: forma === "convenio" && carteirinhaId ? Number(carteirinhaId) : undefined,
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
          {marcar.data.sala ? ` Sala: ${marcar.data.sala.nome} (${marcar.data.sala.codigo}).` : ""}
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
          <dt>Valor</dt>
          <dd>{forma === "convenio" ? "Coberto pelo convênio" : formatarPreco(tipo!.preco_centavos)}</dd>
        </div>
      </dl>
      <fieldset className="formulario">
        <legend>Forma de pagamento</legend>
        <label className="acoes">
          <input type="radio" name="forma" checked={forma === "particular"} onChange={() => setForma("particular")} />
          Particular
        </label>
        <label className="acoes">
          <input type="radio" name="forma" checked={forma === "convenio"} onChange={() => setForma("convenio")} />
          Convênio
        </label>
        {forma === "particular" && (
          <label>
            Como deseja pagar?
            <select value={detalhe} onChange={(e) => setDetalhe(e.target.value as typeof detalhe)}>
              <option value="cartao">Cartão</option>
              <option value="pix">Pix</option>
              <option value="dinheiro">Dinheiro no local</option>
            </select>
          </label>
        )}
        {forma === "particular" && detalhe === "cartao" && (
          <label>
            Últimos 4 dígitos do cartão
            <input
              value={cartaoFinal}
              onChange={(e) => setCartaoFinal(e.target.value.replace(/\D/g, "").slice(0, 4))}
              inputMode="numeric"
              placeholder="0000"
              aria-describedby="aviso-cartao"
            />
          </label>
        )}
        <p id="aviso-cartao" className="suave">
          {forma === "particular" && detalhe === "cartao"
            ? "Apenas os 4 últimos dígitos, para simulação — nenhum dado do cartão é armazenado."
            : forma === "convenio"
              ? "O convênio precisa ser aceito pelo profissional e pela unidade."
              : ""}
        </p>
        {forma === "convenio" && (
          <label>
            Carteirinha
            <select value={carteirinhaId} onChange={(e) => setCarteirinhaId(e.target.value)}>
              <option value="">Escolha a carteirinha…</option>
              {carteirinhas.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.convenio.nome} — {c.plano.nome} · validade {formatarData(c.validade)}
                </option>
              ))}
            </select>
          </label>
        )}
        {forma === "convenio" && carteirinhas.data?.length === 0 && (
          <p className="suave">
            Você não tem carteirinhas. Cadastre em <Link to="/meus-convenios">Meus convênios</Link> ou escolha
            pagamento particular.
          </p>
        )}
      </fieldset>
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
