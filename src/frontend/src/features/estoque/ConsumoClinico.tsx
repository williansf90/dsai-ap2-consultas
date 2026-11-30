/** Consumo clínico: confirmar consumo de materiais e devolver itens não usados. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";
import { confirmarConsumo, devolverKit } from "./service";
import type { ConsumoConfirmarIn, DevolucaoKitIn } from "./types";

type ConsumoForm = Omit<ConsumoConfirmarIn, "produto_id" | "quantidade" | "unidade_id"> & {
  produto_id: number;
  quantidade: number;
  unidade_id: number;
  lote_id: number | null;
  atendimento_id: number | null;
  motivo: string;
};

const VAZIO_CONSUMO: ConsumoForm = {
  produto_id: 0,
  quantidade: 1,
  unidade_id: 0,
  lote_id: null,
  atendimento_id: null,
  motivo: "",
};

type DevolucaoForm = Omit<DevolucaoKitIn, "produto_id" | "quantidade" | "unidade_id"> & {
  produto_id: number;
  quantidade: number;
  unidade_id: number;
  lote_id: number | null;
  motivo: string;
};

const VAZIO_DEVOLUCAO: DevolucaoForm = {
  produto_id: 0,
  quantidade: 1,
  unidade_id: 0,
  lote_id: null,
  motivo: "",
};

export default function ConsumoClinico() {
  const [consumo, setConsumo] = useState(VAZIO_CONSUMO);
  const [devolucao, setDevolucao] = useState(VAZIO_DEVOLUCAO);
  const queryClient = useQueryClient();
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/movimentacoes"] });

  const confirmar = useMutation({
    mutationFn: () => confirmarConsumo(consumo),
    onSuccess: atualizar,
  });

  const devolver = useMutation({
    mutationFn: () => devolverKit(devolucao),
    onSuccess: atualizar,
  });

  return (
    <section>
      <h1>Consumo clínico</h1>

      <Secao titulo="Confirmar consumo (baixa de estoque)">
        <form className="formulario linha" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          confirmar.mutate();
        }}>
          <label>
            Produto (id)
            <input type="number" min={0} value={consumo.produto_id} onChange={(e) => setConsumo({ ...consumo, produto_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Quantidade
            <input type="number" min={1} value={consumo.quantidade} onChange={(e) => setConsumo({ ...consumo, quantidade: Number(e.target.value) || 1 })} required />
          </label>
          <label>
            Unidade (id)
            <input type="number" min={0} value={consumo.unidade_id} onChange={(e) => setConsumo({ ...consumo, unidade_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Lote (id)
            <input type="number" min={0} value={consumo.lote_id ?? 0} onChange={(e) => setConsumo({ ...consumo, lote_id: Number(e.target.value) || null })} />
          </label>
          <label>
            Atendimento (id)
            <input type="number" min={0} value={consumo.atendimento_id ?? 0} onChange={(e) => setConsumo({ ...consumo, atendimento_id: Number(e.target.value) || null })} />
          </label>
          <label>
            Motivo
            <input value={consumo.motivo} onChange={(e) => setConsumo({ ...consumo, motivo: e.target.value })} />
          </label>
          <button type="submit" disabled={confirmar.isPending}>Confirmar consumo (FEFO)</button>
          <p className="suave">O consumo segue a regra FEFO: consome primeiro o lote com validade mais próxima, entre lotes ativos e não vencidos.</p>
        </form>
      </Secao>

      <Secao titulo="Devolver itens não usados">
        <form className="formulario linha" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          devolver.mutate();
        }}>
          <label>
            Produto (id)
            <input type="number" min={0} value={devolucao.produto_id} onChange={(e) => setDevolucao({ ...devolucao, produto_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Quantidade
            <input type="number" min={1} value={devolucao.quantidade} onChange={(e) => setDevolucao({ ...devolucao, quantidade: Number(e.target.value) || 1 })} required />
          </label>
          <label>
            Unidade (id)
            <input type="number" min={0} value={devolucao.unidade_id} onChange={(e) => setDevolucao({ ...devolucao, unidade_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Lote (id)
            <input type="number" min={0} value={devolucao.lote_id ?? 0} onChange={(e) => setDevolucao({ ...devolucao, lote_id: Number(e.target.value) || null })} />
          </label>
          <label>
            Motivo
            <input value={devolucao.motivo} onChange={(e) => setDevolucao({ ...devolucao, motivo: e.target.value })} />
          </label>
          <button type="submit" disabled={devolver.isPending}>Devolver itens</button>
        </form>
      </Secao>
    </section>
  );
}
