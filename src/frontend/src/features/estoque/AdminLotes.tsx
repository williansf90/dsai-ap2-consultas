/** Gestão de lotes: listagem, detalhe e bloqueio/quarentena. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import { listarLotes, obterLote, bloquearLote, desbloquearLote, quarentenaLote } from "./service";
import type { LoteEstoqueOut } from "./types";
import Modal from "@/shared/ui/Modal";

export default function AdminLotes() {
  const lista = useListaAdmin<LoteEstoqueOut>("estoque/lotes");
  const queryClient = useQueryClient();
  const [detalheId, setDetalheId] = useState<number | null>(null);
  const [acaoId, setAcaoId] = useState<number | null>(null);
  const [acaoTipo, setAcaoTipo] = useState<"bloquear" | "desbloquear" | "quarentena" | null>(null);
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/lotes"] });

  const bloquear = useMutation({
    mutationFn: (id: number) => bloquearLote(id),
    onSuccess: atualizar,
  });
  const desbloquear = useMutation({
    mutationFn: (id: number) => desbloquearLote(id),
    onSuccess: atualizar,
  });
  const quarentena = useMutation({
    mutationFn: (id: number) => quarentenaLote(id),
    onSuccess: atualizar,
  });

  const badgeStatus = (status: string) => {
    const classe = status === "ativo" ? "badge" : status === "bloqueado" || status === "quarentena" ? "badge alerta" : "badge vencido";
    return <span className={classe}>{status}</span>;
  };

  return (
    <section>
      <h1>Lotes e validade</h1>
      {lista.controles}
      <ErroAdmin erro={bloquear.error ?? desbloquear.error ?? quarentena.error} />
      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>Lote</th>
              <th>Produto</th>
              <th>Fabricação</th>
              <th>Validade</th>
              <th>Qtd atual</th>
              <th>Unidade</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens.map((l) => (
              <tr key={l.id}>
                <td>{l.numero_lote}</td>
                <td>{l.produto_nome}</td>
                <td>{l.data_fabricacao ?? "—"}</td>
                <td>{l.data_validade ?? "—"}</td>
                <td>{l.quantidade_atual}</td>
                <td>{l.unidade_id}</td>
                <td>{badgeStatus(l.status)}</td>
                <td>
                  <button className="secundario" onClick={() => setDetalheId(l.id === detalheId ? null : l.id)}>
                    {l.id === detalheId ? "Ocultar" : "Detalhe"}
                  </button>
                  {l.status === "ativo" ? (
                    <>
                      <button
                        className="secundario"
                        onClick={() => {
                          setAcaoId(l.id);
                          setAcaoTipo("bloquear");
                        }}
                      >
                        Bloquear
                      </button>
                      <button
                        className="secundario"
                        onClick={() => {
                          setAcaoId(l.id);
                          setAcaoTipo("quarentena");
                        }}
                      >
                        Quarentena
                      </button>
                    </>
                  ) : l.status === "bloqueado" ? (
                    <button
                      className="secundario"
                      onClick={() => {
                        setAcaoId(l.id);
                        setAcaoTipo("desbloquear");
                      }}
                    >
                      Desbloquear
                    </button>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lista.paginacao}

      {detalheId !== null && (
        <Secao titulo="Detalhe do lote">
          <p>Carregando detalhe…</p>
        </Secao>
      )}

      {acaoId !== null && acaoTipo !== null && (
        <Modal
          aberto={true}
          titulo={acaoTipo === "bloquear" ? "Bloquear lote" : acaoTipo === "desbloquear" ? "Desbloquear lote" : "Colocar lote em quarentena"}
          aoFechar={() => {
            setAcaoId(null);
            setAcaoTipo(null);
          }}
          acoes={
            <>
              <button className="secundario" onClick={() => {
                setAcaoId(null);
                setAcaoTipo(null);
              }}>
                Voltar
              </button>
              <button
                disabled={acaoTipo === "bloquear" ? bloquear.isPending : acaoTipo === "desbloquear" ? desbloquear.isPending : quarentena.isPending}
                onClick={() => {
                  if (acaoTipo === "bloquear") bloquear.mutate(acaoId);
                  if (acaoTipo === "desbloquear") desbloquear.mutate(acaoId);
                  if (acaoTipo === "quarentena") quarentena.mutate(acaoId);
                  setAcaoId(null);
                  setAcaoTipo(null);
                }}
              >
                Confirmar
              </button>
            </>
          }
        >
          <p>Tem certeza que deseja realizar esta ação no lote?</p>
        </Modal>
      )}
    </section>
  );
}
