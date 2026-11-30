/** Movimentações de estoque: listagem, ajuste de saldo, consumo FEFO e reserva/liberação. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import {
  listarMovimentacoes,
  registrarMovimentacao,
  consumoFefo,
  reservarEstoque,
  liberarReserva,
  ajusteEstoque,
} from "./service";
import type { MovimentacaoEstoqueOut } from "./types";

type FiltroMov = {
  produto_id?: number;
  lote_id?: number;
  unidade_id?: number;
  tipo?: string;
  data_inicio?: string;
  data_fim?: string;
};

const VAZIO_FILTRO: FiltroMov = {};

export default function MovimentacoesEstoque() {
  const [filtro, setFiltro] = useState<FiltroMov>(VAZIO_FILTRO);
  const lista = useListaAdmin<MovimentacaoEstoqueOut>("estoque/movimentacoes");
  const queryClient = useQueryClient();
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/movimentacoes"] });

  // ---------- Ajuste ----------
  const [ajuste, setAjuste] = useState({
    produto_id: "",
    unidade_id: "",
    lote_id: "",
    quantidade: "",
    tipo: "ajuste_positivo" as "ajuste_positivo" | "ajuste_negativo",
    motivo: "",
    observacoes: "",
  });
  const ajusteMut = useMutation({
    mutationFn: () =>
      ajusteEstoque({
        produto_id: Number(ajuste.produto_id) || 0,
        unidade_id: Number(ajuste.unidade_id) || 0,
        lote_id: ajuste.lote_id === "" ? null : Number(ajuste.lote_id),
        quantidade: Number(ajuste.quantidade) || 0,
        tipo: ajuste.tipo,
        motivo: ajuste.motivo,
        observacoes: ajuste.observacoes,
      }),
    onSuccess: atualizar,
  });

  // ---------- Consumo FEFO ----------
  const [consumo, setConsumo] = useState({
    produto_id: "",
    unidade_id: "",
    quantidade: "",
    local_id: "",
    motivo: "",
  });
  const consumoMut = useMutation({
    mutationFn: () =>
      consumoFefo({
        produto_id: Number(consumo.produto_id) || 0,
        unidade_id: Number(consumo.unidade_id) || 0,
        quantidade: Number(consumo.quantidade) || 0,
        local_id: consumo.local_id === "" ? null : Number(consumo.local_id),
        motivo: consumo.motivo,
      }),
    onSuccess: atualizar,
  });

  // ---------- Reservar ----------
  const [reserva, setReserva] = useState({
    produto_id: "",
    unidade_id: "",
    quantidade: "",
    lote_id: "",
    local_id: "",
    motivo: "",
  });
  const reservaMut = useMutation({
    mutationFn: () =>
      reservarEstoque({
        produto_id: Number(reserva.produto_id) || 0,
        unidade_id: Number(reserva.unidade_id) || 0,
        quantidade: Number(reserva.quantidade) || 0,
        lote_id: reserva.lote_id === "" ? null : Number(reserva.lote_id),
        local_id: reserva.local_id === "" ? null : Number(reserva.local_id),
        motivo: reserva.motivo,
      }),
    onSuccess: atualizar,
  });

  // ---------- Liberar reserva ----------
  const [liberar, setLiberar] = useState({
    produto_id: "",
    unidade_id: "",
    quantidade: "",
    lote_id: "",
    local_id: "",
    motivo: "",
  });
  const liberarMut = useMutation({
    mutationFn: () =>
      liberarReserva({
        produto_id: Number(liberar.produto_id) || 0,
        unidade_id: Number(liberar.unidade_id) || 0,
        quantidade: Number(liberar.quantidade) || 0,
        lote_id: liberar.lote_id === "" ? null : Number(liberar.lote_id),
        local_id: liberar.local_id === "" ? null : Number(liberar.local_id),
        motivo: liberar.motivo,
      }),
    onSuccess: atualizar,
  });

  const campo = (nome: string, valor: string, rotulo: string, tipo?: string, aoMudar?: (v: string) => void) => (
    <label>
      {rotulo}
      <input type={tipo ?? "text"} value={valor} onChange={(e) => (aoMudar ?? ((v: string) => {}))(e.target.value)} />
    </label>
  );

  return (
    <section>
      <h1>Movimentações de estoque</h1>
      {lista.controles}
      <ErroAdmin erro={ajusteMut.error ?? consumoMut.error ?? reservaMut.error ?? liberarMut.error} />

      <Secao titulo="Ajuste de saldo">
        <form className="formulario linha" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          ajusteMut.mutate();
        }}>
          {campo("produto_id", ajuste.produto_id, "Produto (id)", "number", (v) => setAjuste({ ...ajuste, produto_id: v }))}
          {campo("unidade_id", ajuste.unidade_id, "Unidade (id)", "number", (v) => setAjuste({ ...ajuste, unidade_id: v }))}
          {campo("lote_id", ajuste.lote_id, "Lote (id)", "number", (v) => setAjuste({ ...ajuste, lote_id: v }))}
          {campo("quantidade", ajuste.quantidade, "Quantidade", "number", (v) => setAjuste({ ...ajuste, quantidade: v }))}
          <label>
            Tipo
            <select value={ajuste.tipo} onChange={(e) => setAjuste({ ...ajuste, tipo: e.target.value as any })}>
              <option value="ajuste_positivo">Ajuste positivo (entrada)</option>
              <option value="ajuste_negativo">Ajuste negativo (saída)</option>
            </select>
          </label>
          {campo("motivo", ajuste.motivo, "Motivo", "text", (v) => setAjuste({ ...ajuste, motivo: v }))}
          {campo("observacoes", ajuste.observacoes, "Observações", "text", (v) => setAjuste({ ...ajuste, observacoes: v }))}
          <button type="submit" disabled={ajusteMut.isPending}>Registrar ajuste</button>
        </form>
      </Secao>

      <Secao titulo="Consumo clínico (FEFO)">
        <form className="formulario linha" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          consumoMut.mutate();
        }}>
          {campo("produto_id", consumo.produto_id, "Produto (id)", "number", (v) => setConsumo({ ...consumo, produto_id: v }))}
          {campo("unidade_id", consumo.unidade_id, "Unidade (id)", "number", (v) => setConsumo({ ...consumo, unidade_id: v }))}
          {campo("quantidade", consumo.quantidade, "Quantidade", "number", (v) => setConsumo({ ...consumo, quantidade: v }))}
          {campo("local_id", consumo.local_id, "Local (id)", "number", (v) => setConsumo({ ...consumo, local_id: v }))}
          {campo("motivo", consumo.motivo, "Motivo", "text", (v) => setConsumo({ ...consumo, motivo: v }))}
          <button type="submit" disabled={consumoMut.isPending}>Confirmar consumo (FEFO)</button>
        </form>
      </Secao>

      <Secao titulo="Reservar estoque">
        <form className="formulario linha" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          reservaMut.mutate();
        }}>
          {campo("produto_id", reserva.produto_id, "Produto (id)", "number", (v) => setReserva({ ...reserva, produto_id: v }))}
          {campo("unidade_id", reserva.unidade_id, "Unidade (id)", "number", (v) => setReserva({ ...reserva, unidade_id: v }))}
          {campo("quantidade", reserva.quantidade, "Quantidade", "number", (v) => setReserva({ ...reserva, quantidade: v }))}
          {campo("lote_id", reserva.lote_id, "Lote (id)", "number", (v) => setReserva({ ...reserva, lote_id: v }))}
          {campo("local_id", reserva.local_id, "Local (id)", "number", (v) => setReserva({ ...reserva, local_id: v }))}
          {campo("motivo", reserva.motivo, "Motivo", "text", (v) => setReserva({ ...reserva, motivo: v }))}
          <button type="submit" disabled={reservaMut.isPending}>Reservar</button>
        </form>
      </Secao>

      <Secao titulo="Liberar reserva">
        <form className="formulario linha" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          liberarMut.mutate();
        }}>
          {campo("produto_id", liberar.produto_id, "Produto (id)", "number", (v) => setLiberar({ ...liberar, produto_id: v }))}
          {campo("unidade_id", liberar.unidade_id, "Unidade (id)", "number", (v) => setLiberar({ ...liberar, unidade_id: v }))}
          {campo("quantidade", liberar.quantidade, "Quantidade", "number", (v) => setLiberar({ ...liberar, quantidade: v }))}
          {campo("lote_id", liberar.lote_id, "Lote (id)", "number", (v) => setLiberar({ ...liberar, lote_id: v }))}
          {campo("local_id", liberar.local_id, "Local (id)", "number", (v) => setLiberar({ ...liberar, local_id: v }))}
          {campo("motivo", liberar.motivo, "Motivo", "text", (v) => setLiberar({ ...liberar, motivo: v }))}
          <button type="submit" disabled={liberarMut.isPending}>Liberar reserva</button>
        </form>
      </Secao>

      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>Produto</th>
              <th>Lote</th>
              <th>Tipo</th>
              <th>Quantidade</th>
              <th>Unidade</th>
              <th>Documento</th>
              <th>Motivo</th>
              <th>Criado em</th>
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens.map((m) => (
              <tr key={m.id}>
                <td>{m.produto_nome}</td>
                <td>{m.numero_lote ?? "—"}</td>
                <td>{m.tipo}</td>
                <td>{m.quantidade}</td>
                <td>{m.unidade_id}</td>
                <td>{m.documento_referencia}</td>
                <td>{m.motivo}</td>
                <td>{m.criado_em}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lista.paginacao}
    </section>
  );
}
