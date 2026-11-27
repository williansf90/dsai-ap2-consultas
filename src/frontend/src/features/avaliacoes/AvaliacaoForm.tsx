import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import { SeletorEstrelas } from "./Estrelas";

const LIMITE_COMENTARIO = 1000;

/** Formulário de avaliação de uma consulta concluída: nota (obrigatória) e comentário opcional. */
export default function AvaliacaoForm({
  consultaId,
  aoConcluir,
  aoCancelar,
}: {
  consultaId: number;
  aoConcluir: () => void;
  aoCancelar?: () => void;
}) {
  const [nota, setNota] = useState<number | null>(null);
  const [comentario, setComentario] = useState("");
  const [erroNota, setErroNota] = useState<string | null>(null);

  const enviar = useMutation({
    mutationFn: () =>
      api(`/consultas/${consultaId}/avaliacao`, {
        method: "POST",
        body: JSON.stringify({ nota, comentario: comentario.trim() || null }),
      }),
    onSuccess: aoConcluir,
  });

  function aoEnviar(e: FormEvent) {
    e.preventDefault();
    if (nota === null) {
      setErroNota("Escolha uma nota de 1 a 5 estrelas.");
      return;
    }
    setErroNota(null);
    enviar.mutate();
  }

  return (
    <form className="formulario avaliacao" onSubmit={aoEnviar} aria-label="Avaliar atendimento">
      <SeletorEstrelas nota={nota} aoEscolher={setNota} />
      {erroNota && (
        <p role="alert" className="erro">
          {erroNota}
        </p>
      )}
      <label>
        Comentário (opcional)
        <textarea
          maxLength={LIMITE_COMENTARIO}
          value={comentario}
          onChange={(e) => setComentario(e.target.value)}
          placeholder="Conte como foi o atendimento…"
        />
      </label>
      <p className="contador">
        {comentario.length}/{LIMITE_COMENTARIO}
      </p>
      {enviar.error && (
        <p role="alert" className="erro">
          {(enviar.error as Error).message}
        </p>
      )}
      <p className="acoes">
        <button type="submit" disabled={enviar.isPending}>
          {enviar.isPending ? "Enviando…" : "Enviar avaliação"}
        </button>
        {aoCancelar && (
          <button type="button" className="secundario" onClick={aoCancelar}>
            Cancelar
          </button>
        )}
      </p>
    </form>
  );
}
