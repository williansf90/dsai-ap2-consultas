/** Painel geral de integrações: indicadores reais do banco e atividades recentes. */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { listarIndicadores } from "./service";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";

export type NavegacaoItem = { para: string; rotulo: string };

export default function DashboardIntegracao() {
  const consulta = useQuery({
    queryKey: ["integracoes-indicadores"],
    queryFn: listarIndicadores,
    retry: false,
  });

  const modulos: NavegacaoItem[] = [
    { para: "/integracoes/eventos", rotulo: "Eventos de negócio" },
    { para: "/integracoes/tokens", rotulo: "Tokens de API" },
    { para: "/integracoes/webhooks", rotulo: "Webhooks" },
    { para: "/integracoes/automacoes", rotulo: "Automações" },
    { para: "/integracoes/monitoramento", rotulo: "Monitoramento" },
  ];

  const indicadores = consulta.data;

  return (
    <section>
      <h1>Central de Integrações e Automações</h1>
      <Secao titulo="Visão geral">
        {consulta.isLoading && <span className="suave"> carregando…</span>}
        {consulta.error && <ErroAdmin erro={consulta.error} />}
        {!consulta.isLoading && !consulta.error && indicadores && (
          <div className="indicadores">
            <div className="cartao indicador">
              <p className="rotulo">Integrações</p>
              <p className="valor">{indicadores.quantidade_integracoes}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Ativas</p>
              <p className="valor">{indicadores.integracaoes_ativas}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Inativas</p>
              <p className="valor">{indicadores.integracaoes_inativas}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Webhooks</p>
              <p className="valor">{indicadores.webhooks}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Webhooks ativos</p>
              <p className="valor">{indicadores.webhooks_ativos}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Eventos processados</p>
              <p className="valor">{indicadores.eventos_processados}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Eventos pendentes</p>
              <p className="valor">{indicadores.eventos_pendentes}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Eventos falhados</p>
              <p className="valor">{indicadores.eventos_falhados}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Entregas bem-sucedidas</p>
              <p className="valor">{indicadores.entregas_bem_sucedidas}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Entregas falhadas</p>
              <p className="valor">{indicadores.entregas_falhadas}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Automações ativas</p>
              <p className="valor">{indicadores.automacoes_ativas}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Execuções de automações</p>
              <p className="valor">{indicadores.execucoes_automacoes}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Tarefas pendentes</p>
              <p className="valor">{indicadores.tarefas_pendentes}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Tarefas processando</p>
              <p className="valor">{indicadores.tarefas_processando}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Tarefas falhadas</p>
              <p className="valor">{indicadores.tarefas_falhadas}</p>
            </div>
            <div className="cartao indicador">
              <p className="rotulo">Erros recentes</p>
              <p className="valor">{indicadores.erros_recentes}</p>
            </div>
          </div>
        )}
      </Secao>
      <Secao titulo="Módulos">
        {indicadores && Object.values(indicadores).every((v) => v === 0) ? (
          <EstadoVazio
            titulo="Nenhuma integração configurada ainda"
            descricao="Comece criando um token de API, um webhook ou uma automação."
            acao={<ul className="modulos">{modulos.map((m) => <li key={m.para}><Link to={m.para}>{m.rotulo}</Link></li>)}</ul>}
          />
        ) : (
          <ul className="modulos">
            {modulos.map((m) => (
              <li key={m.para}>
                <Link to={m.para}>{m.rotulo}</Link>
              </li>
            ))}
          </ul>
        )}
      </Secao>
    </section>
  );
}
