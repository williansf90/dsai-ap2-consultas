import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import {
  ROTULO_PERIODO,
  ROTULO_STATUS_INSCRICAO,
  ROTULO_STATUS_OFERTA,
  type InscricaoPainel,
  type Oferta,
  type Pagina,
} from "./tipos";

type UnidadeRef = { id: number; nome: string };
type Opcao = { id: number; nome: string };

/** Painel da lista de espera para recepção/admin, restrito às unidades permitidas. */
export default function PainelEspera() {
  const [aba, setAba] = useState<"inscricoes" | "ofertas">("inscricoes");
  const [unidadeId, setUnidadeId] = useState<number | null>(null);
  const [status, setStatus] = useState("");
  const [especialidadeId, setEspecialidadeId] = useState("");
  const [profissionalId, setProfissionalId] = useState("");
  const [dataInicio, setDataInicio] = useState("");
  const [dataFim, setDataFim] = useState("");
  const [pagina, setPagina] = useState(1);

  const { data: unidades, error: erroUnidades } = useQuery({
    queryKey: ["espera-painel-unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const unidadeAtiva = unidadeId ?? unidades?.[0]?.id ?? null;

  const { data: especialidades } = useQuery({
    queryKey: ["espera-painel-especialidades"],
    queryFn: () => api<{ itens: Opcao[] }>("/clinicas/especialidades"),
  });
  const { data: profissionais } = useQuery({
    queryKey: ["espera-painel-profissionais"],
    queryFn: () => api<{ itens: Opcao[] }>("/clinicas/profissionais"),
  });

  const filtros = new URLSearchParams();
  if (status) filtros.set(aba === "inscricoes" ? "status_inscricao" : "status_oferta", status);
  if (especialidadeId) filtros.set("especialidade_id", especialidadeId);
  if (profissionalId) filtros.set("profissional_id", profissionalId);
  if (dataInicio) filtros.set("data_inicio", dataInicio);
  if (dataFim) filtros.set("data_fim", dataFim);
  filtros.set("pagina", String(pagina));
  const parametros = filtros.toString();

  const { data: inscricoes, isLoading: carregandoInscricoes } = useQuery({
    queryKey: ["espera-painel-inscricoes", unidadeAtiva, parametros],
    queryFn: () => api<Pagina<InscricaoPainel>>(`/espera/unidades/${unidadeAtiva}/inscricoes?${parametros}`),
    enabled: aba === "inscricoes" && unidadeAtiva !== null,
  });
  const { data: ofertas, isLoading: carregandoOfertas } = useQuery({
    queryKey: ["espera-painel-ofertas", unidadeAtiva, parametros],
    queryFn: () => api<Pagina<Oferta>>(`/espera/unidades/${unidadeAtiva}/ofertas?${parametros}`),
    enabled: aba === "ofertas" && unidadeAtiva !== null,
  });
  const { data: ativas } = useQuery({
    queryKey: ["espera-painel-ativas", unidadeAtiva],
    queryFn: () =>
      api<Pagina<InscricaoPainel>>(`/espera/unidades/${unidadeAtiva}/inscricoes?status_inscricao=ativa&por_pagina=1`),
    enabled: unidadeAtiva !== null,
  });
  const { data: pendentes } = useQuery({
    queryKey: ["espera-painel-pendentes", unidadeAtiva],
    queryFn: () => api<Pagina<Oferta>>(`/espera/unidades/${unidadeAtiva}/ofertas?status_oferta=pendente&por_pagina=1`),
    enabled: unidadeAtiva !== null,
  });

  if (erroUnidades) return <p className="erro">{(erroUnidades as Error).message}</p>;
  if (!unidades) return <p className="suave">Carregando…</p>;
  if (unidades.length === 0) return <p className="suave">Você não tem acesso a nenhuma unidade.</p>;

  function mudarAba(nova: "inscricoes" | "ofertas") {
    setAba(nova);
    setPagina(1);
    setStatus("");
  }

  const dados = aba === "inscricoes" ? inscricoes : ofertas;
  const carregando = aba === "inscricoes" ? carregandoInscricoes : carregandoOfertas;

  return (
    <section>
      <h1>Lista de espera</h1>
      <p className="formulario linha">
        <label>
          Unidade
          <select value={unidadeAtiva ?? ""} onChange={(e) => { setUnidadeId(Number(e.target.value)); setPagina(1); }}>
            {unidades.map((u) => (
              <option key={u.id} value={u.id}>{u.nome}</option>
            ))}
          </select>
        </label>
      </p>
      <div className="abas" role="tablist">
        <button role="tab" aria-selected={aba === "inscricoes"} className={aba === "inscricoes" ? "" : "secundario"} onClick={() => mudarAba("inscricoes")}>
          Inscrições ({ativas?.total ?? 0} ativas)
        </button>
        <button role="tab" aria-selected={aba === "ofertas"} className={aba === "ofertas" ? "" : "secundario"} onClick={() => mudarAba("ofertas")}>
          Ofertas ({pendentes?.total ?? 0} pendentes)
        </button>
      </div>
      <form className="formulario linha cartao" onSubmit={(e) => { e.preventDefault(); setPagina(1); }}>
        <label>
          Situação
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(aba === "inscricoes" ? ROTULO_STATUS_INSCRICAO : ROTULO_STATUS_OFERTA).map(([valor, rotulo]) => (
              <option key={valor} value={valor}>{rotulo}</option>
            ))}
          </select>
        </label>
        <label>
          Especialidade
          <select value={especialidadeId} onChange={(e) => setEspecialidadeId(e.target.value)}>
            <option value="">Todas</option>
            {(especialidades?.itens ?? []).map((e) => (
              <option key={e.id} value={e.id}>{e.nome}</option>
            ))}
          </select>
        </label>
        <label>
          Profissional
          <select value={profissionalId} onChange={(e) => setProfissionalId(e.target.value)}>
            <option value="">Todos</option>
            {(profissionais?.itens ?? []).map((p) => (
              <option key={p.id} value={p.id}>{p.nome}</option>
            ))}
          </select>
        </label>
        <label>
          De
          <input type="date" value={dataInicio} onChange={(e) => setDataInicio(e.target.value)} />
        </label>
        <label>
          Até
          <input type="date" value={dataFim} onChange={(e) => setDataFim(e.target.value)} />
        </label>
        <button type="submit">Filtrar</button>
      </form>
      {carregando && <p className="suave">Carregando…</p>}
      {dados && dados.itens.length === 0 && <p className="suave">Nenhum resultado.</p>}
      {aba === "inscricoes" &&
        inscricoes?.itens.map((i) => (
          <article key={i.id} className="cartao">
            <p className="acoes">
              <strong>{i.paciente.nome}</strong>
              <span className="suave">{ROTULO_STATUS_INSCRICAO[i.status] ?? i.status}</span>
            </p>
            <p>
              {i.especialidade.nome} · {i.tipo_consulta ? i.tipo_consulta.nome : "qualquer tipo"} ·{" "}
              {i.profissional ? i.profissional.nome : "qualquer profissional"} ·{" "}
              {i.unidade ? i.unidade.nome : "qualquer unidade"}
            </p>
            <p className="suave">
              De {i.data_inicio} a {i.data_fim} · {i.periodo ? ROTULO_PERIODO[i.periodo] ?? i.periodo : "qualquer período"} ·{" "}
              inscrita em {formatarDataHora(i.criado_em)}
            </p>
          </article>
        ))}
      {aba === "ofertas" &&
        ofertas?.itens.map((o) => (
          <article key={o.id} className="cartao">
            <p className="acoes">
              <strong>{o.profissional.nome}</strong>
              <span className="suave">{ROTULO_STATUS_OFERTA[o.status] ?? o.status}</span>
            </p>
            <p>
              {o.especialidade.nome} — {o.tipo_consulta.nome}
            </p>
            <p className="suave">
              {o.unidade.nome} · {formatarDataHora(o.inicio)} · expira em {formatarDataHora(o.expira_em)}
            </p>
          </article>
        ))}
      {dados && dados.paginas > 1 && (
        <p className="acoes">
          <button className="secundario" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>
            Anterior
          </button>
          <span className="suave">
            Página {dados.pagina} de {dados.paginas}
          </span>
          <button className="secundario" disabled={pagina >= dados.paginas} onClick={() => setPagina(pagina + 1)}>
            Próxima
          </button>
        </p>
      )}
    </section>
  );
}
